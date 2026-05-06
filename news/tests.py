from unittest.mock import patch

import httpx
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from news.forms import SearchJobForm
from news.models import Article, DomainAccessState, ScrapeLog, SearchJob
from news.services.fetcher import ResponsibleFetcher
from news.services.scraper import _has_exact_query, _normalize_search_text, _save_entry


class FakeHttpClient:
    def __init__(self, responses):
        self.responses = {url: list(items) for url, items in responses.items()}
        self.requested_urls = []

    def get(self, url, headers=None):
        self.requested_urls.append(url)
        return self.responses[url].pop(0)


def fake_response(url: str, status_code: int = 200, text: str = "") -> httpx.Response:
    return httpx.Response(status_code, text=text, request=httpx.Request("GET", url))


class SearchTextMatchingTests(TestCase):
    def test_normalizes_accents_case_and_spacing(self):
        self.assertEqual(_normalize_search_text("  El  Niño! "), "el nino")

    def test_exact_query_matches_without_accents(self):
        self.assertTrue(_has_exact_query("el nino", "O fenomeno El Niño afeta o clima."))

    def test_exact_query_does_not_match_similar_word(self):
        self.assertFalse(_has_exact_query("el nino", "O texto fala sobre el menino."))


class ResponsibleFetcherTests(TestCase):
    def test_robots_txt_can_block_article_fetch(self):
        client = FakeHttpClient(
            {
                "https://example.com/robots.txt": [
                    fake_response("https://example.com/robots.txt", text="User-agent: *\nDisallow: /private\n")
                ]
            }
        )
        fetcher = ResponsibleFetcher(sleep_func=lambda seconds: None)

        response = fetcher.get(client, "https://example.com/private/news")

        self.assertIsNone(response)
        self.assertEqual(client.requested_urls, ["https://example.com/robots.txt"])

    def test_waits_for_domain_crawl_delay(self):
        DomainAccessState.objects.create(
            domain="example.com",
            robots_txt_url="https://example.com/robots.txt",
            robots_txt_content="User-agent: *\nAllow: /\nCrawl-delay: 9\n",
            robots_fetched_at=timezone.now(),
            crawl_delay=9,
            last_requested_at=timezone.now(),
        )
        waits = []
        client = FakeHttpClient(
            {
                "https://example.com/news": [fake_response("https://example.com/news", text="ok")],
            }
        )
        fetcher = ResponsibleFetcher(sleep_func=waits.append)

        response = fetcher.get(client, "https://example.com/news")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(waits), 1)
        self.assertGreater(waits[0], 0)

    def test_rate_limit_response_blocks_next_request(self):
        client = FakeHttpClient(
            {
                "https://example.com/robots.txt": [
                    fake_response("https://example.com/robots.txt", text="User-agent: *\nAllow: /\n")
                ],
                "https://example.com/news": [fake_response("https://example.com/news", status_code=429)],
            }
        )
        fetcher = ResponsibleFetcher(sleep_func=lambda seconds: None)

        with self.assertRaises(httpx.HTTPStatusError):
            fetcher.get(client, "https://example.com/news")
        second_response = fetcher.get(client, "https://example.com/news")

        state = DomainAccessState.objects.get(domain="example.com")
        self.assertIsNone(second_response)
        self.assertIsNotNone(state.blocked_until)
        self.assertEqual(client.requested_urls.count("https://example.com/news"), 1)


class ScraperEntrySavingTests(TestCase):
    def test_google_news_entry_without_final_url_is_saved_from_rss_metadata(self):
        job = SearchJob.objects.create(query="el nino", start_year=2026, end_year=2026)
        google_url = "https://news.google.com/rss/articles/example?oc=5"
        client = FakeHttpClient(
            {
                google_url: [fake_response(google_url, text="<html><title>Google News</title></html>")],
            }
        )
        entry = {
            "title": "El Nino affects crop forecasts",
            "link": google_url,
            "summary": "El Nino may affect climate and agriculture this year.",
            "published": "Tue, 21 Apr 2026 07:00:00 GMT",
            "source": {"title": "News Example", "href": "https://example.com"},
        }

        _save_entry(job, client, entry, None)

        article = Article.objects.get(job=job)
        self.assertEqual(article.url, google_url)
        self.assertEqual(article.source, "News Example")
        self.assertEqual(article.body, "")
        self.assertIn("El Nino may affect climate", article.summary)


class ArticleFilteringTests(TestCase):
    def test_articles_partial_filters_by_job(self):
        first_job = SearchJob.objects.create(query="el nino", start_year=2020, end_year=2020)
        second_job = SearchJob.objects.create(query="la nina", start_year=2020, end_year=2020)
        Article.objects.create(job=first_job, title="El Nino", url="https://example.com/one")
        Article.objects.create(job=second_job, title="La Nina", url="https://example.com/two")

        response = self.client.get(reverse("news:articles_partial"), {"job": first_job.id})

        self.assertContains(response, "El Nino")
        self.assertNotContains(response, "La Nina")

    def test_logs_partial_filters_by_job(self):
        first_job = SearchJob.objects.create(query="el nino", start_year=2020, end_year=2020)
        second_job = SearchJob.objects.create(query="la nina", start_year=2020, end_year=2020)
        ScrapeLog.objects.create(job=first_job, message="Log da primeira busca")
        ScrapeLog.objects.create(job=second_job, message="Log da segunda busca")

        response = self.client.get(reverse("news:logs_partial"), {"job": first_job.id})

        self.assertContains(response, "Log da primeira busca")
        self.assertNotContains(response, "Log da segunda busca")

    def test_articles_partial_filters_by_local_query(self):
        job = SearchJob.objects.create(query="climate", start_year=2020, end_year=2020)
        Article.objects.create(
            job=job,
            title="Agriculture report",
            summary="Climate impact",
            url="https://example.com/climate",
        )
        Article.objects.create(
            job=job,
            title="Market report",
            summary="Economy update",
            url="https://example.com/market",
        )

        response = self.client.get(reverse("news:articles_partial"), {"q": "climate"})

        self.assertContains(response, "Agriculture report")
        self.assertNotContains(response, "Market report")


class SearchJobFormTests(TestCase):
    def test_end_year_defaults_to_start_year(self):
        form = SearchJobForm(data={"query": "el nino", "start_year": 2020, "end_year": ""})

        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data["end_year"], 2020)

    def test_end_year_must_not_be_before_start_year(self):
        form = SearchJobForm(data={"query": "el nino", "start_year": 2021, "end_year": 2020})

        self.assertFalse(form.is_valid())
        self.assertIn("O ano final deve ser maior ou igual ao ano inicial.", form.non_field_errors())


class NewsViewTests(TestCase):
    def test_index_returns_success(self):
        response = self.client.get(reverse("news:index"))

        self.assertEqual(response.status_code, 200)

    def test_article_detail_returns_success(self):
        job = SearchJob.objects.create(query="el nino", start_year=2020, end_year=2020)
        article = Article.objects.create(job=job, title="El Nino", url="https://example.com/article")

        response = self.client.get(reverse("news:article_detail", args=[article.id]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "El Nino")

    def test_partials_return_success(self):
        job = SearchJob.objects.create(query="el nino", start_year=2020, end_year=2020)

        responses = [
            self.client.get(reverse("news:articles_partial")),
            self.client.get(reverse("news:jobs_partial")),
            self.client.get(reverse("news:logs_partial")),
            self.client.get(reverse("news:job_articles_partial", args=[job.id])),
        ]

        for response in responses:
            self.assertEqual(response.status_code, 200)

    @patch("news.views.start_job")
    def test_index_post_creates_search_job(self, mocked_start_job):
        response = self.client.post(
            reverse("news:index"),
            {"query": "el nino", "start_year": 2020, "end_year": ""},
        )

        job = SearchJob.objects.get()
        self.assertRedirects(response, reverse("news:index"))
        self.assertEqual(job.query, "el nino")
        self.assertEqual(job.start_year, 2020)
        self.assertEqual(job.end_year, 2020)
        mocked_start_job.assert_called_once_with(job.id)


class CancelJobTests(TestCase):
    def test_pending_job_can_be_cancelled(self):
        job = SearchJob.objects.create(
            query="el nino",
            start_year=2020,
            end_year=2020,
            status=SearchJob.Status.PENDING,
        )

        response = self.client.post(reverse("news:cancel_job", args=[job.id]))

        job.refresh_from_db()
        self.assertRedirects(response, reverse("news:index"))
        self.assertEqual(job.status, SearchJob.Status.CANCELLED)

    def test_running_job_can_be_cancelled(self):
        job = SearchJob.objects.create(
            query="el nino",
            start_year=2020,
            end_year=2020,
            status=SearchJob.Status.RUNNING,
        )

        response = self.client.post(reverse("news:cancel_job", args=[job.id]))

        job.refresh_from_db()
        self.assertRedirects(response, reverse("news:index"))
        self.assertEqual(job.status, SearchJob.Status.CANCELLED)

    def test_finished_job_is_not_cancelled(self):
        job = SearchJob.objects.create(
            query="el nino",
            start_year=2020,
            end_year=2020,
            status=SearchJob.Status.FINISHED,
        )

        response = self.client.post(reverse("news:cancel_job", args=[job.id]))

        job.refresh_from_db()
        self.assertRedirects(response, reverse("news:index"))
        self.assertEqual(job.status, SearchJob.Status.FINISHED)
