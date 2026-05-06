from django.core.management.base import BaseCommand, CommandError

from news.models import SearchJob
from news.services.scraper import run_search_job


class Command(BaseCommand):
    help = "Busca noticias por termo e ano/intervalo de anos."

    def add_arguments(self, parser):
        parser.add_argument("query", type=str)
        parser.add_argument("--from-year", type=int, required=True)
        parser.add_argument("--to-year", type=int)

    def handle(self, *args, **options):
        start_year = options["from_year"]
        end_year = options["to_year"] or start_year
        if end_year < start_year:
            raise CommandError("--to-year deve ser maior ou igual a --from-year.")

        job = SearchJob.objects.create(
            query=options["query"],
            start_year=start_year,
            end_year=end_year,
        )
        self.stdout.write(f"Busca #{job.id} iniciada.")
        run_search_job(job.id)
        job.refresh_from_db()
        self.stdout.write(f"Status: {job.status}. Noticias encontradas: {job.found_count}.")
