import json
import logging
import os
import subprocess
import sys
from datetime import timedelta
from io import BytesIO
from pathlib import Path

import pytest
from django.contrib.admin.models import LogEntry
from django.urls import reverse
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient

from core.models import RequestBudget
from core.operations import ProductionLogFormatter
from core.photos import normalize_photo
from discovery.models import Listing
from monetization.models import PromotionImpression
from reputation.models import Review

from .helpers import SAMPLE_PASSWORD, csrf_token
from .test_discovery import ROOT, STATUS, moderation, provider, session, user
from .test_monetization import campaign_for


pytestmark = pytest.mark.django_db


def test_login_budget_shared_across_browsers_without_trusting_forwarded_ip(settings, account):
    settings.TRUEPACK_ACCOUNT_BUDGETS = {**settings.TRUEPACK_ACCOUNT_BUDGETS, "login": (2, 300)}
    payload = {"username": account.username, "password": SAMPLE_PASSWORD}
    for ip in ["198.51.100.1", "198.51.100.2"]:
        browser = APIClient(enforce_csrf_checks=True)
        response = browser.post(
            reverse("login"), payload, format="json", HTTP_X_CSRFTOKEN=csrf_token(browser),
            REMOTE_ADDR="192.0.2.44", HTTP_X_FORWARDED_FOR=ip, HTTP_X_TRUEPACK_CLIENT_IP=ip,
        )
        assert response.status_code == 200
    browser = APIClient(enforce_csrf_checks=True)
    response = browser.post(
        reverse("login"), payload, format="json", HTTP_X_CSRFTOKEN=csrf_token(browser), REMOTE_ADDR="192.0.2.44",
    )
    assert response.status_code == 429 and int(response["Retry-After"]) > 0
    assert RequestBudget.objects.get().hits == 2
    assert "192.0.2.44" not in RequestBudget.objects.get().key


def test_same_origin_csrf_and_untrusted_network_origin(browser, account):
    headers = {"HTTP_X_CSRFTOKEN": csrf_token(browser)}
    payload = {"username": account.username, "password": SAMPLE_PASSWORD}
    response = browser.post(reverse("login"), payload, format="json", HTTP_ORIGIN="https://untrusted.example", **headers)
    assert response.status_code == 403
    assert "Access-Control-Allow-Origin" not in response
    response = browser.post(reverse("login"), payload, format="json", HTTP_ORIGIN="http://testserver", **headers)
    assert response.status_code == 200
    token = csrf_token(browser)
    assert browser.patch(reverse("profile"), {"first_name": "Changed"}, format="json",
                         HTTP_X_CSRFTOKEN=token, HTTP_ORIGIN="https://untrusted.example").status_code == 403


def test_public_html_and_sitemaps_follow_visibility_and_escape_markup(client, settings):
    settings.TRUEPACK_INDEX_PUBLIC = True
    settings.PUBLIC_ORIGIN = "https://truepack.example"
    visible = provider("Open Clinic")
    visible.description = 'Care for pets <script>sample</script> "Pune".'
    visible.save(update_fields=["description"])
    draft = provider("Private draft", state=STATUS.DRAFT)
    breeder = provider("Commercial Breeder", category="breeders")
    demo = provider("Fictional provider")
    demo.is_demo = True
    demo.save(update_fields=["is_demo"])
    response = client.get(reverse("public-provider", args=[visible.pk]))
    assert response.status_code == 200
    assert f'https://truepack.example/providers/{visible.pk}' in response.content.decode()
    assert "&lt;script&gt;sample&lt;/script&gt;" in response.content.decode()
    assert response["Cache-Control"] == "no-cache"

    for restricted in [draft, breeder, demo]:
        assert client.get(reverse("public-provider", args=[restricted.pk])).status_code == 404
    assert client.get(reverse("public-category", args=["breeders"])).status_code == 404
    assert client.get(reverse("public-category", args=["veterinary"])).status_code == 200
    empty = client.get(reverse("public-category", args=["boarding"]))
    assert empty["X-Robots-Tag"] == "noindex, follow"
    provider_map = client.get(reverse("public-sitemap-section", args=["providers"])).content.decode()
    assert f"<loc>https://testserver/providers/{visible.pk}</loc>" in provider_map
    assert provider_map.count("<loc>") == 1
    assert b"/sitemaps/providers.xml" in client.get(reverse("public-sitemap")).content
    assert client.get(reverse("public-robots")).content.count(b"https://truepack.example/sitemap.xml") == 1
    settings.TRUEPACK_INDEX_PUBLIC = False
    assert client.get(reverse("public-sitemap")).status_code == 404
    assert b"Disallow: /\n" in client.get(reverse("public-robots")).content
    assert client.get(reverse("public-provider", args=[visible.pk]))["X-Robots-Tag"] == "noindex, follow"


def test_simulation_gate_prevents_offers_redemption_and_payment_routes(settings, client):
    target = provider("Simulation guard")
    campaign_for(target)
    token = client.get(reverse("promotion-offers"), {"surface": "home"}).json()[0]["token"]
    settings.TRUEPACK_SIMULATED_PROMOTIONS = False
    assert client.get(reverse("promotion-offers"), {"surface": "home"}).json() == []
    response = client.post(reverse("promotion-engagement"), {"token": token, "action": "impression"}, content_type="application/json")
    assert response.status_code == 204
    assert not PromotionImpression.objects.exists()
    assert client.post("/api/v1/monetization/checkout/").status_code == 404


def test_privacy_of_review_author_inquiry_identity_and_publication_audit(admin_client, client):
    consumer = user("private-login-reviewed")
    owner = user("private-provider-login")
    target = provider("Audit Clinic", owner=owner)
    now = timezone.now()
    Review.objects.create(
        author=consumer, provider=target, category=target.category, rating=4, body="Tested a successful service.",
        experienced_on=now.date(), status="published", published_at=now,
    )
    reviews = client.get(reverse("reputation-public-reviews", args=[target.pk])).json()["results"]
    assert reviews[0]["author_name"] == "TruePack member"
    assert consumer.username not in json.dumps(reviews)
    opened = session(consumer).post(f"{ROOT}/inquiries/", {
        "provider_id": target.pk, "subject": "Appointments", "message": "Can I book an appointment next week?",
    }, format="json").json()
    data = session(owner).get(f"{ROOT}/business/inquiries/{opened['id']}/").json()
    assert data["events"][0]["actor"] == "Consumer" and data["consumer_name"] == "TruePack member"
    assert consumer.username not in json.dumps(data)
    listing = Listing.objects.create(
        provider=target, status=STATUS.PENDING, kind="service", title="Exam", description="Pet exam.",
    )
    moderation(admin_client, "listing", listing, "approve_pending")
    assert LogEntry.objects.get(object_id=str(listing.pk)).change_message == "Publication changed from pending to approved."


def test_upload_reencoding_removes_image_metadata():
    raw = BytesIO()
    photo = Image.new("RGB", (4, 9), "green")
    metadata = photo.getexif()
    metadata[0x010E] = "Sensitive internal text"
    metadata[0x0112] = 6
    photo.save(raw, format="JPEG", exif=metadata)
    from django.core.files.uploadedfile import SimpleUploadedFile

    clean = normalize_photo(SimpleUploadedFile("not-a-jpeg.txt", raw.getvalue()))
    assert b"Sensitive internal text" not in clean
    with Image.open(BytesIO(clean)) as image:
        assert image.size == (9, 4)
        assert not image.getexif()


def test_readiness_probes_check_schema_without_leaking_details(client):
    for name in ("livez", "readyz"):
        result = client.get(reverse(name))
        assert result.status_code == 200 and result.json() == {"status": "ok"}
        assert result["Cache-Control"] == "no-store"


def test_production_settings_are_fail_closed_and_pass_deploy_checks():
    env = {**os.environ,
           "DJANGO_SETTINGS_MODULE": "config.settings.production",
           "TRUEPACK_HOST": "truepack.example",
           "TRUEPACK_SMTP_HOST": "smtp.example", "TRUEPACK_SMTP_USER": "test",
           "TRUEPACK_SMTP_PASSWORD": "synthetic-test-only", "PETSTOP_DEFAULT_FROM_EMAIL": "test@truepack.example",
           "PETSTOP_DB_HOST": "postgres", "PETSTOP_DB_NAME": "truepack_check",
           "PETSTOP_DB_USER": "truepack_check", "PETSTOP_DB_PASSWORD": "synthetic-test-only",
           "TRUEPACK_DB_SSLMODE": "disable", "PETSTOP_ENABLE_COMMERCIAL_BREEDERS": "1",
           "TRUEPACK_SIMULATED_PROMOTIONS": "1",
           "PETSTOP_SECRET_KEY": "synthetic-only-long-secret-2468-test-five-nine-end-of-test"}
    manage = Path(__file__).resolve().parents[1] / "manage.py"
    check = subprocess.run([sys.executable, str(manage), "check", "--deploy", "--fail-level", "WARNING"],
                           env=env, capture_output=True, text=True, timeout=20)
    assert check.returncode == 0, check.stdout + check.stderr
    query = (
        "from django.conf import settings as s; "
        "assert not any((s.DEBUG, s.PETSTOP_ENABLE_COMMERCIAL_BREEDERS, s.TRUEPACK_SIMULATED_PROMOTIONS)); "
        "assert s.CSRF_COOKIE_SECURE and s.SESSION_COOKIE_SECURE"
    )
    result = subprocess.run([sys.executable, str(manage), "shell", "-c", query],
                            env=env, capture_output=True, text=True, timeout=20)
    assert result.returncode == 0, result.stdout + result.stderr
    env["PETSTOP_DB_USER"] = "petstop_test"
    unsafe = subprocess.run([sys.executable, str(manage), "check"],
                            env=env, capture_output=True, text=True, timeout=20)
    assert unsafe.returncode != 0 and "dedicated production database" in unsafe.stderr
    assert env["PETSTOP_DB_PASSWORD"] not in unsafe.stderr


def test_production_log_uses_only_allowlisted_fields():
    record = logging.LogRecord("django.request", logging.WARNING, "", 0, "/account-recovery/key-secret/?a=b", (), None)
    record.route = "account-recovery/<uidb64>/<token>/"
    record.status_code = 403
    entry = json.loads(ProductionLogFormatter().format(record))
    assert entry["status_code"] == 403
    assert "key-secret" not in json.dumps(entry)
