from datetime import timedelta
from uuid import UUID, uuid4

from django.core import signing
from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone

from discovery.queries import member_organizations, published_providers, visible_providers

from .events import Visitor, account_key, browser_key, record_event, visitor_for
from .models import AnalyticsEvent, AttributedInquiry, PromotionCampaign, PromotionClick, PromotionImpression, PromotionPlacement


OFFER_SALT = "truepack.promotion.offer.v1"
OFFER_SECONDS = 7200
ATTRIBUTION_WINDOW = timedelta(days=7)
Kind = AnalyticsEvent.Kind
Surface = PromotionPlacement.Surface


def placements_for(profiles, surface, user):
    now = timezone.now()
    placements = PromotionPlacement.objects.filter(
        enabled=True, surface=surface, campaign__status=PromotionCampaign.Status.ACTIVE,
        campaign__starts_at__lte=now, campaign__ends_at__gt=now,
        campaign__impressions_used__lt=F("campaign__impression_allocation"),
        campaign__provider_id__in=profiles.order_by().values("pk"),
    )
    if user.is_authenticated:
        if user.is_staff:
            return []
        placements = placements.exclude(campaign__provider__organization_id__in=member_organizations(user))
    priority = ("campaign__impressions_used", "campaign__starts_at", "pk")
    selected = {}
    for provider_id, placement_id in placements.order_by(*priority).values_list(
        "campaign__provider_id", "pk",
    ).iterator(chunk_size=32):
        selected.setdefault(provider_id, placement_id)
        if len(selected) == 2:
            break
    if not selected:
        return []
    cards = {profile.pk: profile for profile in published_providers().filter(pk__in=selected)}
    return [{
        "provider": cards[provider_id],
        "disclosure": "Sponsored · Simulation",
        "token": signing.dumps([placement_id, cards[provider_id].updated_at.isoformat(), uuid4().hex], salt=OFFER_SALT),
    } for provider_id, placement_id in selected.items() if provider_id in cards]


def matches_visitor(visitor):
    same_actor = Q(actor=visitor.actor)
    if visitor.browser:
        return same_actor | Q(browser=visitor.browser, account_actor=False)
    return same_actor


@transaction.atomic
def register_engagement(request, token, *, click=False):
    try:
        placement_id, profile_version, offer = signing.loads(token, salt=OFFER_SALT, max_age=OFFER_SECONDS)
        offer_id = UUID(offer)
    except (signing.BadSignature, ValueError):
        return
    placement = PromotionPlacement.objects.filter(pk=placement_id).first()
    if placement is None:
        return
    campaign = PromotionCampaign.objects.select_for_update().filter(pk=placement.campaign_id).first()
    if campaign is None:
        return
    now = timezone.now()
    if campaign.status != PromotionCampaign.Status.ACTIVE or not campaign.starts_at <= now < campaign.ends_at:
        return
    if not PromotionPlacement.objects.filter(pk=placement_id, enabled=True).exists():
        return
    profile = visible_providers().filter(pk=campaign.provider_id).first()
    if not profile or profile.updated_at.isoformat() != profile_version:
        return
    if request.user.is_authenticated and (
        request.user.is_staff or member_organizations(request.user).filter(organization_id=profile.organization_id).exists()
    ):
        return

    visitor = visitor_for(request)
    day = now.date()
    impressions = PromotionImpression.objects.filter(placement=placement, day=day)
    if click:
        impression = impressions.filter(matches_visitor(visitor)).order_by("-occurred_at", "-pk").first()
        if impression:
            _create_click(impression, visitor, now)
        return
    if campaign.impressions_used >= campaign.impression_allocation:
        return
    if PromotionImpression.objects.filter(offer_id=offer_id).exists() or impressions.filter(
        Q(actor=visitor.actor) | Q(browser=visitor.browser),
    ).exists():
        return
    impression = impressions.create(
        placement=placement, campaign=campaign, offer_id=offer_id,
        actor=visitor.actor, browser=visitor.browser, account_actor=visitor.is_account,
        day=day, occurred_at=now,
    )
    campaign.impressions_used += 1
    campaign.save(update_fields=["impressions_used"])
    record_event(
        Kind.SPONSORED_IMPRESSION, identity=impression.pk, visitor=visitor, at=now, provider_id=profile.pk,
        source=placement.surface,
    )


def _create_click(impression, visitor, now):
    click, created = PromotionClick.objects.get_or_create(
        impression=impression,
        defaults={
            "actor": visitor.actor, "browser": visitor.browser, "account_actor": visitor.is_account, "occurred_at": now,
        },
    )
    if created:
        record_event(
            Kind.SPONSORED_CLICK, identity=click.pk, visitor=visitor, at=now,
            provider_id=impression.campaign.provider_id, source=impression.placement.surface,
        )


@transaction.atomic
def attribute_inquiry(request, inquiry):
    consumer = request.user
    if consumer.is_staff:
        return
    visitor = Visitor(account_key(consumer), browser_key(request), True)
    now = inquiry.created_at
    click = PromotionClick.objects.select_for_update(of=("self",)).filter(
        matches_visitor(visitor),
        impression__campaign__provider_id=inquiry.provider_id,
        occurred_at__gte=now - ATTRIBUTION_WINDOW,
        occurred_at__lte=now,
    ).order_by("-occurred_at", "-pk").first()
    if click and not AttributedInquiry.objects.filter(click=click).exists():
        AttributedInquiry.objects.create(inquiry=inquiry, click=click, occurred_at=now)
        record_event(
            Kind.ATTRIBUTED_INQUIRY, identity=inquiry.pk, user=consumer, at=now,
            provider_id=inquiry.provider_id, source=click.impression.placement.surface,
        )
