from django.contrib import admin

from .models import Article, ScrapeLog, SearchJob


@admin.register(SearchJob)
class SearchJobAdmin(admin.ModelAdmin):
    list_display = ("query", "start_year", "end_year", "status", "found_count", "created_at")
    list_filter = ("status", "start_year", "end_year")
    search_fields = ("query",)


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    list_display = ("title", "source", "country", "region", "published_at", "relevance_score")
    list_filter = ("region", "country", "source")
    search_fields = ("title", "summary", "body", "url")


@admin.register(ScrapeLog)
class ScrapeLogAdmin(admin.ModelAdmin):
    list_display = ("job", "level", "created_at")
    list_filter = ("level",)
