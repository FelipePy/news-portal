from django.urls import path

from . import views

app_name = "news"

urlpatterns = [
    path("", views.index, name="index"),
    path("articles/", views.articles_partial, name="articles_partial"),
    path("jobs/", views.jobs_partial, name="jobs_partial"),
    path("logs/", views.logs_partial, name="logs_partial"),
    path("articles/<int:pk>/", views.article_detail, name="article_detail"),
    path("jobs/<int:job_id>/articles/", views.job_articles_partial, name="job_articles_partial"),
    path("jobs/<int:job_id>/cancel/", views.cancel_job, name="cancel_job"),
]
