# Select a public, active publication for the Site of the Week widget.
#
# Preview: python manage.py nominate_site_of_week --dry-run
# Select:  python manage.py nominate_site_of_week
from datetime import timedelta
import random

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from website.models import Sites


class Command(BaseCommand):
    help = "Randomly nominate an eligible Site of the Week, preferring sites not previously nominated."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Preview a nomination without changing flags.")

    def handle(self, *args, **options):
        today = timezone.localdate()
        public = Q(articles__hidden=False, articles__site_hide=False)
        eligible = Sites.objects.filter(hidden=False).annotate(
            public_count=Count("articles", filter=public),
            recent_count=Count(
                "articles",
                filter=public & Q(articles__published__gte=today - timedelta(days=30),
                                  articles__published__lte=today),
            ),
        ).filter(public_count__gt=5, recent_count__gt=0)
        candidates = list(eligible.filter(previously_nominated=False).order_by("pk"))
        if not candidates:
            candidates = list(eligible.order_by("pk"))
        if not candidates:
            raise CommandError("No eligible sites found; the current Site of the Week was not changed.")

        chosen = random.choice(candidates)
        if options["dry_run"]:
            self.stdout.write(f"Dry run: would nominate {chosen.name} (ID {chosen.pk}); no changes made.")
            return
        with transaction.atomic():
            Sites.objects.filter(site_of_week=True).update(site_of_week=False)
            Sites.objects.filter(pk=chosen.pk).update(site_of_week=True, previously_nominated=True)
        self.stdout.write(self.style.SUCCESS(f"Site of the Week: {chosen.name} (ID {chosen.pk})."))
