# Reconnect: Development Guide and Remaining Work

## 1. Purpose and status

Reconnect is a Django website for discovering writing about video games, TTRPGs,
TCGs, tabletop games, and geek culture. It imports articles from publication RSS
feeds, offers several ways to browse them, and supports a weekly newsletter recap.

The main browsing features are implemented. The remaining work is primarily
production readiness, launch configuration, content review, and a few enhancements.
Do not treat implemented features as requests to rebuild them.

Status reviewed against the repository on **13 November 2026**. Repository code
cannot confirm whether Railway services, credentials, or schedules are configured.
Unchecked tasks below require implementation or confirmation, as stated.

## 2. Remaining work

### Production readiness and launch

- [ ] Prepare production settings: environment-driven debug/host/security
  configuration, PostgreSQL connection support, a production web server, and static
  file serving. Current settings still use SQLite and development defaults.
- [ ] Configure Railway web/database services, domain, HTTPS settings, persistent
  advert-image storage, and a database backup/restore routine.
- [ ] Configure and verify scheduled commands in Railway. The commands exist;
  their deployment is not confirmed. Include ingestion, maintenance, Bluesky
  article posting, monthly click aggregation/purging, and dormant-site recovery.
- [ ] Configure production Turnstile keys and SMTP; test contact submission,
  delivery, and saved messages when email delivery fails.
- [ ] Rehearse the final site/article imports against a backed-up test database,
  then perform the approved launch import. Seed Logic values before importing.
- [ ] Review privacy copy against actual hosting logs, retention, backups,
  cookies, embeds, and external services. Do not promise unconfigured retention
  periods or assume the privacy page settles consent requirements.
- [ ] Run the full test suite and resolve or explicitly account for failures.
  Complete manual mobile/tablet/desktop checks and production smoke tests.

Use [deployment_guide.md](deployment_guide.md) as the deployment checklist, but
verify each step against current code. It contains historical instructions and
is not evidence that a deployment step has been completed.

### Outstanding product and design work

- [ ] Choose the dark palette and replace the placeholder `-dark` values in
  [static/css/theme.css](static/css/theme.css); check contrast on cards,
  category dots, adverts and form fields afterwards.
- [ ] Choose and add a favicon and mobile/home-screen icon.
- [ ] Fix default images (designer needed)
- [ ] Redesign Highlight Reel
- [ ] Redesign Newsest Sites Widget
- [ ] Add Category Widget
- [ ] Fix Position on Widgets (ticker top, highlight reel middle?)
- [ ] Fix bad coloring and outlines on things
- [ ] Make a light overlay for light mode

### Editorial review and optional decisions

- [ ] Review the final About-page wording, biographies, credits, and destinations
  with the owner/designer. Profile links, the welcome-letter embed, and the signup
  embed already exist; do not recreate them as missing features.
- [X] Consider Redis/shared caching before running multiple web workers. The
  contact form currently uses a per-process cache rate limit.
- [X] Consider Celery only if requirements justify it. It is not implemented and
  is not a prerequisite for the documented Railway cron approach.
- [ ] Consider further motion and button polish as individual, approved tasks,
  not an open-ended redesign.

## 3. Working agreement

- Before editing, ask the owner to commit current work and make a backup.
  Inspect the worktree and preserve unrelated changes.
- Develop one feature at a time. Explain the change, validate it, and invite the
  owner to check it manually before moving on or deploying it.
- Read [website/models.py](website/models.py) before making changes.
- Before changing a model, inspect its relationships, queries, and migrations.
  Explain destructive or irreversible consequences first.
- Never delete existing data or run destructive imports/maintenance without
  explicit approval. Prefer supported dry runs and a backed-up test database.
- Use Django's ORM, existing helpers, and class-based views where appropriate.
  Keep business logic out of templates and API endpoints in the REST API.
- Keep pages modular: extend the shared layout and use reusable components in
  [templates/components/](templates/components/).
- Use Bulma. Put additional styling in
  [static/css/custom.css](static/css/custom.css); do not introduce Tailwind.
  Prefer Django-rendered HTML over unnecessary client-side rendering.
- Write clear command headers with purpose and run examples. Comment non-obvious
  behaviour rather than narrating straightforward code. Do not add AI-authorship
  comments.
- Add regression tests for meaningful behaviour changes. Update directly related
  documentation and reread it against the implementation.
- When this checklist changes, move completed work into the implemented summary
  rather than accumulating duplicate requirements.

## 4. Implemented behaviour to preserve

### Browsing, filtering, and cards

- Dynamic is the home feed; Newest and Popular are separate, paginated feeds.
  Dynamic mixes new, older random, and popular articles without duplicate articles.
  Sizes, shares, and selection windows use validated runtime settings.
- Category and Focus allow multiple selections. Choices are OR within each group
  and AND between groups. Apply submits them; Reset restores defaults. Website
  filter choices are remembered; API requests use explicit parameters.
- Sites can belong to multiple categories. Cards show the first two categories;
  article API items expose a `categories` list. Avoid duplicate query results
  when traversing the many-to-many relationship.
- Category/Focus and Apply/Reset are joined button pairs on the feeds and
  Publications page. The directory uses a styled native sort select.
- Publications defaults to Random. A URL token preserves Random order across
  directory/publication-article pagination; new visits without it reshuffle.
- Header/footer article totals have comma separators and reuse one count per
  request. The header counts up over 250ms unless reduced motion is requested;
  the footer number is static.
- Escape closes a filter dropdown and returns focus to its trigger without
  stealing focus from an outside control.
- Filter dropdowns show their full list; they scroll only when the window is
  too short, with a bottom fade signalling more options. Do not restore a fixed
  height cap.
- Cards use small (1x1), medium (1x2), and large (2x2) grid sizes, with a target
  distribution of 60%/30%/10%. Image eligibility and spacing rules take precedence.
- Cards show publication names, not publication dates. Unusable images keep cards
  small; fallback selection and broken-image handling are implemented. Valid GIFs
  can animate. Do not restore the old temporary placeholder requirement.
- Dynamic has a refresh control; all three main feeds have back-to-top controls.
  Floating controls avoid covering the footer.

### Adverts and widgets

- Active adverts support images, sizes, date windows, concurrency, click tracking,
  and priority placement within the first ten cards.
- Preserve the first-five-card exclusion, article spacing between adverts, and
  short-feed fallback rules. Do not shuffle Newest/Popular article ordering.
- Ticker, Site of the Week, Newest Sites, and Highlight Reel appear on the three main feeds,
  including pagination pages, when spacing and complete-row rules permit.
- The weekly manual `nominate_site_of_week` command selects an eligible public
  site, preferring sites not previously nominated. Site of the Week shows its
  top five public articles by lifetime clicks, or the five newest if fewer than
  five have clicks. It ignores Category/Focus filters and hides a hidden site.
- Other widgets respect Category/Focus filters. Highlight Reel selects from this month's
  article/RSS click leaders; it is not restricted to newly published articles.
  Preserve the responsive layout and gap-free grid planning.
- Widget order is locked: Ticker at the first eligible complete-row boundary, then site of the week,
  then Newest Sites, then Highlight Reel. Preserve ten cards before the first
  widget and ten cards/two complete rows between widgets; later widgets move
  back rather than overtaking earlier ones.

### Publications, search, RSS, and API

- Publications supports filtering and sorting; individual publication pages offer
  Newest, Popular, and Random article feeds without adverts.
- Search is at `/search/?q=`, matches article titles or publication names
  case-insensitively, ignores feed filters, and contains no adverts.
- Hidden articles and publications are excluded from public results.
- All-article and category RSS feeds exist, with dated public articles and tracked
  article click-throughs. Reading a feed itself is not counted as a click.
- RSS click-throughs have their own click type. Feed reads/subscriber estimates
  are not tracked; broader RSS audience measurement is not a launch requirement.
- Ordinary and RSS article redirects immediately exclude hidden publications,
  even before cached article visibility flags are synchronised.
- The read-only REST API, sitemap, and robots rules are implemented.
  `/search/` is disallowed in robots rules.

### Newsletter, analytics, ingestion, and Bluesky

- Admin newsletter previews and Markdown downloads support current/previous weeks
  and calendar months. Site-level `recap` eligibility and whole-word excluded
  terms apply; top sections and remaining-article lists are implemented. Rankings
  combine website Article and RSS click-throughs in the selected period.
- Protected analytics previews/Markdown exports cover adverts, publications and
  articles, monthly/annual/rolling periods, provisional current-month figures and
  separately displayed imported baselines. Raw Clicks admin search uses click-type names.
- Article/advert clicks, repeat-click protection, monthly Analytics aggregation,
  and guarded purging of aggregated Clicks are implemented.
- Guarded RSS fetching, batch ingestion, image checking/backfilling, ranking
  maintenance, and visibility synchronisation commands exist.
- Articles have optional 250-character excerpts collected from RSS summaries or
  page metadata, editable in admin, and a guarded blank-only backfill command.
  Excerpts are not displayed on cards.
- A failed post-ingest count refresh makes the command fail but preserves imports.
  Resolve the failure and use `count_articles --mode full` before retrying.
- `hide_sites` uses a 270-day default. Dormant recovery only checks sites that are
  both hidden and dormant, preserves individually hidden articles, and leaves
  ingestion to the next ingest run. Manually excluded sites must stay excluded.
- `post_bluesky` makes at most one post per run: a due admin `ScheduledPost`
  first, otherwise the oldest eligible article within its configured lookback.
  Preserve hidden-content checks, site `auto_post`, article `manual_post`, retry
  protection, mentions, and rich-link behaviour.
- Scheduled posts go out once per ticked weekday at or after their local post
  time, are skipped when later than the grace window, and reserve a record key
  per day in `ScheduledPostRun`. A failed scheduled post still lets the run post
  an article, then exits non-zero.
- The Bluesky login is reused through `BlueskySession` (tokens encrypted with a
  key derived from `SECRET_KEY`), refreshed when near expiry and recreated with
  the app password only when refresh fails.
- Bluesky uses all assigned categories as hashtags; `Geek Culture` maps to
  `#geek`. Do not reduce posting to the two categories displayed on cards.
- Article rich links use the excerpt as their description, or `From <publication>`
  when blank. Missing or unusable images use the existing local fallback artwork.

### Shared pages and administration

- The About page, public counts, Substack embeds, profile links, and credits exist.
- The contact form saves messages in admin and attempts email delivery, with
  honeypot, signed timing, rate limiting, and Turnstile protection.
- The responsive footer, privacy page, editable notice banner, editable search
  placeholders, and header logo are implemented.
- Auto/Light/Dark theming: colours are light/dark pairs in `static/css/theme.css`
  (custom.css holds no colour literals beyond image overlays and selection text).
  Auto follows the device; a footer control saves Light/Dark in `localStorage`
  and an inline head script applies it before paint. Green widgets and the
  footer look the same in both themes. Turnstile follows the chosen theme.

## 5. Data and import guidance

- Publications live in `Sites`; categories and Focus tags belong to publications,
  not directly to articles. `SiteCategory` is the category through model.
- `Logic` holds categories, tags, site types, advert sizes, click types, article
  filtering terms, newsletter exclusions, and search placeholders.
- `Articles`, `Adverts`, `Clicks`, `Analytics`, and `Logging` serve different
  purposes. Consult the models rather than inferring fields from old requirements.
- The eight final site CSVs are in [migration/](migration/).
  File preparation does not prove a live import. Keep reviewed source files and
  backups separate from import outputs.
- Preserve publication names for article matching, hidden flags, and approved
  modifier values. Do not silently rename publications to fix display artefacts.
- The importer matches existing sites by URL. `category` and `tags` use semicolon
  separators and must match seeded Logic values.
- Important importer limitations: blank tags leave existing tags unchanged;
  omitted `recap` leaves existing values unchanged and defaults new sites to true.
  `dormant` and `article_count` are not imported. Inspect the final CSV flags before
  updating an existing database; defaults can overwrite reviewed site settings.
- Use [import_sites.py](website/management/commands/import_sites.py) as the exact
  format reference. A dry run previews lookup/parsing; it is not a substitute for
  rehearsing a real import into an isolated database.

## 6. Design reference

- Keep the logo, search, and navigation in the shared top section. Design for
  mobile, tablet, and desktop; keep keyboard access and reduced motion usable.
- Concept images are in [helper_image/](helper_image/), including the mobile and
  desktop concepts. Existing approved components take precedence over old sketches.
- Brand palette: green `#00ef6c` (sparingly), dark grey `#353032`, background
  `#f5f6f2`, alternate background `#dbdbd9`.
- Category palette: Video Games `#0013ff`, TTRPGs `#ffe422`, Tabletop `#8c2918`,
  TCGs `#ffa1d2`. Do not invent a Geek Culture colour without agreement.

## 7. Reference files and validation

- [readme.md](readme.md): setup, API, runtime tuning, feature behaviour, and commands.
- [deployment_guide.md](deployment_guide.md): production preparation and cron plan.
- [advertising_guide.md](advertising_guide.md): advert image guidance.
- [website/seed_data.py](website/seed_data.py): seeded Logic values.
- [website/management/commands/](website/management/commands/): command flags and
  usage examples; check these before running maintenance.

Use the local virtual environment (`.venv/bin/python` if not activated). Run the
smallest relevant tests first; run the full suite before launch or broad changes:

```sh
python manage.py check
python manage.py test website.tests.test_publications
python manage.py test website
node --test website/tests/js/feed_widgets.test.cjs
node --test website/tests/js/filters.test.cjs website/tests/js/header.test.cjs
```

For model changes, create/review migrations and apply them to the intended local
database after backup approval. Use `python manage.py makemigrations --check --dry-run`
to check migration consistency. Never treat passing unit tests as proof that
Railway configuration, email delivery, or scheduled jobs work.


## Parking lot 
This section is for new ideas, the items in this section should be deleted and integrated into the above documenation once built.

- Another way to categorize sites, but not for filtering. Instead there will be a new page (name not known yet) and it will show category titles and list sites underneath them. For example I would have a category for Cozy Games, and then all the sites that specialise in Cozy Games will be listed under that. Not all sites will get a category or will be shown, it wil provide another way for users to discover content.
- Change the look of drop down menus in admin, i hate it. 
- Curated lists? for example "articles about Steam" unsure on this one.
- front page shoulg minimize to a smaller compact size when peepl scroll