from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from news.forms import SearchJobForm
from news.models import Article, ScrapeLog, SearchJob
from news.services.scraper import _has_exact_query, _normalize_search_text


class SearchTextMatchingTests(TestCase):
    def test_normalizes_accents_case_and_spacing(self):
        self.assertEqual(_normalize_search_text("  El  Niño! "), "el nino")

    def test_exact_query_matches_without_accents(self):
        self.assertTrue(_has_exact_query("el nino", "O fenomeno El Niño afeta o clima."))

    def test_exact_query_does_not_match_similar_word(self):
        self.assertFalse(_has_exact_query("el nino", "O texto fala sobre el menino."))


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
