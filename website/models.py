# ===== ===== ===== ===== 
# Imports
# ===== ===== ===== ===== 
from django.core.exceptions import ValidationError      # Needed for clean validations i.e Category
from django.core.validators import MaxLengthValidator   # Enforces TextField limits outside forms
from django.db import models                            # Brings in models concept
from django.db import transaction                       # Needed for save overide
from django.db.models import F                          # Needed for math
from django.db.models import Q, UniqueConstraint        # Needed to limit logging run id value
from django.db.models.functions import Length
from django.db.models.lookups import LessThanOrEqual
from django.utils import timezone                       # needed for time delta 

# ===== ===== ===== ===== ===== ===== ===== ===== 
# Website Logic Model
# ===== ===== ===== ===== ===== ===== ===== ===== 
from django.db import models

class Logic(models.Model):
    # Drop down choices.
    LOGIC_CHOICES = [
        ('KEYWORD', 'Keyword'),
        ('CATEGORY', 'Category'),
        ('TAG', 'Tag'),
        ('SITE_TYPE', 'Site Type'),
        ('AD_SIZE', 'Advert Size'),
        ('CLICK_TYPE', 'Click Type'),
        ('SEARCH_PLACEHOLDER', 'Search Placeholder'),
        ('NEWSLETTER_EXCLUDED_TERM', 'Newsletter Excluded Term'),
    ]
    # Fields
    logic_type      = models.CharField(max_length=32,choices=LOGIC_CHOICES,help_text="Category of Logic",verbose_name="Logic Type",)
    value           = models.CharField(max_length=512,blank=False,null=False,help_text="Logic Value",verbose_name="Value",)
    # Metadata
    class Meta:
        unique_together = ('logic_type', 'value')
        db_table = "logic"
        ordering = ['logic_type', 'value']
        verbose_name = "Logic"
        verbose_name_plural = "Logic"
        indexes = [
            models.Index(fields=['logic_type']),  # For filtering by logic_type
            models.Index(fields=['value']),       # For filtering or searching by value
        ]
    # Methods
    def __str__(self):
        # show human-readable logic type and the value
        return f"{self.get_logic_type_display()} > {self.value}"

# ===== ===== ===== ===== ===== ===== ===== ===== 
# Sites 
# ===== ===== ===== ===== ===== ===== ===== =====
from django.db import models

class Sites(models.Model):
    # Fields 
    name            = models.CharField(max_length=256, blank=False, null=False, help_text="Name of the Site", verbose_name="Name")
    url             = models.URLField(blank=False, null=False, help_text="Top level URL of the Site", verbose_name="Site URL")
    rss_feed        = models.URLField(blank=False, null=False, help_text="The URL of the Feed", verbose_name="Feed URL")
    site_type       = models.ForeignKey('Logic',on_delete=models.PROTECT,limit_choices_to={'logic_type': 'SITE_TYPE'},related_name='site_type',verbose_name="Type",help_text="Select a type for this site",null=True,)
    categories      = models.ManyToManyField('Logic',through="SiteCategory",limit_choices_to={'logic_type': 'CATEGORY'},related_name='site_categories',verbose_name="Categories",help_text="Select one or more categories for this site",)
    tags            = models.ManyToManyField('Logic',limit_choices_to={'logic_type': 'TAG'},related_name='site_tag',verbose_name="Tags",help_text="Select tags for this site",)
    bluesky         = models.CharField(max_length=256, blank=True, null=False, help_text="Bluesky Handle", verbose_name="Bluesky")
    modifier        = models.FloatField(default=2, blank=True, help_text="Rank Modifier", verbose_name="Modifier Value")
    last_article    = models.IntegerField(default=0, help_text="Days since last article", verbose_name="Last Article")
    article_count   = models.IntegerField(default=0, help_text="Count of articles under this site", verbose_name="Article Count")
    batch_num       = models.IntegerField(default=0, help_text="Ingest Batch Number", verbose_name="Batch Number")
    hidden          = models.BooleanField(default=False, help_text="Is this site hidden?", verbose_name="Site Hidden")
    dormant         = models.BooleanField(default=False, help_text="Hidden for inactivity and eligible for automatic recovery. Clear this to keep a site hidden permanently.", verbose_name="Dormant")
    site_of_week    = models.BooleanField(default=False, help_text="Currently selected by the weekly nomination command.", verbose_name="Site of the Week")
    previously_nominated = models.BooleanField(default=False, help_text="Selected as Site of the Week at least once.", verbose_name="Previously nominated")
    auto_post       = models.BooleanField(default=True, help_text="Can this site's articles be automatically posted to social media?", verbose_name="Auto Post")
    load_error      = models.BooleanField(default=False, help_text="Has this site had a load error?", verbose_name="Load Error")
    recap           = models.BooleanField(default=True, help_text="Include this site's articles in the weekly newsletter recap?", verbose_name="Include in Recap")
    description     = models.TextField(max_length=2000, blank=False, null=False, help_text="Explanation of the site", verbose_name="Site Description")
    # Metadata
    class Meta:
        db_table = "sites"
        ordering = ['name']
        verbose_name = "Sites"
        verbose_name_plural = "Sites"
        constraints = [
            models.UniqueConstraint(fields=["url"], name='unique_site_url'),
            models.UniqueConstraint(fields=["site_of_week"], condition=Q(site_of_week=True), name="single_site_of_week"),
        ]
        indexes = [
            models.Index(fields=['name']),        # For searching or ordering by name
            # Visible sites and the ingest batch lookup
            models.Index(fields=['batch_num', 'hidden', 'load_error'], name='site_batch_idx'),
        ]
    # Methods
    def clean(self):
        """
        Custom clean method to preprocess the bluesky field.
        Removes any '@' signs from the bluesky handle.
        """
        if self.bluesky:
            self.bluesky = self.bluesky.replace('@', '')

    def __str__(self):
        return self.name


class SiteCategory(models.Model):
    site = models.ForeignKey(Sites, on_delete=models.CASCADE, related_name="category_links")
    category = models.ForeignKey(
        Logic, on_delete=models.PROTECT, related_name="site_category_links",
        limit_choices_to={"logic_type": "CATEGORY"},
    )

    class Meta:
        db_table = "site_categories"
        constraints = [
            models.UniqueConstraint(fields=["site", "category"], name="unique_site_category")
        ]


# ===== ===== ===== ===== ===== ===== ===== ===== 
# Articles 
# ===== ===== ===== ===== ===== ===== ===== =====
class Articles(models.Model):
    # Fields
    title       = models.CharField(max_length=256,blank=False,null=False,help_text="", verbose_name="Article Title")
    excerpt     = models.TextField(max_length=250, validators=[MaxLengthValidator(250)], blank=True, default="", help_text="Optional article preview, up to 250 characters.", verbose_name="Excerpt")
    url         = models.URLField(blank=False,null=False, help_text="", verbose_name="Article URL")
    image_url   = models.CharField(max_length=512,blank=False,null=False,help_text="", verbose_name="Image Reference")
    site        = models.ForeignKey(Sites, on_delete=models.PROTECT)
    published   = models.DateField(null=True, blank=True, help_text="The date the article was published", verbose_name="Published Date")
    created     = models.DateTimeField(auto_now_add=True,null=True, blank=True, help_text="The date the article was created in the site", verbose_name="Created Date") 
    run_id      = models.IntegerField(default=0, help_text="The id of the run that this article was part of", verbose_name="Run Id")
    boost       = models.FloatField(default=0,blank=False,help_text="Boosts the article artificially",verbose_name="Boost Count")
    clicks      = models.FloatField(default=0,blank=False,help_text="Count of link clicks",verbose_name="Click Count")
    modifier    = models.FloatField(default=1,blank=False,help_text="",verbose_name="Modifier Score")
    rank        = models.GeneratedField(
                    expression=((F("clicks")+ F("boost")) * F("modifier")),
                    output_field=models.IntegerField(default=0,blank=False,help_text="Rank in the feed", verbose_name="Rank Score"),
                    db_persist=True,
                )
    hidden      = models.BooleanField(default=False, help_text="The article is hidden", verbose_name="Article Hidden")
    site_hide   = models.BooleanField(default=False, help_text="The parent site is hidden", verbose_name="Site Hidden")
    manual_post = models.BooleanField(default=False, help_text="Post this to Bluesky, if parent site is blocked", verbose_name="Manual Post")
    bluesky     = models.BooleanField(default=False, help_text="The article has been posted to Bluesky", verbose_name="Article Posted to Bluesky")
    bluesky_rkey = models.CharField(max_length=13, blank=True, default="", editable=False, help_text="Reserved Bluesky record key for safe publishing retries.")
    # Metadata
    class Meta:
        db_table = "articles"
        ordering = ['-created']
        verbose_name = "Articles"
        verbose_name_plural = "Articles"
        constraints = [
            models.UniqueConstraint(fields=["url"], name='unique_url'),
            models.CheckConstraint(
                condition=LessThanOrEqual(Length("excerpt"), 250),
                name="article_excerpt_max_length",
            ),
        ]
        indexes = [
            # Feed pages: visible articles, newest first, ties by run_id (pool for Newest and the new bucket)
            models.Index(fields=['hidden', 'site_hide', '-published', 'run_id'], name='art_visible_published_idx'),
            # Feed pages: visible articles by rank, ties as the feed orders them (Popular page and the popular bucket)
            models.Index(fields=['hidden', 'site_hide', '-rank', '-published', 'run_id'], name='art_visible_rank_idx'),
            # Latest article per site (last_article) and per-site lookups
            models.Index(fields=['site', 'published'], name='art_site_published_idx'),
            # Articles from the latest ingest run (count_articles)
            models.Index(fields=['run_id'], name='art_run_id_idx'),
            # Default admin ordering
            models.Index(fields=['created']),
        ]
    # Methods 
    def __str__(self):
        return self.title
    
# ===== ===== ===== ===== ===== ===== ===== ===== 
# Logging
# ===== ===== ===== ===== ===== ===== ===== =====
class Logging(models.Model):
    # Drop down selection
    LOG_CHOICES = [
        ('INGEST_COMPLETE','Ingest Complete'),
        ('INGEST_ERROR', 'Ingest Error'),
        ('INGEST_RUN_ID', 'Ingest Run Number'),
        ('AGE_TASK', 'Age Task Result'),
        ('BATCH_TASK', 'Batch Sites Task Result'),
        ('HIDE_ARTICLES_TASK', 'Hide Articles Task Result'),
        ('HIDE_SITES_TASK', 'Hide Sites Task Result'),
        ('DORMANT_CHECK_TASK', 'Dormant Sites Check'),
        ('LAST_ARTICLE_TASK', 'Last Articles Task Result'),
        ('FILTER_ARTICLE_TASK', 'Filter Articles Task Result'),
        ('COUNT_ARTICLES', 'Articles Counted'),
        ('ANALYTICS_TASK', 'Analytics Task Result'),
    ]
    # Fields
    log_type = models.CharField(max_length=20, choices=LOG_CHOICES, help_text="Category of Log", verbose_name="Log Type")
    created  = models.DateTimeField(auto_now_add=True, null=True, blank=True, help_text="The date the log occured", verbose_name="Created Date")
    value    = models.TextField(max_length=9000, blank=False, null=False, help_text="Value of the log", verbose_name="Logging Output")
    # Metadata
    class Meta:
        db_table = "logging"
        ordering = ['-created']
        verbose_name = "Logging"
        verbose_name_plural = "Logging"
        indexes = [
            models.Index(fields=['log_type']),    # For filtering by log_type
            models.Index(fields=['created']),    # For ordering or filtering by created date
        ]
        constraints = [
            # Partial unique index: only enforces uniqueness when log_type == 'INGEST_RUN_ID'
            UniqueConstraint(
                fields=['log_type'],
                condition=Q(log_type='INGEST_RUN_ID'),
                name='unique_ingest_run_id'
            )
        ]
    # Methods 
    def __str__(self):
        return self.log_type
    

# ===== ===== ===== ===== ===== ===== ===== ===== 
# Clicks
# ===== ===== ===== ===== ===== ===== ===== =====
class Clicks(models.Model):
    # Fields
    type        = models.ForeignKey('Logic', on_delete=models.PROTECT, limit_choices_to={'logic_type': 'CLICK_TYPE'}, related_name='click_type', verbose_name="Click Type", help_text="The type of click registered",  null=True)
    article     = models.CharField(max_length=128,blank=False,null=False,help_text="", verbose_name="Article ID")
    site        = models.ForeignKey(Sites, on_delete=models.PROTECT,null=True)
    date        = models.DateField(default=timezone.now,help_text="",verbose_name="Vote Date")
    # Metadata
    class Meta:
        db_table = "clicks"
        ordering = ['date']
        verbose_name = "Clicks"
        verbose_name_plural = "Clicks"
        indexes = [
            # aggregate_clicks and purge_clicks both read one month of clicks by date
            models.Index(fields=['date']),
        ]
    # Methods 
    def __str__(self):
        return str(self.pk)

# ===== ===== ===== ===== ===== ===== ===== ===== 
# Analytics 
# ===== ===== ===== ===== ===== ===== ===== =====
class Analytics(models.Model):
    """
    Permanent monthly click totals, one row per article or advert per month.
    Filled from the Clicks model by the aggregate_clicks script, which lets Clicks be purged.
    Baseline rows instead capture imported totals, including zero, in the previous month.
    A normal month with no clicks has no row.
    """
    # Fields
    type        = models.ForeignKey('Logic', on_delete=models.PROTECT, limit_choices_to={'logic_type': 'CLICK_TYPE'}, related_name='analytics_type', verbose_name="Click Type", help_text="Article or Advert")
    object_id   = models.PositiveIntegerField(help_text="The id of the article or advert, depending on the type", verbose_name="Object ID")
    site        = models.ForeignKey(Sites, on_delete=models.PROTECT, null=True, blank=True, help_text="The article's site (blank for adverts)")
    month       = models.DateField(help_text="Always the first day of the month, e.g. 2026-09-01", verbose_name="Month")
    clicks      = models.PositiveIntegerField(default=0, help_text="Counted clicks in this month", verbose_name="Click Count")
    is_baseline = models.BooleanField(default=False, help_text="Imported click snapshot, not clicks measured during this month.")
    # Metadata
    class Meta:
        db_table = "analytics"
        ordering = ['-month', 'type', 'object_id']
        verbose_name = "Analytics"
        verbose_name_plural = "Analytics"
        constraints = [
            models.UniqueConstraint(fields=['type', 'object_id', 'month'], name='unique_analytics_month'),
        ]
        indexes = [
            models.Index(fields=['type', 'object_id', 'month']),  # One article or advert over time
            models.Index(fields=['month']),                       # Everything in a month
            models.Index(fields=['site', 'month']),               # A site over time
        ]
    # Methods
    def __str__(self):
        return f"{self.type_id}:{self.object_id} {self.month:%Y-%m}"

# ===== ===== ===== ===== ===== ===== ===== ===== 
# Adverts
# ===== ===== ===== ===== ===== ===== ===== =====
class Adverts(models.Model):
    # Fields 
    title       = models.CharField(max_length=256,blank=False,null=False,help_text="Title of Advert, not shown", verbose_name="Advert Title")
    message     = models.CharField(max_length=256,blank=False,null=False,help_text="Message shown in advert", verbose_name="Advert Message")
    site_name   = models.CharField(max_length=256,blank=True,null=True,help_text="The name of the site, shown to user", verbose_name="Advert Site")
    site_url    = models.URLField(blank=False,null=False, help_text="The link the advert goes to", verbose_name="Advert URL")
    image       = models.ImageField(upload_to="adverts/", blank=True, help_text="Optional image shown on the advert card", verbose_name="Advert Image")
    start_date  = models.DateField(null=False, blank=False, help_text="The start date of the advert", verbose_name="Start Date")
    end_date    = models.DateField(null=False, blank=False, help_text="The end date of the advert", verbose_name="End Date")
    concurrency = models.IntegerField(default=1, help_text="Maximum amount of times this can appear on a page", verbose_name="Concurrency")
    clicks      = models.FloatField(default=0, blank=False, help_text="Count of link clicks", verbose_name="Click Count")
    advert_size = models.ForeignKey('Logic', on_delete=models.PROTECT, limit_choices_to={'logic_type': 'AD_SIZE'}, related_name='advert_size', verbose_name="Advert Size", help_text="The size of this advert")
    priority    = models.BooleanField(default=False, help_text="Shown in the first 10 cards of the dynamic page. Only one advert can be the priority, untick the old one first", verbose_name="Priority Advert")
    # Metadata
    class Meta:
        db_table = "adverts"
        ordering = ['-end_date']
        verbose_name = "Adverts"
        verbose_name_plural = "Adverts"
        indexes = [
            models.Index(fields=['start_date']),  # For filtering or ordering by start date
            models.Index(fields=['end_date']),    # For filtering or ordering by end date
            models.Index(fields=['advert_size']), # For filtering by advert size
        ]
        constraints = [
            # At most one advert can have priority set, enforced by the database
            UniqueConstraint(fields=['priority'], condition=Q(priority=True), name='single_priority_advert'),
        ]
    # Methods 
    def clean(self):
        # Friendly message in the admin before the database constraint would fail
        super().clean()
        if self.priority:
            other = Adverts.objects.filter(priority=True).exclude(pk=self.pk).first()
            if other:
                raise ValidationError({'priority': f"Advert '{other.title}' (id {other.pk}) is already the priority advert. Untick it first."})
    def __str__(self):
        return str(self.pk)


class FrontPageNotice(models.Model):
    singleton_key = models.CharField(
        max_length=32,
        default="front-page",
        unique=True,
        editable=False,
    )
    message = models.TextField(
        help_text="Message shown in the notice banner on the front page.",
        verbose_name="Notice message",
    )
    is_active = models.BooleanField(
        default=False,
        help_text="Show this notice on the front page.",
        verbose_name="Show notice",
    )
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Front-page notice"
        verbose_name_plural = "Front-page notice"
        ordering = ["pk"]

    def __str__(self):
        return "Front-page notice"

# ===== ===== ===== ===== ===== ===== ===== =====
# Contact messages
# ===== ===== ===== ===== ===== ===== ===== =====
class ContactMessage(models.Model):
    # Drop down selection, shown as radio buttons on the About page
    REASON_CHOICES = [
        ("ADVERTISING", "Advertising"),
        ("SUGGEST_SITE", "Suggest a site"),
        ("OTHER", "Other"),
    ]
    # Fields
    name = models.CharField(max_length=100, verbose_name="Name")
    email = models.EmailField(max_length=254, verbose_name="Email")
    reason = models.CharField(max_length=20, choices=REASON_CHOICES, verbose_name="Reason")
    message = models.TextField(max_length=5000, verbose_name="Message")
    created = models.DateTimeField(auto_now_add=True, verbose_name="Received")
    email_sent = models.BooleanField(
        default=False,
        help_text="Ticked when the notification email was sent successfully.",
        verbose_name="Email sent",
    )
    handled = models.BooleanField(
        default=False,
        help_text="Tick once you have replied to or dealt with this message.",
        verbose_name="Handled",
    )

    class Meta:
        db_table = "contact_messages"
        ordering = ["-created"]
        verbose_name = "Contact message"
        verbose_name_plural = "Contact messages"

    def __str__(self):
        return f"{self.get_reason_display()} from {self.name}"


# ===== ===== ===== ===== ===== ===== ===== =====
# Bluesky scheduled posts and session
# ===== ===== ===== ===== ===== ===== ===== =====
class ScheduledPost(models.Model):
    """A recurring custom Bluesky post, posted once on each selected day."""
    WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
    # Fields
    name      = models.CharField(max_length=100, help_text="Admin label only; never posted.", verbose_name="Name")
    text      = models.TextField(
                    max_length=300, validators=[MaxLengthValidator(300)],
                    help_text="Exact post text, up to 300 characters. Write links in full, starting with https://, "
                              "so they become clickable. #hashtags are made clickable too.",
                    verbose_name="Post text")
    active    = models.BooleanField(default=True, help_text="Untick to stop posting without losing the text or history.", verbose_name="Active")
    post_time = models.TimeField(help_text="Local site time. Posts go out on the first scheduled run at or after this time.", verbose_name="Post time")
    monday    = models.BooleanField(default=True, verbose_name="Mon")
    tuesday   = models.BooleanField(default=True, verbose_name="Tue")
    wednesday = models.BooleanField(default=True, verbose_name="Wed")
    thursday  = models.BooleanField(default=True, verbose_name="Thu")
    friday    = models.BooleanField(default=True, verbose_name="Fri")
    saturday  = models.BooleanField(default=True, verbose_name="Sat")
    sunday    = models.BooleanField(default=True, verbose_name="Sun")
    created   = models.DateTimeField(auto_now_add=True)
    updated   = models.DateTimeField(auto_now=True)
    # Metadata
    class Meta:
        db_table = "scheduled_posts"
        ordering = ["post_time", "name"]
        verbose_name = "Scheduled post"
        verbose_name_plural = "Scheduled posts"
    # Methods
    def runs_on(self, date):
        return getattr(self, self.WEEKDAYS[date.weekday()])

    def clean(self):
        super().clean()
        if not (self.text or "").strip():
            raise ValidationError({"text": "Enter the text to post."})
        if self.active and not any(getattr(self, day) for day in self.WEEKDAYS):
            raise ValidationError("Select at least one day, or untick Active.")

    def __str__(self):
        return self.name


class ScheduledPostRun(models.Model):
    """One scheduled occurrence: reserves a record key so retries never double-post."""
    # Fields
    scheduled_post = models.ForeignKey(ScheduledPost, on_delete=models.CASCADE, related_name="runs", verbose_name="Scheduled post")
    date           = models.DateField(help_text="Local date of the scheduled occurrence.", verbose_name="Date")
    text           = models.TextField(max_length=300, help_text="Text reserved for this occurrence.", verbose_name="Text")
    bluesky_rkey   = models.CharField(max_length=13, help_text="Reserved Bluesky record key for safe publishing retries.")
    uri            = models.CharField(max_length=512, blank=True, default="", verbose_name="Bluesky URI")
    posted_at      = models.DateTimeField(null=True, blank=True, verbose_name="Posted at")
    error          = models.CharField(max_length=500, blank=True, default="", help_text="Most recent failure, cleared on success.", verbose_name="Last error")
    created        = models.DateTimeField(auto_now_add=True)
    # Metadata
    class Meta:
        db_table = "scheduled_post_runs"
        ordering = ["-date", "-created"]
        verbose_name = "Scheduled post history"
        verbose_name_plural = "Scheduled post history"
        constraints = [
            models.UniqueConstraint(fields=["scheduled_post", "date"], name="unique_scheduled_post_date"),
        ]
    # Methods
    def __str__(self):
        return f"{self.scheduled_post} {self.date}"


class BlueskySession(models.Model):
    """Reusable Bluesky login. Tokens are encrypted with a key derived from SECRET_KEY."""
    # Fields
    identifier     = models.CharField(max_length=256, unique=True, help_text="BLUESKY_IDENTIFIER this session belongs to.")
    did            = models.CharField(max_length=256, verbose_name="Account DID")
    tokens         = models.TextField(help_text="Encrypted access and refresh tokens.")
    access_expires = models.DateTimeField(null=True, blank=True, help_text="When the current access token expires.")
    updated        = models.DateTimeField(auto_now=True)
    # Metadata
    class Meta:
        db_table = "bluesky_session"
        verbose_name = "Bluesky session"
        verbose_name_plural = "Bluesky session"
    # Methods
    def __str__(self):
        return self.identifier
