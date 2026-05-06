from __future__ import annotations

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any

import dateparser
import feedparser
import httpx
import trafilatura
from django.db import IntegrityError
from django.utils import timezone as django_timezone
from rapidfuzz import fuzz

from news.models import Article, ScrapeLog, SearchJob

from .sources import NEWS_SITES, NewsSite, google_news_search_urls

REQUEST_TIMEOUT = 15
MIN_RELEVANCE = 45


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
    url = _entry_get(entry, "link")
    if not title or not url:
        return

    published_at = _parse_date(_entry_get(entry, "published") or _entry_get(entry, "updated"))
    if published_at and not (job.start_year <= published_at.year <= job.end_year):
        return

    summary = _entry_get(entry, "summary")
    body = _extract_body(client, url)
    text_for_score = " ".join([title, summary, body])
    score = _relevance(job.query, text_for_score)
    if score < MIN_RELEVANCE:
        return

    matched_site = site or _site_for_url(url)
    body_preview = body[:600].strip()
    article_summary = _clean_text(summary)[:600] or body_preview

    try:
        article, created = Article.objects.update_or_create(
            job=job,
            url=url,
            defaults={
                "title": _clean_text(title)[:500],
                "summary": article_summary,
                "body": body,
                "source": matched_site.name if matched_site else _source_from_url(url),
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


def _extract_body(client: httpx.Client, url: str) -> str:
    try:
        downloaded = trafilatura.fetch_url(url)
        if downloaded:
            extracted = trafilatura.extract(downloaded, include_comments=False, include_tables=False)
            if extracted:
                return _clean_text(extracted)
    except Exception:
        pass

    try:
        response = client.get(url)
        response.raise_for_status()
        extracted = trafilatura.extract(response.text, include_comments=False, include_tables=False)
        return _clean_text(extracted or "")
    except Exception:
        return ""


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
    normalized_query = query.lower().strip()
    normalized_text = text.lower()
    if not normalized_query or not normalized_text:
        return 0
    exact_bonus = 30 if normalized_query in normalized_text else 0
    token_hits = sum(1 for token in normalized_query.split() if token in normalized_text)
    token_bonus = min(token_hits * 10, 30)
    fuzzy = fuzz.partial_ratio(normalized_query, normalized_text)
    return min(100, fuzzy * 0.7 + exact_bonus + token_bonus)


def _entry_get(entry: Any, key: str) -> str:
    if isinstance(entry, dict):
        return str(entry.get(key, "") or "")
    return str(getattr(entry, key, "") or "")


def _site_for_url(url: str) -> NewsSite | None:
    return next((site for site in NEWS_SITES if site.domain in url), None)


def _source_from_url(url: str) -> str:
    return url.split("/")[2].replace("www.", "") if "://" in url else ""


def _clean_text(value: str) -> str:
    return " ".join(value.split())


def _is_cancelled(job: SearchJob) -> bool:
    job.refresh_from_db(fields=["status"])
    return job.status == SearchJob.Status.CANCELLED


def _log(job: SearchJob, level: str, message: str) -> None:
    ScrapeLog.objects.create(job=job, level=level, message=message)
