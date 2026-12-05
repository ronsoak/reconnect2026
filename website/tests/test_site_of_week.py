from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from website.models import Articles, Logic, Sites
from website.widgets import dynamic_widgets


class SiteOfWeekTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.today = timezone.localdate()
        cls.site = Sites.objects.create(
            name="Featured", url="https://featured.example",
            rss_feed="https://featured.example/feed",
        )
        cls.articles = [
            Articles.objects.create(
                site=cls.site, title=f"Story {index}",
                url=f"https://featured.example/{index}",
                published=cls.today - timedelta(days=index),
                clicks=index,
            ) for index in range(8)
        ]

    def nominate(self, *args):
        output = StringIO()
        call_command("nominate_site_of_week", *args, stdout=output)
        return output.getvalue()

    def test_preview_and_nomination_prefer_never_nominated_then_allow_repeats(self):
        old = Sites.objects.create(
            name="Old choice", url="https://old.example", rss_feed="https://old.example/feed",
            site_of_week=True, previously_nominated=True,
        )
        with patch("website.management.commands.nominate_site_of_week.random.choice", side_effect=lambda items: items[0]):
            self.assertIn("would nominate Featured", self.nominate("--dry-run"))
            old.refresh_from_db()
            self.site.refresh_from_db()
            self.assertTrue(old.site_of_week)
            self.assertFalse(self.site.previously_nominated)
            self.nominate()
            old.refresh_from_db()
            self.site.refresh_from_db()
            self.assertFalse(old.site_of_week)
            self.assertTrue(self.site.site_of_week and self.site.previously_nominated)
            self.nominate()
            self.site.refresh_from_db()
            self.assertTrue(self.site.site_of_week)

    def test_eligibility_counts_public_articles_and_requires_recent_nonfuture_publication(self):
        Articles.objects.filter(site=self.site).update(published=self.today - timedelta(days=31))
        with self.assertRaises(CommandError):
            self.nominate()
        Articles.objects.filter(pk=self.articles[0].pk).update(published=self.today + timedelta(days=1))
        with self.assertRaises(CommandError):
            self.nominate()
        Articles.objects.filter(pk=self.articles[0].pk).update(published=self.today - timedelta(days=30))
        self.assertIn("Featured", self.nominate("--dry-run"))
        Articles.objects.filter(pk__in=[a.pk for a in self.articles[1:4]]).update(hidden=True)
        with self.assertRaises(CommandError):
            self.nominate()
        Articles.objects.filter(pk=self.articles[1].pk).update(hidden=False, site_hide=True)
        with self.assertRaises(CommandError):
            self.nominate()
        Articles.objects.filter(pk=self.articles[1].pk).update(site_hide=False)
        self.assertIn("Featured", self.nominate("--dry-run"))
        Sites.objects.filter(pk=self.site.pk).update(hidden=True)
        with self.assertRaises(CommandError):
            self.nominate()

    def test_no_eligible_site_preserves_current_selection(self):
        Sites.objects.filter(pk=self.site.pk).update(
            site_of_week=True, previously_nominated=True, hidden=True,
        )
        with self.assertRaisesMessage(CommandError, "current Site of the Week was not changed"):
            self.nominate()
        self.site.refresh_from_db()
        self.assertTrue(self.site.site_of_week)

    def test_database_enforces_only_one_featured_site(self):
        Sites.objects.filter(pk=self.site.pk).update(site_of_week=True)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Sites.objects.create(
                name="Other", url="https://other.example", rss_feed="https://other.example/feed",
                site_of_week=True,
            )

    def test_ranked_articles_and_fallback_use_only_public_articles(self):
        Sites.objects.filter(pk=self.site.pk).update(site_of_week=True)
        context = dynamic_widgets([])
        self.assertEqual(
            [article.pk for article in context["featured_articles"]],
            [article.pk for article in reversed(self.articles[3:])],
        )
        Articles.objects.filter(pk=self.articles[7].pk).update(hidden=True)
        Articles.objects.filter(pk=self.articles[6].pk).update(site_hide=True)
        context = dynamic_widgets([])
        self.assertEqual(
            [article.pk for article in context["featured_articles"]],
            [article.pk for article in reversed(self.articles[1:6])],
        )
        Articles.objects.filter(pk=self.articles[5].pk).update(clicks=0)
        context = dynamic_widgets([])
        self.assertEqual(
            [article.pk for article in context["featured_articles"]],
            [article.pk for article in self.articles[:5]],
        )

    def test_feed_rendering_ignores_filters_but_honors_hidden_site(self):
        Sites.objects.filter(pk=self.site.pk).update(site_of_week=True)
        category = Logic.objects.create(logic_type="CATEGORY", value="Other")
        focus = Logic.objects.create(logic_type="TAG", value="Other")
        other = Sites.objects.create(
            name="Other", url="https://other.example", rss_feed="https://other.example/feed",
        )
        other.categories.add(category)
        other.tags.add(focus)
        Articles.objects.bulk_create([
            Articles(site=other, title=f"Other {n}", url=f"https://other.example/{n}", published=self.today)
            for n in range(120)
        ])
        for feed in ("", "newest/", "popular/"):
            for page in (1, 2):
                response = self.client.get(f"/{feed}?apply=1&category={category.pk}&tag={focus.pk}&page={page}")
                self.assertContains(response, 'id="site-of-week-title"', count=1)
                self.assertEqual(response.context["featured_site"].pk, self.site.pk)
                for article in response.context["featured_articles"]:
                    self.assertContains(response, f'href="/go/{article.pk}/"')
        for path in ("/search/?q=Story", f"/publications/{self.site.pk}/"):
            self.assertNotContains(self.client.get(path), 'id="site-of-week-title"')
        Sites.objects.filter(pk=self.site.pk).update(hidden=True)
        response = self.client.get("/")
        self.assertNotContains(response, 'id="site-of-week-title"')
