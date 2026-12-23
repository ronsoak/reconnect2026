# ===== ===== ===== ===== 
# Imports
# ===== ===== ===== ===== 
from django import forms
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import GroupAdmin as DjangoGroupAdmin, UserAdmin as DjangoUserAdmin
from django.contrib.auth.models import Group
from django.urls import reverse
from django.utils.html import format_html
from website.models import (
    Logic,
    Sites,
    Articles,
    Logging,
    Adverts,
    Clicks,
    Analytics,
    FrontPageNotice,
    ContactMessage,
    ScheduledPost,
    ScheduledPostRun,
    BlueskySession,
)
from unfold.admin import ModelAdmin                                     # for the Admin theme
from unfold.contrib.forms.widgets import ArrayWidget, WysiwygWidget     # for the Admin theme
from unfold.widgets import UnfoldAdminCheckboxSelectMultipleWidget


class CheckboxRelationsMixin:
    def formfield_for_manytomany(self, db_field, request, **kwargs):
        kwargs["widget"] = UnfoldAdminCheckboxSelectMultipleWidget
        return super().formfield_for_manytomany(db_field, request, **kwargs)


admin.site.unregister(get_user_model())
admin.site.unregister(Group)


@admin.register(get_user_model())
class UserAdmin(CheckboxRelationsMixin, DjangoUserAdmin):
    filter_horizontal = ()


@admin.register(Group)
class GroupAdmin(CheckboxRelationsMixin, DjangoGroupAdmin):
    filter_horizontal = ()

# ===== ===== ===== ===== ===== ===== ===== ===== 
# Website Logic
# ===== ===== ===== ===== ===== ===== ===== ===== 
@admin.register(Logic)
class LogicAdmin(ModelAdmin):
    list_display=('logic_type','value')
    list_filter=['logic_type',]
    show_facets = admin.ShowFacets.ALWAYS
    search_fields = ['value']
    # Methods
    def get_ordering(self, request):
        return ['logic_type']
# ===== ===== ===== ===== ===== ===== ===== ===== 
# Sites
# ===== ===== ===== ===== ===== ===== ===== ===== 
class SitesAdminForm(forms.ModelForm):
    categories = forms.ModelMultipleChoiceField(
        queryset=Logic.objects.filter(logic_type="CATEGORY"),
        widget=UnfoldAdminCheckboxSelectMultipleWidget,
        help_text="Select one or more categories for this site.",
    )

    class Meta:
        model = Sites
        fields = '__all__'
        widgets = {"tags": UnfoldAdminCheckboxSelectMultipleWidget}

class SitesAdmin(ModelAdmin):
    form = SitesAdminForm

@admin.register(Sites)
class SiteAdmin(ModelAdmin):
    form = SitesAdminForm  # Use the custom form
    list_display = ('name', 'hidden', 'dormant', 'site_of_week', 'previously_nominated', 'article_count','last_article', 'site_type', 'categories_display')
    list_filter = ['modifier', 'hidden', 'dormant', 'site_of_week', 'previously_nominated', 'article_count','last_article', 'categories', 'load_error', 'recap', 'auto_post']
    readonly_fields = ('site_of_week', 'previously_nominated')
    list_per_page = 500
    actions = ['hide_site']
    show_facets = admin.ShowFacets.ALWAYS
    search_fields = ['name']

    # Methods
    def get_ordering(self, request):
        return ['name']

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("categories")

    @admin.display(description="Categories")
    def categories_display(self, obj):
        return ", ".join(category.value for category in obj.categories.all())

    def hide_site(self, request, queryset):
        queryset.update(hidden=True, dormant=False)
    hide_site.short_description = "Hidden"

    def save_model(self, request, obj, form, change):
        """
        Save the instance and its Many-to-Many relationships.
        """
        # Save the instance first
        super().save_model(request, obj, form, change)
        # Save Many-to-Many relationships
        form.save_m2m()

# ===== ===== ===== ===== ===== ===== ===== ===== 
# Articles
# ===== ===== ===== ===== ===== ===== ===== ===== 
@admin.register(Articles)
class ArticleAdmin(ModelAdmin):
    list_display=('title','rank','site','published','hidden','site_hide')
    list_filter=['hidden','site_hide','site', 'bluesky', 'manual_post']
    actions = ['mark_as_hidden']
    show_facets = admin.ShowFacets.ALWAYS
    search_fields = ['title']
    # Methods
    def get_ordering(self, request):
        return ['-published']

    def mark_as_hidden(self, request, queryset):
        queryset.update(hidden = True)
    mark_as_hidden.short_description = "Hidden"

# ===== ===== ===== ===== ===== ===== ===== ===== 
# Logging
# ===== ===== ===== ===== ===== ===== ===== ===== 
@admin.register(Logging)
class LogicAdmin(ModelAdmin):
    list_display=('log_type','created','value')
    list_filter=['log_type']
    show_facets = admin.ShowFacets.ALWAYS
    search_fields = ['value']
    # Methods
    def get_ordering(self, request):
        return ['log_type']

# ===== ===== ===== ===== ===== ===== ===== ===== 
# Adverts
# ===== ===== ===== ===== ===== ===== ===== ===== 
@admin.register(Adverts)
class AdvertAdmin(ModelAdmin):
    list_display=('title','site_name','start_date','end_date','priority','image')
    list_filter=['priority','site_name']
    show_facets = admin.ShowFacets.ALWAYS
    search_fields = ['title']
    # Methods
    def get_ordering(self, request):
        return ['-end_date']
    

# ===== ===== ===== ===== ===== ===== ===== ===== 
# Clicks
# ===== ===== ===== ===== ===== ===== ===== ===== 
@admin.register(Clicks)
class ClicksAdmin(ModelAdmin):
    list_display=('type','article','site','date')
    list_filter=['type']
    show_facets = admin.ShowFacets.ALWAYS
    search_fields = ['type__value']
    # Methods
    def get_ordering(self, request):
        return ['-date']

# ===== ===== ===== ===== ===== ===== ===== ===== 
# Analytics
# ===== ===== ===== ===== ===== ===== ===== =====
@admin.register(Analytics)
class AnalyticsAdmin(ModelAdmin):
    list_display=('month','type','object_id','site','clicks','is_baseline')
    list_filter=['type','month','is_baseline']
    show_facets = admin.ShowFacets.ALWAYS
    search_fields = ['object_id']
    # Methods
    def get_ordering(self, request):
        return ['-month', '-clicks']


@admin.register(FrontPageNotice)
class FrontPageNoticeAdmin(ModelAdmin):
    list_display = ("is_active", "updated")
    fields = ("message", "is_active")

    def has_add_permission(self, request):
        return not FrontPageNotice.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


# ===== ===== ===== ===== ===== ===== ===== =====
# Contact messages (sent from the About page)
# ===== ===== ===== ===== ===== ===== ===== =====
@admin.register(ContactMessage)
class ContactMessageAdmin(ModelAdmin):
    list_display = ("name", "reason", "email", "created", "handled", "email_sent")
    list_filter = ["reason", "handled", "email_sent"]
    list_editable = ["handled"]
    search_fields = ["name", "email", "message"]
    show_facets = admin.ShowFacets.ALWAYS
    readonly_fields = ("name", "email", "reason", "message", "created", "email_sent")
    fields = ("name", "email", "reason", "created", "message", "email_sent", "handled")

    # Messages only arrive through the public form.
    def has_add_permission(self, request):
        return False


# ===== ===== ===== ===== ===== ===== ===== =====
# Bluesky scheduled posts (posted by the post_bluesky command)
# ===== ===== ===== ===== ===== ===== ===== =====
@admin.register(ScheduledPost)
class ScheduledPostAdmin(ModelAdmin):
    list_display = ("name", "active", "post_time", "days_display", "last_posted")
    list_editable = ("active",)
    list_filter = ["active"]
    search_fields = ["name", "text"]
    fieldsets = (
        (None, {"fields": ("name", "text", "active")}),
        ("Schedule", {
            "fields": ("post_time", ScheduledPost.WEEKDAYS),
            "description": "Posts go out once on each ticked day, on the first post_bluesky run at or after the post time "
                           "(local site time), ahead of any waiting article.",
        }),
    )

    @admin.display(description="Days")
    def days_display(self, obj):
        days = [obj._meta.get_field(day).verbose_name for day in ScheduledPost.WEEKDAYS if getattr(obj, day)]
        return "Every day" if len(days) == 7 else ", ".join(days) or "None"

    @admin.display(description="Last posted")
    def last_posted(self, obj):
        run = obj.runs.filter(posted_at__isnull=False).order_by("-posted_at").first()
        return run.posted_at if run else "Never"


@admin.register(ScheduledPostRun)
class ScheduledPostRunAdmin(ModelAdmin):
    list_display = ("scheduled_post", "date", "posted_at", "error")
    list_filter = ["scheduled_post"]
    fields = ("scheduled_post", "date", "text", "posted_at", "uri", "error", "bluesky_rkey")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    # Deleting a posted occurrence would allow it to post again the same day.
    def has_delete_permission(self, request, obj=None):
        return obj is None or obj.posted_at is None


@admin.register(BlueskySession)
class BlueskySessionAdmin(ModelAdmin):
    list_display = ("identifier", "did", "access_expires", "updated")
    fields = ("identifier", "did", "access_expires", "updated")
    readonly_fields = fields

    # Delete the session to force the next run to sign in with the app password.
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
