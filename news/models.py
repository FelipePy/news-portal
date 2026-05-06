from django.db import models
from django.utils import timezone


class SearchJob(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pendente"
        RUNNING = "running", "Executando"
        FINISHED = "finished", "Finalizado"
        FAILED = "failed", "Falhou"
        CANCELLED = "cancelled", "Cancelado"

    query = models.CharField(max_length=255)
    start_year = models.PositiveIntegerField()
    end_year = models.PositiveIntegerField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    found_count = models.PositiveIntegerField(default=0)
    error_message = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.query} ({self.start_year}-{self.end_year})"


class Article(models.Model):
    job = models.ForeignKey(SearchJob, on_delete=models.CASCADE, related_name="articles")
    title = models.CharField(max_length=500)
    summary = models.TextField(blank=True)
    body = models.TextField(blank=True)
    url = models.URLField(max_length=1200)
    source = models.CharField(max_length=255, blank=True)
    region = models.CharField(max_length=80, blank=True)
    country = models.CharField(max_length=80, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)
    relevance_score = models.FloatField(default=0)
    discovered_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-published_at", "-discovered_at"]
        constraints = [
            models.UniqueConstraint(fields=["job", "url"], name="unique_article_url_per_job"),
        ]
        indexes = [
            models.Index(fields=["source"], name="news_articl_source_884bb2_idx"),
            models.Index(fields=["published_at"], name="news_articl_publish_44c681_idx"),
            models.Index(fields=["relevance_score"], name="news_articl_relevan_d8054c_idx"),
        ]

    def __str__(self) -> str:
        return self.title


class ScrapeLog(models.Model):
    job = models.ForeignKey(SearchJob, on_delete=models.CASCADE, related_name="logs")
    level = models.CharField(max_length=20, default="info")
    message = models.TextField()
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]


class DomainAccessState(models.Model):
    domain = models.CharField(max_length=255, unique=True)
    robots_txt_url = models.URLField(max_length=1200, blank=True)
    robots_txt_content = models.TextField(blank=True)
    robots_fetched_at = models.DateTimeField(null=True, blank=True)
    crawl_delay = models.FloatField(null=True, blank=True)
    last_requested_at = models.DateTimeField(null=True, blank=True)
    blocked_until = models.DateTimeField(null=True, blank=True)
    last_status_code = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["domain"]
        indexes = [
            models.Index(fields=["domain"], name="news_domain_domain_6e8b2b_idx"),
            models.Index(fields=["blocked_until"], name="news_domain_blocked_9c4a0a_idx"),
        ]

    def __str__(self) -> str:
        return self.domain
