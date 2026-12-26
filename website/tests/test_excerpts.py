from io import StringIO
from unittest.mock import MagicMock, patch

import requests
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError, transaction
from django.test import RequestFactory, SimpleTestCase, TestCase

from website.excerpts import MAX_HEAD_BYTES, clean_excerpt, feed_excerpt, fetch_head_excerpt, page_excerpt
from website.models import Articles, Sites
from website.safe_fetch import UnsafeURL


FEED = b"""<?xml version="1.0"?>
<rss version="2.0"><channel><title>Example</title><link>https://example.com</link>
<description>Example</description>
<item><title>First</title><link>https://example.com/first</link>
<description><![CDATA[<p>First &amp; second</p><p>More text</p>]]></description></item>
<item><title>Second</title><link>https://example.com/second</link></item>
</channel></rss>"""
PAGE = '<html><head><meta property="og:description" content="Page &amp; preview"></head></html>'


class ExcerptExtractionTests(SimpleTestCase):
    def test_feed_html_and_entity_decoding_and_limit(self):
        self.assertEqual(
            feed_excerpt({"summary": "<p>Hello &amp; welcome</p><script>bad()</script><p>World</p>"}),
            "Hello & welcome World",
        )
        self.assertEqual(len(clean_excerpt("x" * 251)), 250)
        self.assertEqual(clean_excerpt("  \n  "), "")

    def test_page_metadata_priority_and_fallback(self):
        page = ('<meta name="description" content="Standard"><meta property="og:description" '
                'content="Preferred &amp; clean">')
        self.assertEqual(page_excerpt(page), "Preferred & clean")
        self.assertEqual(page_excerpt('<meta name="twitter:description" content="Tweet">'), "Tweet")
        self.assertEqual(page_excerpt("<p>No description</p>"), "")

    def make_stream(self, chunks, encoding="utf-8"):
        response = MagicMock()
        response.__enter__.return_value = response
        response.url = "https://example.com/article"
        response.encoding = encoding
        response.iter_content.return_value = iter(chunks)
        session = MagicMock()
        session.get.return_value = response
        return session, response

    def test_head_fetch_stops_before_large_body_and_preserves_metadata_priority(self):
        def chunks():
            yield (b'<html><head><meta name="description" content="Standard">'
                   b'<script>const text = "</head>";</script>')
            yield b'<meta property="og:description" content="Caf\xc3'
            yield b'\xa9"></he'
            yield b'ad><body><meta property="og:description" content="Body">'
            self.fail("The response body should not be read after the head")

        session, response = self.make_stream(chunks())
        self.assertEqual(fetch_head_excerpt(session, response.url), "Café")
        response.__exit__.assert_called_once()

    def test_head_fetch_accepts_small_head_followed_by_oversized_body_in_same_chunk(self):
        session, response = self.make_stream([
            b'<head><meta name="description" content="Preview"></head>' + b"x" * MAX_HEAD_BYTES,
        ])
        self.assertEqual(fetch_head_excerpt(session, response.url), "Preview")

    def test_head_fetch_accepts_head_exactly_at_two_mib_limit(self):
        prefix = b"<head>"
        suffix = b'<meta name="description" content="At the limit"></head>'
        head = prefix + b"x" * (MAX_HEAD_BYTES - len(prefix) - len(suffix)) + suffix
        session, response = self.make_stream([head[:MAX_HEAD_BYTES // 2], head[MAX_HEAD_BYTES // 2:]])
        self.assertEqual(fetch_head_excerpt(session, response.url), "At the limit")

    def test_head_fetch_rejects_head_larger_than_two_mib(self):
        session, response = self.make_stream([b"<head>" + b"x" * MAX_HEAD_BYTES, b"</head>"])
        with self.assertRaisesMessage(UnsafeURL, f"HTML head is larger than {MAX_HEAD_BYTES} bytes"):
            fetch_head_excerpt(session, response.url)
        response.__exit__.assert_called_once()

    def test_head_fetch_stops_at_body_and_ignores_body_metadata(self):
        session, response = self.make_stream([
            b'<html><head><meta name="description" content="Head">'
            b'<body><meta property="og:description" content="Body">',
        ])
        self.assertEqual(fetch_head_excerpt(session, response.url), "Head")

    def test_head_fetch_reports_http_errors(self):
        session, response = self.make_stream([])
        response.raise_for_status.side_effect = requests.HTTPError("403 Forbidden")
        with self.assertRaises(requests.HTTPError):
            fetch_head_excerpt(session, response.url)
        response.__exit__.assert_called_once()

    def test_head_fetch_uses_detected_encoding_when_header_has_none(self):
        session, response = self.make_stream([b'<head><meta name="description" content="caf\xe9"></head>'], None)
        response.apparent_encoding = "windows-1252"
        self.assertEqual(fetch_head_excerpt(session, response.url), "café")


class ExcerptTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.site = Sites.objects.create(
            name="Example", url="https://example.com", rss_feed="https://example.com/feed",
        )
        cls.first = Articles.objects.create(site=cls.site, title="First", url="https://example.com/first")
        cls.second = Articles.objects.create(site=cls.site, title="Second", url="https://example.com/second")
        cls.saved = Articles.objects.create(
            site=cls.site, title="Saved", url="https://example.com/saved", excerpt="Keep this",
        )

    def test_model_and_admin_validate_maximum(self):
        request = RequestFactory().get("/")
        request.user = get_user_model()(is_active=True, is_staff=True, is_superuser=True)
        form = admin.site._registry[Articles].get_form(request)()
        self.assertIn("excerpt", form.fields)
        self.assertEqual(form.fields["excerpt"].max_length, 250)
        self.first.excerpt = "x" * 251
        with self.assertRaises(ValidationError) as error:
            self.first.full_clean()
        self.assertIn("excerpt", error.exception.message_dict)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Articles.objects.filter(pk=self.first.pk).update(excerpt="x" * 251)

    @patch("website.management.commands.backfill_excerpts.fetch_head_excerpt", return_value="Page & preview")
    @patch("website.management.commands.backfill_excerpts.fetch", return_value=(FEED, None))
    def test_backfill_does_not_overwrite_concurrent_edits(self, fetch_feed, fetch_page):
        def change_excerpt(*args, **kwargs):
            Articles.objects.filter(pk=self.second.pk).update(excerpt="Edited while running")
            return "Page & preview"

        fetch_page.side_effect = change_excerpt
        out = StringIO()
        call_command("backfill_excerpts", stdout=out)
        self.second.refresh_from_db()
        self.assertEqual(self.second.excerpt, "Edited while running")
        self.assertIn("excerpt changed or article is no longer public", out.getvalue())

    @patch("website.management.commands.backfill_excerpts.fetch_head_excerpt", return_value="Page & preview")
    @patch("website.management.commands.backfill_excerpts.fetch", return_value=(FEED, None))
    def test_backfill_only_attempts_public_articles_without_excerpts(self, fetch_feed, fetch_page):
        hidden_site = Sites.objects.create(
            name="Hidden", url="https://hidden.example", rss_feed="https://hidden.example/feed", hidden=True,
        )
        hidden_article = Articles.objects.create(
            site=self.site, title="Hidden", url="https://example.com/hidden", hidden=True,
        )
        site_hidden_flag = Articles.objects.create(
            site=self.site, title="Site flag", url="https://example.com/site-flag", site_hide=True,
        )
        hidden_publication_article = Articles.objects.create(
            site=hidden_site, title="Hidden site", url="https://hidden.example/story",
        )
        out = StringIO()
        call_command("backfill_excerpts", stdout=out)
        self.first.refresh_from_db()
        self.second.refresh_from_db()
        self.saved.refresh_from_db()
        self.assertEqual(self.first.excerpt, "First & second More text")
        self.assertEqual(self.second.excerpt, "Page & preview")
        self.assertEqual(self.saved.excerpt, "Keep this")
        for article in (hidden_article, site_hidden_flag, hidden_publication_article):
            article.refresh_from_db()
            self.assertEqual(article.excerpt, "")
        self.assertEqual(fetch_feed.call_count, 1)
        self.assertEqual(fetch_page.call_count, 1)
        self.assertIn("Attempted 2;", out.getvalue())
        fetch_feed.reset_mock()
        fetch_page.reset_mock()
        out = StringIO()
        call_command("backfill_excerpts", stdout=out)
        self.assertIn("Attempted 0;", out.getvalue())
        fetch_feed.assert_not_called()
        fetch_page.assert_not_called()

    @patch("website.management.commands.backfill_excerpts.fetch_head_excerpt", return_value="Page & preview")
    @patch("website.management.commands.backfill_excerpts.fetch", return_value=(FEED, None))
    def test_backfill_rechecks_visibility_before_saving(self, fetch_feed, fetch_page):
        def hide_site(*args, **kwargs):
            Sites.objects.filter(pk=self.site.pk).update(hidden=True)
            return "Page & preview"

        fetch_page.side_effect = hide_site
        out = StringIO()
        call_command("backfill_excerpts", stdout=out)
        self.second.refresh_from_db()
        self.assertEqual(self.second.excerpt, "")
        self.assertIn("article is no longer public", out.getvalue())

    @patch("website.management.commands.backfill_excerpts.fetch_head_excerpt", return_value="Page & preview")
    @patch("website.management.commands.backfill_excerpts.fetch", return_value=(FEED, None))
    def test_backfill_preview_and_save_only_blanks(self, fetch_feed, fetch_page):
        out = StringIO()
        call_command("backfill_excerpts", "--dry-run", stdout=out)
        self.assertIn("First & second More text", out.getvalue())
        self.assertIn("Page & preview", out.getvalue())
        self.first.refresh_from_db()
        self.assertEqual(self.first.excerpt, "")
        self.assertEqual(fetch_feed.call_count, 1)
        self.assertEqual(fetch_page.call_count, 1)
        call_command("backfill_excerpts", stdout=StringIO())
        self.first.refresh_from_db()
        self.second.refresh_from_db()
        self.saved.refresh_from_db()
        self.assertEqual(self.first.excerpt, "First & second More text")
        self.assertEqual(self.second.excerpt, "Page & preview")
        self.assertEqual(self.saved.excerpt, "Keep this")

    @patch("website.management.commands.backfill_excerpts.fetch_head_excerpt", side_effect=UnsafeURL("blocked"))
    @patch("website.management.commands.backfill_excerpts.fetch", side_effect=requests.ConnectionError("offline"))
    def test_backfill_reports_failed_feed_and_pages(self, fetch_feed, fetch_page):
        err = StringIO()
        with self.assertRaises(CommandError):
            call_command("backfill_excerpts", "--limit", "1", stdout=StringIO(), stderr=err)
        self.assertIn("feed for site", err.getvalue())
        self.assertIn("page fetch failed", err.getvalue())
        self.first.refresh_from_db()
        self.second.refresh_from_db()
        self.assertEqual(self.first.excerpt, "")
        self.assertEqual(self.second.excerpt, "")
        self.assertEqual(fetch_page.call_count, 1)

    @patch("website.management.commands.ingest_batch.fetch_text", return_value=(PAGE, "https://example.com/second"))
    @patch("website.management.commands.ingest_batch.fetch", return_value=(FEED, None))
    @patch("linkpreview.link_preview")
    def test_ingest_uses_feed_then_metadata_without_overwriting_existing(self, preview, fetch_feed, fetch_page):
        Articles.objects.filter(pk__in=[self.first.pk, self.second.pk]).delete()
        preview.return_value.image = ""
        call_command("ingest_batch", "0", "1", stdout=StringIO(), stderr=StringIO())
        self.assertEqual(Articles.objects.get(url="https://example.com/first").excerpt, "First & second More text")
        self.assertEqual(Articles.objects.get(url="https://example.com/second").excerpt, "Page & preview")
        self.saved.refresh_from_db()
        self.assertEqual(self.saved.excerpt, "Keep this")

    @patch("website.management.commands.ingest_batch.fetch_text", side_effect=requests.ConnectionError("offline"))
    @patch("website.management.commands.ingest_batch.fetch", return_value=(FEED, None))
    def test_ingest_keeps_rss_excerpt_when_article_page_fails(self, fetch_feed, fetch_page):
        Articles.objects.filter(pk__in=[self.first.pk, self.second.pk]).delete()
        errors = StringIO()
        call_command("ingest_batch", "0", "1", stdout=StringIO(), stderr=errors)
        self.assertEqual(Articles.objects.get(url=self.first.url).excerpt, "First & second More text")
        self.assertEqual(Articles.objects.get(url=self.second.url).excerpt, "")
        self.assertIn("Article preview unavailable", errors.getvalue())
