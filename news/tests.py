from django.test import TestCase
from django.urls import reverse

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
