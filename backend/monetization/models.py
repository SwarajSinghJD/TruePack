from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from discovery.models import ProviderProfile


WELFARE_CATEGORIES = ("shelters", "adoption-centres", "welfare")


class PromotionCampaign(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ACTIVE = "active", "Active"
        PAUSED = "paused", "Paused"
        CLOSED = "closed", "Closed"

    provider = models.ForeignKey("discovery.ProviderProfile", on_delete=models.CASCADE)
    name = models.CharField(max_length=120)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    impression_allocation = models.PositiveIntegerField(help_text="Simulation credits. One counted impression uses one credit.")
    impressions_used = models.PositiveIntegerField(default=0, editable=False)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(ends_at__gt=F("starts_at")), name="promotion_positive_window"),
            models.CheckConstraint(
                condition=Q(impression_allocation__gt=0, impressions_used__lte=F("impression_allocation")),
                name="promotion_allocation_limit",
            ),
            models.CheckConstraint(condition=Q(status__in=["draft", "active", "paused", "closed"]),
                                   name="promotion_valid_status"),
        ]
        indexes = [models.Index(fields=["status", "starts_at", "ends_at"], name="promotion_campaign_window")]

    def __str__(self):
        return self.name

    def availability(self, *, visible, has_placement, now):
        if self.status != self.Status.ACTIVE:
            return self.get_status_display()
        if self.starts_at > now:
            return "Scheduled"
        if self.ends_at <= now:
            return "Ended"
        if not visible:
            return "Provider profile unavailable"
        if not has_placement:
            return "No enabled placements"
        if self.impressions_used >= self.impression_allocation:
            return "Allocation used"
        return "Available"


class PromotionPlacement(models.Model):
    class Surface(models.TextChoices):
        HOME = "home", "Homepage"
        SEARCH = "search", "Provider search"
        CATEGORY = "category", "Provider category"
        LOCALITY = "locality", "Locality results"
        PROFILE = "profile", "Other provider profiles"

    campaign = models.ForeignKey(PromotionCampaign, on_delete=models.CASCADE, related_name="placements")
    surface = models.CharField(max_length=12, choices=Surface.choices)
    enabled = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["campaign", "surface"], name="promotion_unique_surface"),
            models.CheckConstraint(condition=Q(surface__in=["home", "search", "category", "locality", "profile"]),
                                   name="promotion_valid_surface"),
        ]
        indexes = [models.Index(fields=["surface", "enabled"], name="promotion_enabled_surface")]

    def __str__(self):
        return f"{self.campaign} ({self.get_surface_display()})"


class PromotionImpression(models.Model):
    placement = models.ForeignKey(PromotionPlacement, on_delete=models.CASCADE)
    campaign = models.ForeignKey(PromotionCampaign, on_delete=models.CASCADE, related_name="impressions")
    offer_id = models.UUIDField(unique=True, editable=False)
    actor = models.CharField(max_length=64, null=True, editable=False)
    browser = models.CharField(max_length=64, null=True, editable=False)
    account_actor = models.BooleanField(default=False)
    day = models.DateField()
    occurred_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["placement", "actor", "day"], name="promotion_actor_daily_impression"),
            models.UniqueConstraint(fields=["placement", "browser", "day"], name="promotion_browser_daily_impression"),
        ]


class PromotionClick(models.Model):
    impression = models.OneToOneField(PromotionImpression, on_delete=models.CASCADE, related_name="click")
    occurred_at = models.DateTimeField(default=timezone.now, db_index=True)
    actor = models.CharField(max_length=64, null=True, editable=False)
    browser = models.CharField(max_length=64, null=True, editable=False)
    account_actor = models.BooleanField(default=False)

    class Meta:
        indexes = [
            models.Index(fields=["actor", "-occurred_at"], name="promotion_click_actor_time"),
            models.Index(fields=["browser", "-occurred_at"], name="promotion_click_browser_time"),
        ]


class AttributedInquiry(models.Model):
    inquiry = models.OneToOneField("discovery.Inquiry", on_delete=models.CASCADE, related_name="attribution")
    click = models.OneToOneField(PromotionClick, on_delete=models.CASCADE, related_name="attribution")
    occurred_at = models.DateTimeField(default=timezone.now)


class SubscriptionPlan(models.Model):
    code = models.SlugField(max_length=40, unique=True)
    name = models.CharField(max_length=100)
    monthly_price_paise = models.PositiveIntegerField(default=0, help_text="Illustrative INR price for a future plan.")
    additional_listings = models.PositiveIntegerField(default=0)
    promotion_credits = models.PositiveIntegerField(default=0)
    enhanced_profile = models.BooleanField(default=False)
    inquiry_tools = models.BooleanField(default=False)
    advanced_analytics = models.BooleanField(default=False)
    welfare_only = models.BooleanField(default=False)

    def __str__(self):
        return self.name


class ProviderSubscription(models.Model):
    organization = models.OneToOneField("discovery.Organization", on_delete=models.CASCADE, related_name="subscription")
    plan = models.ForeignKey(SubscriptionPlan, on_delete=models.PROTECT)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField(null=True, blank=True)
    enabled = models.BooleanField(default=True)
    welfare_eligibility_confirmed = models.BooleanField(
        default=False, help_text="Confirm eligibility after staff review before assigning a welfare plan.",
    )

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(ends_at__isnull=True) | Q(ends_at__gt=F("starts_at")),
                                   name="subscription_positive_window"),
        ]

    def clean(self):
        if self.plan_id and self.plan.welfare_only and self.organization_id:
            eligible = ProviderProfile.objects.filter(
                organization_id=self.organization_id, category__slug__in=WELFARE_CATEGORIES,
            ).exists()
            if not (self.welfare_eligibility_confirmed and eligible):
                raise ValidationError("A welfare plan requires an eligible category and staff-confirmed eligibility.")


class AnalyticsEvent(models.Model):
    class Kind(models.TextChoices):
        SEARCH = "search", "Search performed"
        BREED = "breed", "Breed searched"
        CATEGORY = "category", "Category selected"
        LOCATION = "location", "Location selected"
        PROFILE_IMPRESSION = "profile_impression", "Organic profile impression"
        PROFILE_VIEW = "profile_view", "Provider viewed"
        SAVE = "save", "Provider saved"
        COMPARE = "compare", "Providers compared"
        INQUIRY = "inquiry", "Inquiry submitted"
        ANSWER = "answer", "Inquiry answered"
        REVIEW = "review", "Review submitted"
        REGISTER = "register", "Provider registered"
        LISTING_APPROVED = "listing_approved", "Listing approved"
        SPONSORED_IMPRESSION = "sponsored_impression", "Sponsored impression"
        SPONSORED_CLICK = "sponsored_click", "Sponsored click"
        ATTRIBUTED_INQUIRY = "attributed_inquiry", "Attributed inquiry"

    kind = models.CharField(max_length=24, choices=Kind.choices)
    actor = models.CharField(max_length=64, null=True, editable=False)
    account_actor = models.BooleanField(default=False)
    occurred_at = models.DateTimeField(default=timezone.now, db_index=True)
    provider = models.ForeignKey("discovery.ProviderProfile", null=True, on_delete=models.CASCADE)
    category = models.ForeignKey("discovery.ProviderCategory", null=True, on_delete=models.SET_NULL)
    breed = models.ForeignKey("discovery.Breed", null=True, on_delete=models.SET_NULL)
    city = models.ForeignKey("discovery.City", null=True, on_delete=models.SET_NULL)
    locality = models.ForeignKey("discovery.Locality", null=True, on_delete=models.SET_NULL)
    source = models.CharField(max_length=12, blank=True)
    dedupe_key = models.CharField(max_length=64, unique=True, editable=False)

    class Meta:
        indexes = [
            models.Index(fields=["kind", "occurred_at"], name="analytics_kind_time"),
            models.Index(fields=["provider", "kind", "occurred_at"], name="analytics_provider_kind_time"),
            models.Index(fields=["actor", "kind", "occurred_at"], name="analytics_actor_kind_time"),
        ]
        verbose_name_plural = "Platform analytics"
        permissions = [("view_platform_analytics", "Can view and export platform analytics")]
