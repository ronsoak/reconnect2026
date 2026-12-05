"""Dynamic-page widget data and source-order spacing."""

import random
from datetime import timedelta

from django.conf import settings
from django.db.models import CharField, Count, F
from django.db.models.functions import Cast
from django.utils import timezone

from website.feed import FeedCard, visible_articles
from website.models import Clicks, Sites


WIDGET_MIN_CARDS = 10


def highlight_pool(category_ids=None, tag_ids=None, today=None):
    """Current-month click events, including RSS, not lifetime rank or publication date."""
    today = today or timezone.localdate()
    articles = (
        visible_articles(category_ids, tag_ids)
        .select_related("site").prefetch_related("site__categories")
    )
    public_ids = articles.order_by().annotate(
        click_id=Cast("pk", output_field=CharField()),
    ).values("click_id")
    counts = list(
        Clicks.objects.filter(
            type__logic_type="CLICK_TYPE", type__value__in=("Article", "RSS"),
            date__gte=today.replace(day=1), date__lte=today,
            article__in=public_ids,
        )
        .order_by().values("article").annotate(total=Count("pk"))
        .order_by("-total", "article")[:settings.HIGHLIGHT_POOL_SIZE]
    )
    by_id = articles.in_bulk([int(row["article"]) for row in counts])
    pool = []
    for row in counts:
        article = by_id.get(int(row["article"]))
        if article is not None:
            article.month_clicks = row["total"]
            pool.append(article)
    return pool


def widget_slots(card_count, kinds):
    """Fixed widget order and earliest targets, ten ordinary cards apart."""
    ordered = [kind for kind in ("ticker", "site-of-week", "newest", "highlight") if kind in kinds]
    return [
        {"kind": kind, "after": WIDGET_MIN_CARDS * (index + 1)}
        for index, kind in enumerate(ordered[:card_count // WIDGET_MIN_CARDS])
    ]


def dynamic_widgets(cards, category_ids=None, tag_ids=None):
    today = timezone.localdate()
    articles = visible_articles(category_ids, tag_ids)
    recent_ids = list(articles.filter(
        published__gte=today - timedelta(days=settings.TICKER_LOOKBACK_DAYS), published__lte=today,
    ).order_by().values_list("pk", flat=True))
    ticker_ids = random.sample(recent_ids, min(settings.TICKER_ARTICLE_COUNT, len(recent_ids)))
    ticker = articles.select_related("site").prefetch_related("site__categories").in_bulk(ticker_ids)
    newest = list(Sites.objects.filter(
        pk__in=articles.order_by().values("site_id"),
    ).select_related("site_type").prefetch_related("tags").order_by("-pk")[:5])
    pool = list(highlight_pool(category_ids, tag_ids, today))
    highlights = random.sample(pool, min(3, len(pool)))
    featured_site = Sites.objects.filter(site_of_week=True, hidden=False).first()
    featured_articles = []
    if featured_site:
        public = visible_articles().filter(site=featured_site)
        if public.filter(clicks__gt=0).count() >= 5:
            public = public.order_by("-clicks", F("published").desc(nulls_last=True), "-pk")
        else:
            public = public.order_by(F("published").desc(nulls_last=True), "-pk")
        featured_articles = list(public[:5])
    context = {
        "newest_additions": newest,
        "ticker_articles": [ticker[pk] for pk in ticker_ids],
        "highlight_cards": [FeedCard("article", article, "large") for article in highlights],
        "featured_site": featured_site,
        "featured_articles": featured_articles,
    }
    kinds = [
        kind for kind, available in (
            ("newest", newest), ("ticker", ticker_ids), ("site-of-week", featured_articles),
            ("highlight", highlights),
        ) if available
    ]
    context["widget_slots"] = widget_slots(len(cards), kinds)
    return context
