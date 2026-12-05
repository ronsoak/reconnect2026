from datetime import timedelta
from unittest.mock import patch

from django.template.loader import render_to_string
from django.test import TestCase
from django.utils import timezone

from website.models import Articles, Clicks, Logic, Sites
from website.widgets import dynamic_widgets


class NewestAdditionsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.category = Logic.objects.create(logic_type="CATEGORY", value="Games")
        cls.other_category = Logic.objects.create(logic_type="CATEGORY", value="Cards")
        cls.tag = Logic.objects.create(logic_type="TAG", value="Industry")
        cls.sites = []
        for index in range(12):
            site = Sites.objects.create(
                name=f"Publication {index}", url=f"https://site{index}.example.com",
                rss_feed=f"https://site{index}.example.com/feed",
                description="Writing", article_count=0,
            )
            site.categories.add(cls.category)
            cls.sites.append(site)
            Articles.objects.bulk_create([
                Articles(
                    site=site, title=f"Article {index}-{number}",
                    url=f"{site.url}/{number}", image_url="https://example.com/image.jpg",
                    published=timezone.localdate() - timedelta(days=number),
                ) for number in range(15)
            ])
        cls.sites[0].tags.add(cls.tag)
        cls.sites[0].categories.set([cls.other_category])

    def test_five_newest_public_sites_and_links(self):
        response = self.client.get("/")
        self.assertEqual(
            [site.pk for site in response.context["newest_additions"]],
            [site.pk for site in reversed(self.sites[-5:])],
        )
        self.assertContains(response, 'id="newest-additions-title"', count=1)
        self.assertTemplateUsed(response, "components/newest_additions.html")
        self.assertContains(response, f'href="/publications/{self.sites[-1].pk}/"')
        widget = render_to_string(
            "components/newest_additions.html",
            {"newest_additions": response.context["newest_additions"]},
        )
        self.assertNotIn('href="/publications/"', widget)

    def test_site_type_and_tags_follow_name_with_missing_metadata_omitted(self):
        site = self.sites[-1]
        site.site_type = Logic.objects.create(logic_type="SITE_TYPE", value="Substack")
        site.save(update_fields=["site_type"])
        reviews = Logic.objects.create(logic_type="TAG", value="Reviews")
        site.tags.add(reviews, self.tag)
        html = render_to_string(
            "components/newest_additions.html", dynamic_widgets([]),
        )
        self.assertInHTML(
            f'<li class="newest-additions__site">'
            f'<h3 class="newest-additions__name"><a href="/publications/{site.pk}/">'
            f'{site.name}</a></h3>'
            '<p class="newest-additions__type">Substack</p>'
            '<ul class="newest-additions__tags"><li>Industry,</li><li>Reviews</li></ul>'
            '</li>',
            html,
        )
        without_metadata = self.sites[-2]
        self.assertInHTML(
            f'<li class="newest-additions__site">'
            f'<h3 class="newest-additions__name">'
            f'<a href="/publications/{without_metadata.pk}/">{without_metadata.name}</a>'
            '</h3></li>',
            html,
        )

    def test_widget_metadata_renders_without_per_site_queries(self):
        site_type = Logic.objects.create(logic_type="SITE_TYPE", value="Substack")
        Sites.objects.filter(pk__in=[site.pk for site in self.sites[-5:]]).update(
            site_type=site_type,
        )
        for site in self.sites[-5:]:
            site.tags.add(self.tag)
        context = dynamic_widgets([])
        with self.assertNumQueries(0):
            html = render_to_string("components/newest_additions.html", context)
        self.assertEqual(html.count('class="newest-additions__type"'), 5)
        self.assertEqual(html.count('class="newest-additions__tags"'), 5)

    def test_hidden_empty_and_hidden_article_only_sites_excluded(self):
        Sites.objects.filter(pk=self.sites[-1].pk).update(hidden=True)
        Articles.objects.filter(site=self.sites[-2]).update(hidden=True)
        Articles.objects.filter(site=self.sites[-3]).update(site_hide=True)
        Articles.objects.filter(site=self.sites[-4]).delete()
        response = self.client.get("/")
        self.assertEqual(
            [site.pk for site in response.context["newest_additions"]],
            [site.pk for site in reversed(self.sites[:-4])][:5],
        )

    def test_category_and_focus_filters_and_saved_cookie(self):
        url = f"/?apply=1&category={self.other_category.pk}&tag={self.tag.pk}"
        for path in (url, "/"):
            response = self.client.get(path)
            self.assertEqual(
                [site.pk for site in response.context["newest_additions"]],
                [self.sites[0].pk],
            )

    def test_actual_markup_position_at_source_targets(self):
        for after in (10, 20):
            with self.subTest(after=after), patch(
                "website.widgets.widget_slots",
                return_value=[{"kind": "newest", "after": after}],
            ):
                response = self.client.get("/")
            html = response.content.decode()
            before_widget = html.split('id="newest-additions-title"')[0]
            self.assertEqual(before_widget.count('class="feed-card__link"'), after)
            self.assertEqual(len(response.context["cards"]), 100)

    def test_exactly_ten_cards_puts_widget_at_end(self):
        keep = list(Articles.objects.order_by("pk").values_list("pk", flat=True)[:10])
        Articles.objects.exclude(pk__in=keep).delete()
        response = self.client.get("/")
        self.assertEqual(response.context["widget_slots"], [{"kind": "ticker", "after": 10}])
        self.assertNotContains(response, 'id="newest-additions-title"')

    def test_short_and_empty_feeds_omit_widget(self):
        keep = list(Articles.objects.order_by("pk").values_list("pk", flat=True)[:9])
        Articles.objects.exclude(pk__in=keep).delete()
        for empty in (False, True):
            if empty:
                Articles.objects.all().delete()
            response = self.client.get("/")
            self.assertNotContains(response, 'id="newest-additions-title"')

    def test_other_pages_have_no_widget(self):
        for path in ("/search/?q=Article",
                     f"/publications/{self.sites[0].pk}/", "/publications/", "/about/"):
            with self.subTest(path=path):
                self.assertNotContains(self.client.get(path), 'id="newest-additions-title"')

    def test_ordered_feeds_include_all_widgets_on_each_page_without_changing_order(self):
        click_type = Logic.objects.create(logic_type="CLICK_TYPE", value="Article")
        Clicks.objects.bulk_create([
            Clicks(type=click_type, article=str(article.pk), date=timezone.localdate())
            for article in Articles.objects.order_by("pk")[:3]
        ])
        for feed in ("newest", "popular"):
            for page in (1, 2):
                with self.subTest(feed=feed, page=page):
                    response = self.client.get(f"/{feed}/?page={page}")
                    self.assertContains(response, 'id="newest-additions-title"', count=1)
                    self.assertContains(response, 'aria-label="Recent articles"', count=1)
                    self.assertContains(response, 'id="highlight-reel-title"', count=1)
                    self.assertContains(response, 'src="/static/js/feed_widgets.js"')
                    self.assertNotContains(response, 'class="refresh-button')
                    self.assertEqual(response.context["page_obj"].number, page)
                    self.assertEqual(response.context["widget_slots"], [
                        {"kind": "ticker", "after": 10},
                        {"kind": "newest", "after": 20},
                        {"kind": "highlight", "after": 30},
                    ])
                    self.assertEqual(
                        [card.item.pk for card in response.context["cards"]],
                        [article.pk for article in response.context["page_obj"].object_list],
                    )

    def test_ordered_widgets_respect_filters_and_short_page_omission(self):
        for feed in ("newest", "popular"):
            response = self.client.get(
                f"/{feed}/?apply=1&category={self.other_category.pk}&tag={self.tag.pk}"
            )
            self.assertEqual(
                [site.pk for site in response.context["newest_additions"]],
                [self.sites[0].pk],
            )
            self.assertTrue(all(
                article.site_id == self.sites[0].pk
                for article in response.context["ticker_articles"]
            ))
        keep = list(Articles.objects.values_list("pk", flat=True)[:9])
        Articles.objects.exclude(pk__in=keep).delete()
        for feed in ("newest", "popular"):
            response = self.client.get(f"/{feed}/?reset=1", follow=True)
            self.assertFalse(response.context["widget_slots"])
            self.assertNotContains(response, 'data-feed-widget=')
