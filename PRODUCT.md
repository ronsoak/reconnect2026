# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- Readers looking to discover writing about video games, TTRPGs, trading card
  games and board games.
- The site owner, who manages publications and adverts and curates a weekly
  newsletter recap.

## Product Purpose

Reconnect aggregates writing from game-focused publications so readers can
discover articles from a broad range of sources. The site owner also uses it to
find and curate notable articles for a weekly newsletter. Success means helping
readers find useful writing and making the owner's regular curation work easier.

## Positioning

Reconnect brings independent writing across video games, TTRPGs, trading card
games and board games into one discovery feed, alongside a weekly
human-curated recap.

## Operating Context

- Commands support publication-feed ingestion several times a day; the deployed
  Railway schedule still requires verification.
- Readers visit to browse article feeds and search for articles.
- The owner manages publications, categories, tags, adverts and other site data
  through the Django admin.
- The owner prepares a weekly newsletter recap from the articles collected by
  the site.
- The intended deployment platform is Railway; local development uses Django
  and SQLite, with PostgreSQL intended for deployment.

## Capabilities and Constraints

- Article discovery includes dynamic, newest and popular feeds, category and
  tag filtering, and search.
- Articles come from publications; categories and tags are associated with
  publications.
- Adverts can appear among feed cards and have configurable sizes and dates.
- Article and advert clicks are tracked for ranking and analytics.
- Weekly/monthly newsletter previews and Markdown exports support the owner's
  recap workflow, combining website and RSS article click-throughs.
- Protected monthly/annual analytics reports cover adverts, publications and
  articles, with imported click baselines kept separate.
- Use Django templates and Bulma for the frontend; keep JavaScript minimal.
- The site must work on desktop, tablet and mobile.
- The name Reconnect is established and should be preserved.
- Public all-article/category RSS feeds and the article-posting Bluesky command
  are implemented. Their production configuration/scheduling is not confirmed.
- Recurring promotional Bluesky posts remain separate, unimplemented work.

## Brand Commitments

- Product name: Reconnect.

## Evidence on Hand

- The Django project contains working feed, search, admin, advert, click
  tracking and newsletter-export implementations.
- The repository includes concept images at
  `helper_image/Reconnect-Mobile-Concept.png` and
  `helper_image/Reconnect-Dekstop-Concept.png`. These are references, not
  confirmed requirements for a particular visual direction.
- The site aggregates real publication feeds and article records. Do not
  invent testimonials, readership figures or other product proof.

## Product Principles

- Make it easier to discover writing across the breadth of tabletop and video
  game communities.
- Bring multiple publications together without losing their identity or
  attribution.
- Support both everyday reader discovery and the owner's recurring editorial
  curation.
- Keep publication management practical for a site maintained by its owner.
- Preserve responsive access across desktop, tablet and mobile.
