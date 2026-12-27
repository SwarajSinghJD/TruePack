from rest_framework import serializers

from discovery.public import ProviderFilters
from discovery.serializers import ProviderSerializer

from .models import PromotionPlacement


class OfferQuery(ProviderFilters):
    surface = serializers.ChoiceField(choices=PromotionPlacement.Surface.choices)
    profile = serializers.IntegerField(min_value=1, max_value=2**63 - 1, required=False)


class SponsoredOffer(serializers.Serializer):
    provider = ProviderSerializer()
    disclosure = serializers.CharField()
    token = serializers.CharField()


class EngagementInput(serializers.Serializer):
    token = serializers.CharField(max_length=512)
    action = serializers.ChoiceField(choices=["impression", "click"])


class ObservationInput(serializers.Serializer):
    kind = serializers.ChoiceField(choices=["search", "profile_impression", "profile_view", "compare"])
    source = serializers.ChoiceField(choices=["directory", "adoption"], required=False)
    category = serializers.SlugField(max_length=100, required=False)
    breed = serializers.SlugField(max_length=100, required=False)
    city = serializers.SlugField(max_length=100, required=False)
    locality = serializers.SlugField(max_length=100, required=False)
    providers = serializers.ListField(
        child=serializers.IntegerField(min_value=1, max_value=2**63 - 1), max_length=12, required=False,
    )

    def validate(self, values):
        kind = values["kind"]
        providers = values.get("providers", [])
        if kind == "search":
            if "source" not in values or providers:
                raise serializers.ValidationError("Provide a search source and catalog filters.")
        else:
            limits = {"profile_view": (1, 1), "compare": (2, 4), "profile_impression": (1, 12)}
            minimum, maximum = limits[kind]
            if not minimum <= len(providers) <= maximum or len(set(providers)) != len(providers):
                raise serializers.ValidationError("Provide the required number of distinct profiles.")
        return values


class WeeklyReviews(serializers.Serializer):
    week = serializers.DateField()
    published_reviews = serializers.IntegerField()


class CampaignMetrics(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    status = serializers.CharField()
    availability = serializers.CharField()
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField()
    placements = serializers.ListField(child=serializers.CharField())
    impression_allocation = serializers.IntegerField()
    impressions = serializers.IntegerField()
    clicks = serializers.IntegerField()
    ctr = serializers.FloatField(allow_null=True)
    attributed_inquiries = serializers.IntegerField()


class PlanDetails(serializers.Serializer):
    code = serializers.SlugField()
    name = serializers.CharField()
    monthly_price_paise = serializers.IntegerField()
    additional_listings = serializers.IntegerField()
    promotion_credits = serializers.IntegerField()
    enhanced_profile = serializers.BooleanField()
    inquiry_tools = serializers.BooleanField()
    advanced_analytics = serializers.BooleanField()
    welfare_only = serializers.BooleanField()


class ProviderMetrics(serializers.Serializer):
    provider_name = serializers.CharField()
    profile_impressions = serializers.IntegerField()
    profile_views = serializers.IntegerField()
    saved_profiles = serializers.IntegerField()
    inquiries = serializers.IntegerField()
    response_rate = serializers.FloatField(allow_null=True)
    average_rating = serializers.FloatField(allow_null=True)
    published_reviews = serializers.IntegerField()
    review_trend = WeeklyReviews(many=True)
    sponsored_impressions = serializers.IntegerField()
    sponsored_clicks = serializers.IntegerField()
    campaign_ctr = serializers.FloatField(allow_null=True)
    attributed_inquiries = serializers.IntegerField()
    campaigns = CampaignMetrics(many=True)
    plan = PlanDetails()
