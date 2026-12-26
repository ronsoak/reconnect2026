"""
Fill blank public-article excerpts from their RSS feed or article page metadata.

Examples:
    python manage.py backfill_excerpts --dry-run --limit 50
    python manage.py backfill_excerpts --limit 50
    python manage.py backfill_excerpts
"""
import feedparser
import requests

from django.core.management.base import BaseCommand, CommandError

from website.excerpts import feed_excerpt, page_excerpt
from website.feed import visible_articles
from website.safe_fetch import UnsafeURL, build_safe_session, fetch, fetch_text


class Command(BaseCommand):
    help = "Fill blank public-article excerpts using RSS summaries first, then page metadata."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Fetch and report previews without saving.")
        parser.add_argument("--limit", type=int, default=0, help="Maximum articles to try (0 = all).")
        parser.add_argument("--request-timeout", type=float, default=10.0, help="HTTP timeout in seconds.")

    def handle(self, *args, **options):
        limit = options["limit"]
        timeout = options["request_timeout"]
        if limit < 0 or timeout <= 0:
            raise CommandError("--limit must be non-negative and --request-timeout must be positive.")
        articles = visible_articles().filter(excerpt="").select_related("site").order_by("-published", "pk")
        if limit:
            articles = articles[:limit]
        session = build_safe_session(retries=1, user_agent="django-ingest-bot/1.0")
        feeds = {}
        found = saved = failures = attempted = 0
        try:
            for article in articles.iterator():
                attempted += 1
                site = article.site
                if site.pk not in feeds:
                    feeds[site.pk] = {}
                    try:
                        content, _ = fetch(session, site.rss_feed, timeout=timeout)
                        parsed = feedparser.parse(content)
                        if parsed.bozo:
                            self.stderr.write(f"Warning: feed for site {site.pk} is malformed: {parsed.bozo_exception}")
                        for entry in parsed.entries:
                            link = entry.get("link") or entry.get("id")
                            excerpt = feed_excerpt(entry)
                            if link and excerpt:
                                feeds[site.pk][link] = excerpt
                    except (requests.RequestException, UnsafeURL) as exc:
                        self.stderr.write(f"Warning: feed for site {site.pk} could not be fetched: {exc}")

                excerpt = feeds[site.pk].get(article.url, "")
                source = "RSS"
                if not excerpt:
                    source = "page metadata"
                    try:
                        page, _ = fetch_text(session, article.url, timeout=timeout, max_bytes=1048576)
                        excerpt = page_excerpt(page)
                    except (requests.RequestException, UnsafeURL) as exc:
                        failures += 1
                        self.stderr.write(f"Article {article.pk}: page fetch failed: {exc}")
                        continue
                if not excerpt:
                    self.stdout.write(f"Article {article.pk}: no description found.")
                    continue
                found += 1
                if options["dry_run"]:
                    self.stdout.write(f"Article {article.pk} ({source}): {excerpt}")
                else:
                    updated = visible_articles().filter(pk=article.pk, excerpt="").update(excerpt=excerpt)
                    saved += updated
                    if not updated:
                        self.stdout.write(
                            f"Article {article.pk}: skipped; excerpt changed or article is no longer public."
                        )
        finally:
            session.close()
        self.stdout.write(
            f"Attempted {attempted}; found {found}; {'would save' if options['dry_run'] else 'saved'} "
            f"{found if options['dry_run'] else saved}; page fetch failures {failures}."
        )
        if failures:
            raise CommandError("Some article pages could not be fetched; review the errors and retry.")
