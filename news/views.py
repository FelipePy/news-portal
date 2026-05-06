from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .background import start_job
from .forms import SearchJobForm
from .models import Article, ScrapeLog, SearchJob


def _filtered_articles(request):
    local_query = request.GET.get("q", "").strip()
    selected_job_id = request.GET.get("job", "").strip()
    selected_job = None
    articles = Article.objects.select_related("job")

    if selected_job_id:
        selected_job = get_object_or_404(SearchJob, pk=selected_job_id)
        selected_job_id = selected_job.id
        articles = articles.filter(job=selected_job)

    if local_query:
        articles = articles.filter(
            Q(title__icontains=local_query)
            | Q(summary__icontains=local_query)
            | Q(body__icontains=local_query)
            | Q(source__icontains=local_query)
            | Q(country__icontains=local_query)
        )

    return articles, selected_job, local_query, selected_job_id


def _filtered_logs(selected_job):
    logs = ScrapeLog.objects.select_related("job")
    if selected_job:
        logs = logs.filter(job=selected_job)
    return logs[:30]


def index(request):
    if request.method == "POST":
        form = SearchJobForm(request.POST)
        if form.is_valid():
            job = SearchJob.objects.create(**form.cleaned_data)
            start_job(job.id)
            messages.success(request, "Busca iniciada. As noticias aparecerao conforme forem encontradas.")
            return redirect("news:index")
    else:
        form = SearchJobForm()

    articles, selected_job, local_query, selected_job_id = _filtered_articles(request)

    context = {
        "form": form,
        "jobs": SearchJob.objects.all()[:10],
        "articles": articles[:80],
        "local_query": local_query,
        "selected_job": selected_job,
        "selected_job_id": selected_job_id,
        "logs": _filtered_logs(selected_job),
    }
    return render(request, "news/index.html", context)


def article_detail(request, pk):
    article = get_object_or_404(Article.objects.select_related("job"), pk=pk)
    return render(request, "news/article_detail.html", {"article": article})


def articles_partial(request):
    articles, selected_job, local_query, selected_job_id = _filtered_articles(request)
    return render(
        request,
        "news/partials/article_list.html",
        {
            "articles": articles[:80],
            "selected_job": selected_job,
            "local_query": local_query,
            "selected_job_id": selected_job_id,
        },
    )


def jobs_partial(request):
    selected_job_id = request.GET.get("job", "").strip()
    if selected_job_id:
        selected_job_id = get_object_or_404(SearchJob, pk=selected_job_id).id

    return render(
        request,
        "news/partials/job_list.html",
        {
            "jobs": SearchJob.objects.all()[:10],
            "selected_job_id": selected_job_id,
            "local_query": request.GET.get("q", "").strip(),
        },
    )


def logs_partial(request):
    selected_job = None
    selected_job_id = request.GET.get("job", "").strip()
    if selected_job_id:
        selected_job = get_object_or_404(SearchJob, pk=selected_job_id)

    return render(
        request,
        "news/partials/log_list.html",
        {
            "logs": _filtered_logs(selected_job),
            "selected_job": selected_job,
        },
    )


def job_articles_partial(request, job_id):
    job = get_object_or_404(SearchJob, pk=job_id)
    articles = job.articles.all()[:80]
    return render(request, "news/partials/article_list.html", {"articles": articles, "job": job})


@require_POST
def cancel_job(request, job_id):
    job = get_object_or_404(SearchJob, pk=job_id)
    if job.status in {SearchJob.Status.PENDING, SearchJob.Status.RUNNING}:
        job.status = SearchJob.Status.CANCELLED
        job.save(update_fields=["status"])
        messages.info(request, "Busca marcada para cancelamento.")
    return redirect("news:index")
