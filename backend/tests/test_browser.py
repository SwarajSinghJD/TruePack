import os
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import BytesIO
from urllib.parse import urlsplit

import pytest
from django.contrib.auth import get_user_model
from django.core import mail
from django.db import close_old_connections
from django.utils import timezone
from PIL import Image

from discovery.models import Inquiry, Locality, ProviderCategory, ProviderProfile
from monetization.models import AttributedInquiry
from reputation.models import Review, VerificationRequest

from .helpers import SAMPLE_PASSWORD
from .test_discovery import animal, provider
from .test_monetization import campaign_for


pytestmark = [
    pytest.mark.skipif(os.environ.get("TRUEPACK_BROWSER_TESTS") != "1", reason="Run the opt-in browser suite."),
    pytest.mark.django_db(transaction=True, serialized_rollback=True),
]


def sign_in(page, origin, username, *, admin=False):
    page.goto(origin + ("/admin/login/" if admin else "/login"))
    page.get_by_label("Username").fill(username)
    page.get_by_label("Password").fill(SAMPLE_PASSWORD)
    if admin:
        page.get_by_role("button", name="Log in").click()
        page.wait_for_url("**/admin/")
    else:
        page.get_by_role("button", name="Sign in").click()
        page.wait_for_url("**/profile")


def staff_action(page, origin, app, model, label, action):
    page.goto(f"{origin}/admin/{app}/{model}/")
    row = page.locator("#result_list tbody tr").filter(has_text=label)
    row.get_by_role("checkbox").check()
    page.locator("select[name=action]").select_option(action)
    page.get_by_role("button", name="Go").click()


def query_database(callback):
    def run():
        try:
            return callback()
        finally:
            close_old_connections()

    # Playwright runs an event loop on the browser-control thread.
    with ThreadPoolExecutor(max_workers=1) as worker:
        return worker.submit(run).result()


def test_consumer_provider_and_admin_journey(live_server, settings, tmp_path):
    from playwright.sync_api import expect, sync_playwright

    settings.ROOT_URLCONF = "tests.browser_urls"
    settings.CSRF_COOKIE_SECURE = False
    settings.SESSION_COOKIE_SECURE = False
    settings.PETSTOP_PRIVATE_MEDIA_ROOT = tmp_path / "private"
    assert settings.TRUEPACK_ASSET_MANIFEST.is_file(), "Run npm --prefix frontend run build first."
    users = get_user_model().objects
    owner = users.create_user(username="browser-business", password=SAMPLE_PASSWORD)
    users.create_superuser(username="browser-staff", email="staff@example.test", password=SAMPLE_PASSWORD)
    clinic = provider("Browser Care East")
    shelter = provider("Browser Shelter", category="shelters")
    adoption = animal(shelter, "Browser Pepper")
    category_id = ProviderCategory.objects.get(slug="veterinary").pk
    locality_id = Locality.objects.get(city__slug="pune", slug="baner").pk
    origin = live_server.url

    with sync_playwright() as playwright:
        channel = os.environ.get("TRUEPACK_BROWSER_CHANNEL")
        browser = playwright.chromium.launch(**({"channel": channel} if channel else {}))
        staff = browser.new_page()
        signer = browser.new_page()
        consumer = browser.new_page(viewport={"width": 1280, "height": 900})
        for page in (staff, signer, consumer):
            page.set_default_timeout(10_000)
        sign_in(staff, origin, "browser-staff", admin=True)
        sign_in(signer, origin, owner.username)

        signer.goto(origin + "/business/new")
        signer.get_by_label("Business name").fill("Browser Care West")
        signer.locator("select[name=category_id]").select_option(str(category_id))
        signer.locator("select[name=locality_id]").select_option(str(locality_id))
        signer.locator("textarea[name=description]").fill("Fictional care for the browser workflow.")
        signer.get_by_label("Public email").fill("clinic@example.test")
        signer.get_by_role("button", name="Create draft").click()
        signer.wait_for_url("**/business/*")
        signer.get_by_role("button", name="Submit for approval").click()
        expect(signer.get_by_text("Pending review", exact=True)).to_be_visible()
        business = query_database(lambda: ProviderProfile.objects.get(name="Browser Care West"))
        staff_action(staff, origin, "discovery", "providerprofile", business.name, "approve_pending")
        expect(staff.get_by_text("Moved 1 item(s) to approved.")).to_be_visible()
        query_database(lambda: campaign_for(business))

        consumer.bring_to_front()
        consumer.goto(origin + "/")
        expect(consumer).to_have_title("Find pet providers | TruePack")
        card = consumer.get_by_role("region", name="Sponsored providers")
        expect(card.get_by_text("Sponsored · Simulation")).to_be_visible()
        card.scroll_into_view_if_needed()
        with consumer.expect_response(lambda result: result.url.endswith("/sponsored/engagement/") and
                                      result.request.post_data_json["action"] == "click") as click:
            card.get_by_role("link", name=business.name).click()
        assert click.value.status == 204
        consumer.goto(origin + "/register")
        consumer.get_by_label("Username").fill("browser-consumer")
        consumer.get_by_label("Email address").fill("consumer@example.test")
        consumer.get_by_label("Password").fill(SAMPLE_PASSWORD)
        consumer.get_by_role("button", name="Create your account").click()
        consumer.wait_for_url("**/login")
        sign_in(consumer, origin, "browser-consumer")
        consumer.goto(origin + "/dashboard/trust")
        consumer.get_by_role("button", name="Send verification email").click()
        expect(consumer.get_by_text("Verification link sent.")).to_be_visible()
        challenge = mail.outbox[-1].body.strip().splitlines()[-1]
        assert urlsplit(challenge).netloc == urlsplit(origin).netloc
        consumer.goto(challenge)
        consumer.get_by_role("button", name="Confirm email verification").click()
        expect(consumer.get_by_text("Email verified.", exact=False)).to_be_visible()

        consumer.goto(origin + f"/providers/{business.pk}")
        consumer.get_by_role("button", name="Save provider", exact=True).click()
        consumer.get_by_label("Subject").fill("Browser clinic inquiry")
        consumer.get_by_label("Your message").fill("Could I arrange an appointment for veterinary care next week?")
        consumer.get_by_role("button", name="Send inquiry").click()
        expect(consumer.get_by_text("Inquiry sent.", exact=False)).to_be_visible()
        inquiry = query_database(lambda: Inquiry.objects.get(provider=business))
        assert query_database(lambda: AttributedInquiry.objects.filter(inquiry=inquiry).exists())

        signer.goto(origin + f"/business/inquiries/{inquiry.pk}")
        signer.get_by_label("Reply").fill("A provider reply confirms we have a weekday appointment.")
        signer.get_by_role("button", name="Send reply").click()
        expect(signer.get_by_text("Reply sent.")).to_be_visible()
        signer.goto(origin + f"/business/{business.pk}/analytics")
        expect(signer.get_by_role("heading", name="Business analytics")).to_be_visible()
        expect(signer.locator(".metric-grid dd").filter(has_text="100%").first).to_be_visible()

        consumer.goto(origin + "/search")
        consumer.get_by_role("button", name=f"Compare {business.name}", exact=True).click()
        consumer.get_by_role("button", name=f"Compare {clinic.name}", exact=True).click()
        consumer.get_by_role("link", name="Compare (2)", exact=True).click()
        expect(consumer.get_by_role("heading", name="Compare providers")).to_be_visible()
        expect(consumer.get_by_role("table")).to_contain_text(clinic.name)

        consumer.goto(origin + "/adoptions")
        consumer.get_by_role("link", name=adoption.title, exact=True).click()
        expect(consumer.get_by_role("heading", name=adoption.title)).to_be_visible()
        consumer.get_by_label("Subject").fill("Browser adoption inquiry")
        consumer.get_by_label("Your message").fill("I would like to discuss adopting this animal and can share my home setup.")
        consumer.get_by_role("button", name="Send inquiry").click()
        expect(consumer.get_by_text("Inquiry sent.", exact=False)).to_be_visible()

        consumer.goto(origin + f"/providers/{business.pk}")
        consumer.get_by_role("button", name="Write a review").click()
        consumer.get_by_label("Overall rating").select_option("4")
        consumer.get_by_label("Experience date").fill(timezone.localdate().isoformat())
        consumer.locator("textarea[name=body]").fill("The team was helpful and answered all of my questions about the visit.")
        consumer.locator("select[name=incentive]").select_option("no")
        consumer.get_by_role("button", name="Submit review").click()
        expect(consumer.get_by_text("Review submitted for moderation.", exact=False)).to_be_visible()
        review = query_database(lambda: Review.objects.get(provider=business, status="pending"))
        staff.goto(origin + f"/admin/reputation/review/{review.pk}/change/")
        staff.locator("select[name=decision]").select_option("published")
        staff.locator("textarea[name=decision_reason_input]").fill("Verified the fictional workflow for the isolated browser test.")
        staff.locator("input[name=_save]").click()
        staff.wait_for_url("**/admin/reputation/review/")
        assert query_database(lambda: Review.objects.filter(provider=business, status="published").exists())
        consumer.goto(origin + f"/providers/{business.pk}")
        expect(consumer.get_by_text("The team was helpful", exact=False)).to_be_visible()

        consumer.goto(origin + "/dashboard/trust")
        content = BytesIO()
        Image.new("RGB", (12, 12)).save(content, format="PNG")
        consumer.get_by_label("Supporting images").set_input_files(
            {"name": "synthetic.png", "mimeType": "image/png", "buffer": content.getvalue()},
        )
        consumer.get_by_role("button", name="Request verification").click()
        expect(consumer.get_by_text("Verification request submitted.", exact=False)).to_be_visible()
        document = query_database(lambda: VerificationRequest.objects.get().documents.get())
        outsider = signer.request.get(f"{origin}/api/v1/reputation/documents/{document.pk}/")
        assert outsider.status == 404
        staff.goto(origin + f"/admin/reputation/verificationrequest/{document.verification_id}/change/")
        staff.locator("select[name=decision]").select_option("approved")
        staff.locator("textarea[name=decision_reason_input]").fill("Confirmed the synthetic evidence in the isolated browser test.")
        staff.locator("input[name=expires_on_input]").fill((timezone.localdate() + timedelta(days=30)).isoformat())
        staff.locator("input[name=_save]").click()
        staff.wait_for_url("**/admin/reputation/verificationrequest/")
        assert query_database(lambda: VerificationRequest.objects.filter(status="approved").exists())
        staff.goto(origin + "/admin/monetization/analyticsevent/")
        expect(staff.get_by_role("heading", name="Platform analytics")).to_be_visible()
        browser.close()
