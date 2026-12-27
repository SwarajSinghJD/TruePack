from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from django.contrib.auth.models import Permission
from django.core.exceptions import ValidationError
from django.core.management import CommandError, call_command
from django.db import close_old_connections
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from monetization.events import record_event
from monetization.models import (
    AnalyticsEvent, AttributedInquiry, PromotionCampaign, PromotionClick, PromotionImpression,
    PromotionPlacement, ProviderSubscription, SubscriptionPlan,
)
from monetization.reports import platform_report
from reputation.models import Review

from .helpers import SAMPLE_PASSWORD, csrf_token
from .test_discovery import ROOT, STATUS, provider, session, user


pytestmark = pytest.mark.django_db
Kind = AnalyticsEvent.Kind


def campaign_for(profile, *, allocation=10, surfaces=("home",), **overrides):
    now = timezone.now()
    campaign = PromotionCampaign.objects.create(**{
        "provider": profile, "name": "Simulated launch", "impression_allocation": allocation,
        "status": "active", "starts_at": now - timedelta(hours=1), "ends_at": now + timedelta(days=1),
        **overrides,
    })
    for surface in surfaces:
        PromotionPlacement.objects.create(campaign=campaign, surface=surface)
    return campaign


def offers(client, surface="home", **filters):
    response = client.get(reverse("promotion-offers"), {"surface": surface, **filters})
    assert response.status_code == 200, response.data
    return response.json()


def engage(browser, token, action="impression", **headers):
    return browser.post(
        reverse("promotion-engagement"), {"token": token, "action": action}, format="json",
        HTTP_X_CSRFTOKEN=csrf_token(browser), **headers,
    )


def test_placements_follow_filters_publication_and_schedule_without_altering_organic_order():
    viewer = APIClient()
    target = provider("Zoo Clinic")
    anchor = provider("Alpine Clinic")
    hidden = provider("Hidden Clinic", state=STATUS.SUSPENDED)
    breeder = provider("Inactive breeder", category="breeders")
    today = timezone.now()
    for profile, score in [(target, 2), (anchor, 5)]:
        Review.objects.create(
            author=user(f"reviewer-{score}"), provider=profile, category=profile.category, rating=score,
            body="A genuine review for a fictional provider.", experienced_on=today.date(),
            status="published", published_at=today,
        )
    before = viewer.get(f"{ROOT}/providers/", {"sort": "top_rated"}).json()
    assert [row["id"] for row in before["results"]] == [anchor.pk, target.pk]
    campaign_for(target, surfaces=PromotionPlacement.Surface.values)
    campaign_for(hidden)
    campaign_for(breeder)
    campaign_for(anchor, starts_at=timezone.now() + timedelta(hours=3))
    campaign_for(anchor, starts_at=timezone.now() - timedelta(days=2), ends_at=timezone.now() - timedelta(days=1))
    campaign_for(anchor, status="paused")
    expected = [target.pk]
    for surface, filters in [
        ("home", {}), ("search", {"q": "golden retriever"}),
        ("category", {"category": "veterinary"}),
        ("locality", {"city": "pune", "locality": "baner"}),
        ("profile", {"profile": anchor.pk}),
    ]:
        cards = offers(viewer, surface, **filters)
        assert [card["provider"]["id"] for card in cards] == expected
        assert cards[0]["disclosure"] == "Sponsored · Simulation"
        assert cards[0]["provider"]["average_rating"] == 2
    assert offers(viewer, "search", q="unrelatedword") == []
    assert offers(viewer, "category", category="grooming") == []
    assert offers(viewer, "locality", city="pune", locality="aundh") == []
    assert offers(viewer, "profile", profile=target.pk) == []
    assert viewer.get(f"{ROOT}/providers/", {"sort": "top_rated"}).json() == before
    assert PromotionImpression.objects.count() == 0
    assert "sessionid" not in viewer.cookies


def test_engagement_requires_csrf_signed_offer_impression_and_remaining_allocation(browser):
    owner = user("campaign-owner")
    target = provider("Campaign provider", owner=owner)
    campaign = campaign_for(target, allocation=1)
    token = offers(browser)[0]["token"]
    url = reverse("promotion-engagement")
    assert browser.post(url, {"token": token, "action": "impression"}, format="json").status_code == 403
    assert engage(browser, token + "broken").status_code == 204
    assert engage(browser, token, "click").status_code == 204
    assert engage(browser, token, HTTP_SEC_GPC="1").status_code == 204
    assert PromotionImpression.objects.count() == PromotionClick.objects.count() == 0
    assert offers(session(owner)) == []
    assert engage(session(owner), token).status_code == 204
    assert PromotionImpression.objects.count() == 0

    for _ in range(2):
        assert engage(browser, token).status_code == 204
        assert engage(browser, token, "click").status_code == 204
    assert engage(APIClient(), token).status_code == 204
    assert engage(APIClient(), token, "click").status_code == 204
    campaign.refresh_from_db()
    assert campaign.impressions_used == PromotionImpression.objects.count() == PromotionClick.objects.count() == 1
    assert not offers(browser)
    assert set(AnalyticsEvent.objects.values_list("kind", flat=True)) == {"sponsored_impression", "sponsored_click"}


def test_anonymous_click_attribution_survives_same_browser_login_and_scope_checks(browser, account):
    owner = user("provider-owner")
    target = provider("Sponsored Vet", owner=owner)
    other = provider("Separate Vet", owner=user("other-owner"))
    campaign_for(target)
    token = offers(browser)[0]["token"]
    assert engage(browser, token).status_code == 204
    assert engage(browser, token, "click").status_code == 204
    assert browser.post(
        reverse("login"), {"username": account.username, "password": SAMPLE_PASSWORD},
        format="json", HTTP_X_CSRFTOKEN=csrf_token(browser),
    ).status_code == 200
    payload = {"subject": "Request", "message": "I would like to ask about a routine appointment."}
    for profile in [other, target]:
        response = browser.post(
            f"{ROOT}/inquiries/", {"provider_id": profile.pk, **payload},
            format="json", HTTP_X_CSRFTOKEN=csrf_token(browser),
        )
        assert response.status_code == 201, response.data
    inquiry_id = response.json()["id"]
    assert AttributedInquiry.objects.get().inquiry_id == inquiry_id
    assert AnalyticsEvent.objects.filter(kind=Kind.ATTRIBUTED_INQUIRY, provider=target).count() == 1
    owner_browser = session(owner)
    for _ in range(2):
        assert owner_browser.post(
            f"{ROOT}/business/inquiries/{inquiry_id}/events/", {"message": "We have an appointment next week."},
            format="json",
        ).status_code == 201
    assert AnalyticsEvent.objects.filter(kind=Kind.ANSWER, provider=target).count() == 1
    metrics_url = reverse("provider-metrics", args=[target.pk])
    assert browser.get(metrics_url).status_code == 404
    assert owner_browser.get(reverse("provider-metrics", args=[other.pk])).status_code == 404
    metrics = owner_browser.get(metrics_url).json()
    assert metrics["inquiries"] == metrics["sponsored_impressions"] == metrics["sponsored_clicks"] == 1
    assert metrics["response_rate"] == metrics["campaign_ctr"] == 1
    assert metrics["attributed_inquiries"] == 1
    columns, rows = platform_report("campaigns")
    summary = dict(zip(columns, rows[0]))
    assert summary["provider_id"] == target.pk and summary["ctr"] == summary["attributed_inquiries"] == 1


def test_anonymous_click_attribution_expires_and_stays_in_its_browser():
    target = provider("Sponsored Vet")
    campaign_for(target)
    expired = session(user("old-click"))
    stale_token = offers(expired)[0]["token"]
    engage(expired, stale_token)
    engage(expired, stale_token, "click")
    PromotionClick.objects.update(occurred_at=timezone.now() - timedelta(days=8))
    anonymous = APIClient()
    token = offers(anonymous)[0]["token"]
    engage(anonymous, token)
    engage(anonymous, token, "click")
    engage(APIClient(), token)
    assert PromotionImpression.objects.count() == 2
    payload = {
        "provider_id": target.pk, "subject": "Request", "message": "Can I make a routine appointment next week?",
    }
    for browser in [expired, session(user("different-browser"))]:
        assert browser.post(f"{ROOT}/inquiries/", payload, format="json").status_code == 201
    assert not AttributedInquiry.objects.exists()


def test_observations_dedupe_scope_catalog_dimensions_and_preserve_privacy(browser, account):
    target = provider("Approved")
    hidden = provider("Pending", state=STATUS.PENDING)
    browser.force_login(account)
    url = reverse("analytics-observe")
    values = {
        "kind": "search", "source": "directory", "category": "veterinary", "breed": "golden-retriever",
        "city": "pune", "locality": "baner", "q": "personal information",
    }
    assert browser.post(url, values, format="json").status_code == 403
    headers = {"HTTP_X_CSRFTOKEN": csrf_token(browser)}
    for _ in range(2):
        assert browser.post(url, values, format="json", **headers).status_code == 204
    response = browser.post(
        url, {"kind": "profile_impression", "providers": [target.pk, hidden.pk]}, format="json", **headers,
    )
    assert response.status_code == 204
    assert not AnalyticsEvent.objects.filter(provider=hidden).exists()
    assert AnalyticsEvent.objects.filter(kind=Kind.PROFILE_IMPRESSION, provider=target).count() == 1
    assert AnalyticsEvent.objects.filter(kind__in=[Kind.SEARCH, Kind.BREED, Kind.CATEGORY, Kind.LOCATION]).count() == 4
    event = AnalyticsEvent.objects.get(kind=Kind.SEARCH)
    assert event.actor != str(account.pk)
    assert str(account.email) not in str(event.__dict__) and values["q"] not in str(event.__dict__)
    expected = {"breeds": "Golden Retriever", "categories": "Veterinary care", "geography": "Pune"}
    for report, label in expected.items():
        assert any(label in row for row in platform_report(report)[1])


def test_staff_report_access_conversions_retention_and_aggregate_csv(admin_client):
    target = provider("Report provider")
    consumer = user("consumer-report")
    now = timezone.now()
    for kind, days in [(Kind.SEARCH, 11), (Kind.PROFILE_VIEW, 10), (Kind.INQUIRY, 9), (Kind.SEARCH, 3)]:
        record_event(kind, identity=days, user=consumer, at=now - timedelta(days=days), provider_id=target.pk)
    funnels = {row[0]: row[1:] for row in platform_report("funnels")[1]}
    assert funnels["Profile to inquiry"][:2] == (1, 1)
    assert funnels["Search to profile"][:2] == (1, 1)
    assert platform_report("retention")[1][0][2:4] == (1, 1)
    dashboard_url = reverse("admin:monetization_analyticsevent_changelist")
    export_url = reverse("admin:monetization_analytics_export", args=["overview"])
    assert admin_client.get(dashboard_url).status_code == 200
    staff = user("staff-report")
    staff.is_staff = True
    staff.save(update_fields=["is_staff"])
    assert session(staff).get(export_url).status_code == 403
    staff.user_permissions.add(Permission.objects.get(codename="view_platform_analytics"))
    export = session(staff).get(export_url)
    assert export.status_code == 200
    assert "total_users,active_accounts_30d" in export.content.decode()
    assert consumer.username not in export.content.decode()


def test_welfare_plan_and_review_metrics_and_retention_job():
    owner = user("owner-welfare")
    shelter = provider("Community shelter", category="shelters", owner=owner)
    now = timezone.now()
    welfare = SubscriptionPlan.objects.get(code="community")
    subscription = ProviderSubscription(organization=shelter.organization, plan=welfare, starts_at=now)
    with pytest.raises(ValidationError, match="staff-confirmed"):
        subscription.full_clean()
    subscription.welfare_eligibility_confirmed = True
    subscription.full_clean()
    subscription.save()
    author = user("reviewer")
    Review.objects.create(
        author=author, provider=shelter, category=shelter.category, rating=4,
        body="Reliable shelter follow-up.", experienced_on=now.date(), status="published", published_at=now,
    )
    recorded = Kind.PROFILE_VIEW
    record_event(recorded, identity=1, user=author, provider_id=shelter.pk, at=now - timedelta(days=91))
    record_event(recorded, identity=2, user=author, provider_id=shelter.pk, at=now)
    browse = APIClient()
    campaign_for(shelter)
    token = offers(browse)[0]["token"]
    engage(browse, token)
    engage(browse, token, "click")
    for model in (PromotionImpression, PromotionClick):
        model.objects.update(occurred_at=now - timedelta(days=91))

    metrics_url = reverse("provider-metrics", args=[shelter.pk])
    metrics = session(owner).get(metrics_url).json()
    assert metrics["plan"]["code"] == "community"
    assert metrics["plan"]["monthly_price_paise"] == 0
    assert metrics["average_rating"] == 4 and metrics["review_trend"][0]["published_reviews"] == 1
    call_command("prune_analytics")
    assert AnalyticsEvent.objects.filter(kind=recorded).count() == 1
    assert PromotionImpression.objects.get().actor is None and PromotionClick.objects.get().browser is None
    subscription.enabled = False
    subscription.save(update_fields=["enabled"])
    metrics = session(owner).get(metrics_url).json()
    assert metrics["plan"]["code"] == "basic"
    assert metrics["sponsored_impressions"] == metrics["sponsored_clicks"] == 1


def test_demo_seed_is_local_idempotent_and_assigns_simulated_plans(settings):
    owner = user("demo-owner")
    with pytest.raises(CommandError, match="local development"):
        call_command("seed_monetization", account=owner.username)
    settings.DEBUG = True
    settings.SETTINGS_MODULE = "config.settings.development"
    for _ in range(2):
        call_command("seed_monetization", account=owner.username)
    owned = owner.organization_memberships.values_list("organization_id", flat=True)
    subscriptions = ProviderSubscription.objects.filter(organization_id__in=owned)
    assert set(subscriptions.values_list("plan__code", flat=True)) == {"growth", "community"}
    assert PromotionCampaign.objects.count() == 2
    assert PromotionPlacement.objects.count() == 7
    assert not PromotionCampaign.objects.filter(provider__is_demo=False).exists()


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_concurrent_redemptions_cannot_overrun_campaign_allocation():
    target = provider("Concurrency test provider")
    campaign = campaign_for(target, allocation=1)
    tokens = [offers(APIClient())[0]["token"] for _ in range(4)]

    def claim(token):
        try:
            return engage(APIClient(), token).status_code
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(claim, tokens))

    assert results == [204] * 4
    campaign.refresh_from_db()
    assert campaign.impressions_used == PromotionImpression.objects.filter(campaign=campaign).count() == 1
