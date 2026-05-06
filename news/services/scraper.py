from __future__ import annotations

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html import unescape
import logging
import re
from typing import Any
from unicodedata import combining, normalize
from urllib.parse import urlparse

import dateparser
import feedparser
import httpx
import trafilatura
from django.db import IntegrityError
from django.utils import timezone as django_timezone
from rapidfuzz import fuzz

from news.models import Article, ScrapeLog, SearchJob

from .fetcher import ResponsibleFetcher
from .sources import NEWS_SITES, NewsSite, google_news_search_urls

REQUEST_TIMEOUT = 15
MIN_RELEVANCE = 45
LOGGER = logging.getLogger("news.scraper")
REQUEST_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8,es;q=0.7",
}
FETCHER = ResponsibleFetcher()


def run_search_job(job_id: int) -> None:
    job = SearchJob.objects.get(pk=job_id)
    job.status = SearchJob.Status.RUNNING
    job.started_at = django_timezone.now()
    job.save(update_fields=["status", "started_at"])
    _log(job, "info", "Busca iniciada.")

    try:
        with httpx.Client(timeout=REQUEST_TIMEOUT, follow_redirects=True) as client:
            _search_google_news(job, client)
            _search_gdelt(job, client)
    except Exception as exc:
        job.status = SearchJob.Status.FAILED
        job.error_message = str(exc)
        job.finished_at = django_timezone.now()
        job.save(update_fields=["status", "error_message", "finished_at"])
        _log(job, "error", f"Busca falhou: {exc}")
        return

    job.refresh_from_db()
    if job.status != SearchJob.Status.CANCELLED:
        job.status = SearchJob.Status.FINISHED
    job.finished_at = django_timezone.now()
    job.found_count = job.articles.count()
    job.save(update_fields=["status", "finished_at", "found_count"])
    _log(job, "info", f"Busca encerrada com {job.found_count} noticias.")


def _search_google_news(job: SearchJob, client: httpx.Client) -> None:
    for feed_url, site in google_news_search_urls(job.query, job.start_year, job.end_year):
        if _is_cancelled(job):
            return
        try:
            response = client.get(feed_url)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            _log(job, "warning", f"Falha ao ler feed Google News: {exc}")
            continue

        feed = feedparser.parse(response.text)
        _log(job, "info", f"Feed Google News lido com {len(feed.entries)} entradas.")
        for entry in feed.entries[:100]:
            if _is_cancelled(job):
                return
            _save_entry(job, client, entry, site)


def _search_gdelt(job: SearchJob, client: httpx.Client) -> None:
    start = f"{job.start_year}0101000000"
    end = f"{job.end_year}1231235959"
    query = f'"{job.query}"'
    url = "https://api.gdeltproject.org/api/v2/doc/doc"
    params = {
        "query": query,
        "mode": "artlist",
        "format": "json",
        "startdatetime": start,
        "enddatetime": end,
        "maxrecords": "250",
        "sort": "hybridrel",
    }
    try:
        response = client.get(url, params=params)
        response.raise_for_status()
        payload = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        _log(job, "warning", f"Falha ao consultar GDELT: {exc}")
        return

    for item in payload.get("articles", []):
        if _is_cancelled(job):
            return
        site = _site_for_url(item.get("url", ""))
        entry = {
            "title": item.get("title", ""),
            "link": item.get("url", ""),
            "summary": item.get("seendate", ""),
            "published": item.get("seendate", ""),
        }
        _save_entry(job, client, entry, site)


def _save_entry(job: SearchJob, client: httpx.Client, entry: Any, site: NewsSite | None) -> None:
    title = _entry_get(entry, "title")
    discovered_url = _entry_get(entry, "link")
    if not title or not discovered_url:
        return

    published_at = _parse_date(_entry_get(entry, "published") or _entry_get(entry, "updated"))
    if published_at and not (job.start_year <= published_at.year <= job.end_year):
        return

    summary = _entry_get(entry, "summary")
    summary_text = _clean_html_text(summary)
    url = _resolve_article_url(client, discovered_url)
    body = "" if _is_google_news_url(url) else _extract_body(job, client, url)

    text_for_score = " ".join([title, summary_text, body])
    if not _has_exact_query(job.query, text_for_score):
        return

    score = _relevance(job.query, text_for_score)
    if score < MIN_RELEVANCE:
        return

    matched_site = site or _site_for_url(url)
    body_preview = body[:600].strip()
    article_summary = summary_text[:600] or body_preview
    source = _entry_source_title(entry) if _is_google_news_url(url) else ""
    source = source or (matched_site.name if matched_site else _source_from_url(url))

    try:
        article, created = Article.objects.update_or_create(
            job=job,
            url=url,
            defaults={
                "title": _clean_text(title)[:500],
                "summary": article_summary,
                "body": body,
                "source": source,
                "region": matched_site.region if matched_site else "",
                "country": matched_site.country if matched_site else "",
                "published_at": published_at,
                "relevance_score": score,
            },
        )
    except IntegrityError:
        return

    if created:
        SearchJob.objects.filter(pk=job.pk).update(found_count=job.articles.count())
        _log(job, "info", f"Noticia encontrada: {article.title}")


def _extract_body(job: SearchJob, client: httpx.Client, url: str) -> str:
    try:
        response = FETCHER.get(client, url, headers=REQUEST_HEADERS, job=job, log=_log)
        if response is None:
            return ""
        extracted = _extract_from_html(response.text, str(response.url))
        return extracted if _looks_like_article_text(extracted) else ""
    except Exception as exc:
        _log(job, "warning", f"Falha ao baixar corpo da noticia em {url}: {exc}")
        return ""


def _resolve_article_url(client: httpx.Client, url: str) -> str:
    if not _is_google_news_url(url):
        return url

    try:
        response = client.get(url, headers=REQUEST_HEADERS)
        response.raise_for_status()
    except httpx.HTTPError:
        return url

    final_url = str(response.url)
    if final_url and not _is_google_news_url(final_url):
        return final_url

    extracted_url = _extract_canonical_url(response.text)
    if extracted_url and not _is_google_news_url(extracted_url):
        return extracted_url
    return url


def _is_google_news_url(url: str) -> bool:
    return urlparse(url).netloc.endswith("news.google.com")


def _extract_canonical_url(html: str) -> str:
    patterns = [
        r'<link[^>]+rel=["\']canonical["\'][^>]+href=["\']([^"\']+)["\']',
        r'<link[^>]+href=["\']([^"\']+)["\'][^>]+rel=["\']canonical["\']',
        r'<meta[^>]+property=["\']og:url["\'][^>]+content=["\']([^"\']+)["\']',
        r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:url["\']',
        r'<a[^>]+href=["\'](https?://(?!news\.google\.com)[^"\']+)["\']',
    ]
    for pattern in patterns:
        match = re.search(pattern, html, flags=re.IGNORECASE)
        if match:
            return match.group(1)
    return ""


def _extract_from_html(html: str, url: str) -> str:
    extracted = trafilatura.extract(
        html,
        url=url,
        include_comments=False,
        include_tables=False,
        favor_recall=True,
    )
    return _clean_text(extracted or "")


def _looks_like_article_text(value: str) -> bool:
    if len(value) < 80:
        return False
    lowered = value.lower()
    if "<a href=" in lowered or "https://news.google.com/rss/articles/" in lowered:
        return False
    return True


def _parse_date(value: str) -> datetime | None:
    if not value:
        return None
    try:
        parsed = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        parsed = dateparser.parse(value)
    if not parsed:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _relevance(query: str, text: str) -> float:
    normalized_query = _normalize_search_text(query)
    normalized_text = _normalize_search_text(text)
    if not normalized_query or not normalized_text:
        return 0
    exact_bonus = 30 if _has_exact_query(query, text) else 0
    token_hits = sum(1 for token in normalized_query.split() if token in normalized_text)
    token_bonus = min(token_hits * 10, 30)
    fuzzy = fuzz.partial_ratio(normalized_query, normalized_text)
    return min(100, fuzzy * 0.7 + exact_bonus + token_bonus)


def _has_exact_query(query: str, text: str) -> bool:
    normalized_query = _normalize_search_text(query)
    normalized_text = _normalize_search_text(text)
    if not normalized_query or not normalized_text:
        return False
    pattern = rf"(?<!\w){re.escape(normalized_query)}(?!\w)"
    return re.search(pattern, normalized_text) is not None


def _normalize_search_text(value: str) -> str:
    decomposed = normalize("NFKD", value)
    without_accents = "".join(char for char in decomposed if not combining(char))
    normalized_value = re.sub(r"[^a-zA-Z0-9]+", " ", without_accents.lower())
    return " ".join(normalized_value.split())


def _entry_get(entry: Any, key: str) -> str:
    if isinstance(entry, dict):
        return str(entry.get(key, "") or "")
    return str(getattr(entry, key, "") or "")


def _entry_source_title(entry: Any) -> str:
    source = entry.get("source") if isinstance(entry, dict) else getattr(entry, "source", None)
    if isinstance(source, dict):
        return str(source.get("title", "") or source.get("href", "") or "")
    return str(getattr(source, "title", "") or getattr(source, "href", "") or "")


def _site_for_url(url: str) -> NewsSite | None:
    return next((site for site in NEWS_SITES if site.domain in url), None)


def _source_from_url(url: str) -> str:
    return url.split("/")[2].replace("www.", "") if "://" in url else ""


def _clean_text(value: str) -> str:
    return " ".join(value.split())


def _clean_html_text(value: str) -> str:
    without_tags = re.sub(r"<[^>]+>", " ", value)
    return _clean_text(unescape(without_tags))


def _is_cancelled(job: SearchJob) -> bool:
    job.refresh_from_db(fields=["status"])
    return job.status == SearchJob.Status.CANCELLED


def _log(job: SearchJob, level: str, message: str) -> None:
    ScrapeLog.objects.create(job=job, level=level, message=message)
    log_level = getattr(logging, level.upper(), logging.INFO)
    LOGGER.log(log_level, "[busca #%s] %s", job.pk, message)
