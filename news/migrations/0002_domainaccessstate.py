from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("news", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="DomainAccessState",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("domain", models.CharField(max_length=255, unique=True)),
                ("robots_txt_url", models.URLField(blank=True, max_length=1200)),
                ("robots_txt_content", models.TextField(blank=True)),
                ("robots_fetched_at", models.DateTimeField(blank=True, null=True)),
                ("crawl_delay", models.FloatField(blank=True, null=True)),
                ("last_requested_at", models.DateTimeField(blank=True, null=True)),
                ("blocked_until", models.DateTimeField(blank=True, null=True)),
                ("last_status_code", models.PositiveIntegerField(blank=True, null=True)),
            ],
            options={
                "ordering": ["domain"],
                "indexes": [
                    models.Index(fields=["domain"], name="news_domain_domain_6e8b2b_idx"),
                    models.Index(fields=["blocked_until"], name="news_domain_blocked_9c4a0a_idx"),
                ],
            },
        ),
    ]
