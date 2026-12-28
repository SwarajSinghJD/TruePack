from datetime import timedelta

from django.db import connection
from django.db.models import Avg, Case, Count, Exists, OuterRef, Q, Subquery, Value, When
from django.db.models.functions import TruncWeek
from django.utils import timezone

from discovery.models import Inquiry, InquiryEvent
from discovery.queries import visible_providers
from reputation.queries import published_reviews

from .models import AnalyticsEvent, ProviderSubscription, SubscriptionPlan, WELFARE_CATEGORIES


REPORTS = {
    "overview": ("Platform overview", "truepack_platform_overview", "total_users"),
    "campaigns": ("Simulated campaign performance", "truepack_campaign_performance", "starts_at DESC, campaign_id"),
    "breeds": ("Breed demand · 30 days", "truepack_breed_demand", "searches DESC, breed"),
    "categories": ("Category demand · 30 days", "truepack_category_demand", "selections DESC, category"),
    "geography": ("Location demand · 30 days", "truepack_geographic_demand", "selections DESC, city, locality"),
    "funnels": ("Discovery funnels · 7-day conversion", "truepack_funnels", "stage"),
    "retention": ("Weekly account retention", "truepack_weekly_retention", "cohort_week DESC, weeks_since_first"),
    "reviews": ("Published review growth", "truepack_review_growth", "week DESC"),
    "ratings": ("Published rating distribution", "truepack_rating_distribution", "rating"),
    "responses": ("Provider inquiry response rates", "truepack_provider_response_rates", "inquiries DESC, provider_id"),
    "patterns": ("Rating patterns for staff review", "truepack_rating_patterns", "day DESC, reviews DESC, provider_id"),
}


def platform_report(key, limit=None):
    _, view, order = REPORTS[key]
    sql = f"SELECT * FROM {view} ORDER BY {order}"
    with connection.cursor() as cursor:
        if limit is None:
            cursor.execute(sql)
        else:
            cursor.execute(f"{sql} LIMIT %s", [limit])
        return [col.name for col in cursor.description], cursor.fetchall()


def ratio(successes, total):
    return round(successes / total, 4) if total else None


def effective_plan(provider, now):
    subscription = ProviderSubscription.objects.filter(
        organization_id=provider.organization_id, enabled=True, starts_at__lte=now,
    ).filter(Q(ends_at__isnull=True) | Q(ends_at__gt=now))
    eligible = Q(plan__welfare_only=False)
    if provider.category.slug in WELFARE_CATEGORIES:
        eligible |= Q(welfare_eligibility_confirmed=True)
    assigned = subscription.filter(eligible).values("plan_id")
    return SubscriptionPlan.objects.filter(Q(code="basic") | Q(pk=Subquery(assigned))).order_by(
        Case(When(code="basic", then=Value(1)), default=Value(0)),
    ).first()


def provider_metrics(provider):
    now = timezone.now()
    events = dict(AnalyticsEvent.objects.filter(
        provider=provider, occurred_at__gte=now - timedelta(days=30),
        kind__in=[AnalyticsEvent.Kind.PROFILE_VIEW, AnalyticsEvent.Kind.PROFILE_IMPRESSION],
    ).values("kind").annotate(total=Count("pk")).values_list("kind", "total"))
    provider_replies = InquiryEvent.objects.filter(
        inquiry=OuterRef("pk"), kind=InquiryEvent.Kind.MESSAGE, actor__isnull=False,
    ).exclude(actor_id=OuterRef("consumer_id"))
    inquiries = Inquiry.objects.filter(provider=provider).annotate(has_response=Exists(provider_replies)).aggregate(
        total=Count("pk"), answered=Count("pk", filter=Q(has_response=True)),
    )
    reviews = published_reviews(provider)
    ratings = reviews.aggregate(average=Avg("rating"), total=Count("pk"))
    review_trend = [
        {"week": week.date(), "published_reviews": total}
        for week, total in reviews.filter(published_at__gte=now - timedelta(days=90)).annotate(
            week=TruncWeek("published_at"),
        ).values("week").annotate(total=Count("pk")).order_by("week").values_list("week", "total")
    ]
    visible = visible_providers().filter(pk=provider.pk).exists()
    campaigns = []
    for campaign in provider.promotioncampaign_set.prefetch_related("placements").annotate(
        clicks=Count("impressions__click"), attributed=Count("impressions__click__attribution"),
    ).order_by("-starts_at", "pk"):
        placements = [placement.get_surface_display() for placement in campaign.placements.all() if placement.enabled]
        campaigns.append({
            "id": campaign.pk, "name": campaign.name, "status": campaign.get_status_display(),
            "availability": campaign.availability(visible=visible, has_placement=bool(placements), now=now),
            "starts_at": campaign.starts_at, "ends_at": campaign.ends_at, "placements": placements,
            "impression_allocation": campaign.impression_allocation, "impressions": campaign.impressions_used,
            "clicks": campaign.clicks, "ctr": ratio(campaign.clicks, campaign.impressions_used),
            "attributed_inquiries": campaign.attributed,
        })
    sponsored_impressions = sum(campaign["impressions"] for campaign in campaigns)
    sponsored_clicks = sum(campaign["clicks"] for campaign in campaigns)
    return {
        "provider_name": provider.name,
        "profile_impressions": events.get(AnalyticsEvent.Kind.PROFILE_IMPRESSION, 0),
        "profile_views": events.get(AnalyticsEvent.Kind.PROFILE_VIEW, 0),
        "saved_profiles": provider.saves.count(),
        "inquiries": inquiries["total"],
        "response_rate": ratio(inquiries["answered"], inquiries["total"]),
        "average_rating": ratings["average"],
        "published_reviews": ratings["total"],
        "review_trend": review_trend,
        "sponsored_impressions": sponsored_impressions,
        "sponsored_clicks": sponsored_clicks,
        "campaign_ctr": ratio(sponsored_clicks, sponsored_impressions),
        "attributed_inquiries": sum(campaign["attributed_inquiries"] for campaign in campaigns),
        "campaigns": campaigns,
        "plan": effective_plan(provider, now),
    }
