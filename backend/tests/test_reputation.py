from datetime import timedelta
from io import BytesIO
from urllib.parse import parse_qs, urlsplit

import pytest
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from discovery.models import Inquiry, InquiryEvent, Listing, PublicationStatus, ServiceOffering
from reputation.models import (
    ContentStatus, EmailVerification, ModerationAction, PrivateEvidenceAccess, RatingCriterion, Review, ReviewComponent, ReviewReport,
    ReviewResponse, VerificationKind, VerificationRequest, VerificationStatus,
)

from .helpers import csrf_token
from .test_discovery import ROOT as DISCOVERY, provider, session, user


pytestmark = pytest.mark.django_db
ROOT = "/api/v1/reputation"


def consumer(name):
    account = get_user_model().objects.create_user(username=name, email=f"{name}@example.test")
    EmailVerification.objects.create(user=account, email=account.email, verified_at=timezone.now())
    return account


def payload(**kwargs):
    return {
        "rating": 4, "body": "The team explained the schedule and answered our questions in detail.",
        "experienced_on": timezone.localdate().isoformat(), "incentive_disclosed": False, **kwargs,
    }


def image():
    buffer = BytesIO()
    Image.new("RGB", (60, 40), "white").save(buffer, format="PNG")
    return SimpleUploadedFile("redacted-evidence.png", buffer.getvalue(), content_type="image/png")


def decide(client, model, item, decision, reason="Staff reviewed this item.", **extras):
    route = reverse(f"admin:reputation_{model}_change", args=[item.pk])
    response = client.post(route, {"decision": decision, "decision_reason_input": reason, "_save": "Save", **extras})
    item.refresh_from_db()
    return response


def test_email_proof_is_session_bound_one_use_and_requires_csrf(browser):
    account = get_user_model().objects.create_user(username="pending-email", email="pending@example.test")
    browser.force_login(account)
    assert browser.get(f"{ROOT}/account/").json()["email_verified"] is False
    assert browser.post(f"{ROOT}/account/email/send/").status_code == 403
    token = csrf_token(browser)
    assert browser.post(f"{ROOT}/account/email/send/", HTTP_X_CSRFTOKEN=token).json()["sent"]
    assert len(mail.outbox) == 1
    link = next(line for line in mail.outbox[0].body.splitlines() if line.startswith("http"))
    proof = parse_qs(urlsplit(link).fragment)["token"][0]
    assert session(user("other-mail")).post(f"{ROOT}/account/email/confirm/", {"token": proof}).status_code == 400
    assert browser.post(f"{ROOT}/account/email/send/", HTTP_X_CSRFTOKEN=token).status_code == 429
    assert browser.post(f"{ROOT}/account/email/confirm/", {"token": proof}, HTTP_X_CSRFTOKEN=token).status_code == 204
    assert browser.get(f"{ROOT}/account/").json()["email_verified"] is True
    assert browser.post(f"{ROOT}/account/email/confirm/", {"token": proof}, HTTP_X_CSRFTOKEN=token).status_code == 400
    account.email = "changed@example.test"
    account.save(update_fields=["email"])
    assert browser.get(f"{ROOT}/account/").json()["email_verified"] is False


def test_review_eligibility_and_category_integrity(browser):
    author = consumer("eligible")
    owned = provider("Owned surgery", owner=author)
    another = provider("Another clinic")
    browser.force_login(author)
    token = csrf_token(browser)
    response = browser.post(f"{ROOT}/providers/{owned.pk}/submit/", payload(), format="json", HTTP_X_CSRFTOKEN=token)
    assert response.status_code == 403
    assert session(user("no-verification")).post(f"{ROOT}/providers/{another.pk}/submit/", payload(), format="json").status_code == 400
    path = f"{ROOT}/providers/{another.pk}/submit/"
    criterion = RatingCriterion.objects.filter(category=another.category).first()
    wrong = RatingCriterion.objects.exclude(category=another.category).first()
    assert browser.post(path, payload(), format="json").status_code == 403
    invalid = payload(components=[{"criterion_id": wrong.pk, "rating": 4}])
    assert browser.post(path, invalid, format="json", HTTP_X_CSRFTOKEN=token).status_code == 400
    valid = payload(components=[{"criterion_id": criterion.pk, "rating": 5}], status="published")
    response = browser.post(path, valid, format="json", HTTP_X_CSRFTOKEN=token)
    assert response.status_code == 201, response.data
    assert response.json()["status"] == "pending"
    assert browser.post(path, valid, format="json", HTTP_X_CSRFTOKEN=token).status_code == 400
    review = Review.objects.get(pk=response.json()["id"])
    assert review.components.get().rating == 5
    assert not browser.get(f"{ROOT}/providers/{another.pk}/reviews/").json()["results"]
    with pytest.raises(IntegrityError), transaction.atomic():
        ReviewComponent.objects.create(review=review, criterion=criterion, rating=6)


def test_platform_exchange_records_a_reply_not_inquiry_creation(client):
    author = consumer("platform-consumer")
    owner = user("platform-owner")
    profile = provider("Platform clinic", owner=owner)
    account = session(author)
    inquiry = Inquiry.objects.create(consumer=author, provider=profile, subject="Appointment")
    InquiryEvent.objects.create(inquiry=inquiry, actor=author, kind="message", message="When are you available?")
    path = f"{ROOT}/providers/{profile.pk}/submit/"
    assert account.post(path, payload(inquiry_id=inquiry.pk), format="json").status_code == 400
    InquiryEvent.objects.create(inquiry=inquiry, actor=owner, kind="message", message="Monday works.")
    response = account.post(path, payload(inquiry_id=inquiry.pk), format="json")
    assert response.status_code == 201
    assert response.json()["provenance"] == "platform_exchange"


def test_staff_moderation_responses_reports_and_incentives(admin_client, client):
    author = consumer("mod-author")
    owner = consumer("mod-business")
    profile = provider("Moderated clinic", owner=owner)
    reviewer = session(author)
    created = reviewer.post(f"{ROOT}/providers/{profile.pk}/submit/", payload(), format="json")
    review = Review.objects.get(pk=created.json()["id"])
    assert decide(admin_client, "review", review, ContentStatus.PUBLISHED).status_code == 302
    assert review.status == ContentStatus.PUBLISHED
    assert review.actions.get().previous_value == ContentStatus.PENDING

    outsider = session(consumer("mod-outsider"))
    response_path = f"{ROOT}/reviews/{review.pk}/response/"
    assert outsider.post(response_path, {"body": "Unauthorized business response."}).status_code == 404
    assert session(owner).delete(f"{ROOT}/providers/{profile.pk}/reviews/").status_code == 405
    assert session(owner).post(response_path, {"body": "Thank you for sharing your appointment experience."}).status_code == 200
    reply = ReviewResponse.objects.get(review=review)
    path = f"{ROOT}/providers/{profile.pk}/reviews/"
    assert client.get(path).json()["results"][0]["response"] is None
    assert decide(admin_client, "reviewresponse", reply, ContentStatus.PUBLISHED).status_code == 302
    assert client.get(path).json()["results"][0]["response"]["body"] == reply.body
    report_path = f"{ROOT}/reviews/{review.pk}/report/"
    assert outsider.post(report_path, {"reason": "incentive"}).status_code == 204
    assert outsider.post(report_path, {"reason": "incentive"}).status_code == 400
    report = review.reports.get()
    assert decide(admin_client, "reviewreport", report, ReviewReport.Status.UPHELD).status_code == 302
    assert client.get(path).json()["count"] == 1
    assert decide(admin_client, "review", review, ContentStatus.HIDDEN).status_code == 302
    assert client.get(path).json()["count"] == 0
    assert review.actions.count() == 2

    incentive = outsider.post(f"{ROOT}/providers/{profile.pk}/submit/", payload(incentive_disclosed=True), format="json")
    incentive_review = Review.objects.get(pk=incentive.json()["id"])
    response = decide(admin_client, "review", incentive_review, ContentStatus.PUBLISHED)
    assert response.status_code == 200
    assert b"Incentivized reviews are ineligible" in response.content
    assert incentive_review.status == ContentStatus.PENDING


def test_published_aggregates_and_confidence_order_ignore_nonpublic_content(client):
    established = provider("Established clinic")
    newcomer = provider("One high score")
    unrated = provider("Unrated")
    authors = [consumer(f"ratings-{index}") for index in range(21)]
    scores = [
        Review(provider=established, category=established.category, author=author, rating=4 if index < 10 else 5,
               body="A published experience.", experienced_on=timezone.localdate(), status=ContentStatus.PUBLISHED,
               published_at=timezone.now()) for index, author in enumerate(authors[:20])
    ]
    Review.objects.bulk_create(scores)
    Review.objects.create(
        provider=newcomer, category=newcomer.category, author=authors[0], rating=5,
        body="A published experience.", experienced_on=timezone.localdate(), status=ContentStatus.PUBLISHED,
        published_at=timezone.now(),
    )
    Review.objects.create(
        provider=established, category=established.category, author=authors[-1], rating=1,
        body="A pending experience.", experienced_on=timezone.localdate(),
    )
    criterion = RatingCriterion.objects.filter(category=established.category).first()
    ReviewComponent.objects.create(review=scores[0], criterion=criterion, rating=3)
    ReviewComponent.objects.create(review=scores[1], criterion=criterion, rating=5)
    detail = client.get(f"{ROOT}/providers/{established.pk}/ratings/").json()
    assert detail["average_rating"] == 4.5 and detail["review_count"] == 20
    assert detail["latest_review_at"]
    assert [bucket["count"] for bucket in detail["distribution"]] == [10, 10, 0, 0, 0]
    assert detail["components"] == [{"criterion_id": criterion.pk, "name": criterion.name, "average": 4.0, "count": 2}]
    ranking = client.get(f"{DISCOVERY}/providers/", {"sort": "top_rated"}).json()["results"]
    assert [item["id"] for item in ranking] == [established.pk, newcomer.pk, unrated.pk]
    assert ranking[1]["average_rating"] == 5 and ranking[2]["average_rating"] is None
    assert client.get(f"{DISCOVERY}/providers/", {"min_rating": "5.0"}).json()["count"] == 1


def test_private_evidence_requires_owner_or_authorized_staff(settings, tmp_path, admin_client, client):
    settings.PETSTOP_PRIVATE_MEDIA_ROOT = tmp_path
    reviewer = consumer("evidence-author")
    business = user("evidence-provider")
    profile = provider("Evidence clinic", owner=business)
    author = session(reviewer)
    review_id = author.post(f"{ROOT}/providers/{profile.pk}/submit/", payload(), format="json").json()["id"]
    path = f"{ROOT}/reviews/{review_id}/evidence/"
    assert session(business).post(path, {"document": image()}, format="multipart").status_code == 404
    uploaded = author.post(path, {"document": image()}, format="multipart")
    assert uploaded.status_code == 201, uploaded.data
    url = uploaded.json()["url"]
    assert client.get(url).status_code == 403
    assert session(business).get(url).status_code == 404
    response = author.get(url)
    assert response["Content-Disposition"].startswith("attachment;")
    assert "no-store" in response["Cache-Control"]
    assert response.content.startswith(b"RIFF")
    response = admin_client.get(url)
    assert response.status_code == 200
    events = list(PrivateEvidenceAccess.objects.order_by("pk"))
    assert [event.staff_access for event in events] == [False, True]
    assert all(event.document_id == uploaded.json()["id"] for event in events)
    review = Review.objects.get(pk=review_id)
    assert decide(admin_client, "review", review, "confirm_evidence").status_code == 302
    assert review.provenance == Review.Provenance.EVIDENCE_REVIEWED
    assert review.actions.get().field_changed == "provenance"


def test_verification_expiry_and_commercial_breeder_gate(settings, tmp_path, admin_client, client):
    settings.PETSTOP_PRIVATE_MEDIA_ROOT = tmp_path
    owner = consumer("breeder-business")
    profile = provider("Sample establishment", category="breeders", owner=owner)
    profile.address = "Sample licensed location"
    profile.save(update_fields=["address"])
    business = session(owner)
    listing = Listing.objects.create(provider=profile, kind="service", title="Public visit", description="Home visit", status=PublicationStatus.APPROVED)
    ServiceOffering.objects.create(listing=listing)
    public = f"{DISCOVERY}/providers/{profile.pk}/"
    listing_public = f"{DISCOVERY}/listings/{listing.pk}/"
    assert client.get(public).status_code == 404
    assert client.get(listing_public).status_code == 404
    assert session(consumer("breeder-inquirer")).post(f"{DISCOVERY}/inquiries/", {
        "provider_id": profile.pk, "subject": "Visiting", "message": "Please tell me about visiting the establishment.",
    }, format="json").status_code == 404
    requests = f"{ROOT}/business/{profile.pk}/verification/"
    for kind in (VerificationKind.BUSINESS, VerificationKind.BREEDER_COMPLIANCE):
        response = business.post(requests, {"kind": kind, "documents": [image()]}, format="multipart")
        assert response.status_code == 201, response.data
        case = VerificationRequest.objects.get(pk=response.json()["id"])
        assert decide(admin_client, "verificationrequest", case, VerificationStatus.APPROVED).status_code == 200
        assert case.status == VerificationStatus.PENDING
        expiry = (timezone.localdate() + timedelta(days=30)).isoformat()
        checked = decide(admin_client, "verificationrequest", case, VerificationStatus.APPROVED, expires_on_input=expiry)
        assert checked.status_code == 302
        assert case.status == VerificationStatus.APPROVED
    assert client.get(public).status_code == 404
    settings.PETSTOP_ENABLE_COMMERCIAL_BREEDERS = True
    assert client.get(public).json()["breeder_compliance_verified"] is True
    assert client.get(listing_public).status_code == 200
    assert client.get(f"{DISCOVERY}/providers/", {"verified_business": "true"}).json()["count"] == 1
    case.expires_on = timezone.localdate() - timedelta(days=1)
    case.save(update_fields=["expires_on"])
    assert client.get(public).status_code == 404
    assert client.get(listing_public).status_code == 404
    response = business.patch(f"{DISCOVERY}/business/providers/{profile.pk}/", {"address": "A different establishment"}, format="json")
    assert response.status_code == 200
    assert not VerificationRequest.objects.filter(provider=profile, status=VerificationStatus.APPROVED).exists()
    assert ModerationAction.objects.filter(verification__provider=profile, new_value=VerificationStatus.REVOKED).count() == 2


def test_identity_is_private_and_renewal_supersedes_prior_approval(settings, tmp_path, admin_client, client):
    settings.PETSTOP_PRIVATE_MEDIA_ROOT = tmp_path
    owner = consumer("identity-holder")
    applicant = session(owner)
    outsider = session(consumer("identity-outsider"))
    path = f"{ROOT}/account/verification/"
    expiry = (timezone.localdate() + timedelta(days=30)).isoformat()
    cases = []
    for _ in range(2):
        submitted = applicant.post(path, {"kind": "identity", "documents": [image()]}, format="multipart")
        assert submitted.status_code == 201, submitted.data
        case = VerificationRequest.objects.get(pk=submitted.json()["id"])
        assert decide(admin_client, "verificationrequest", case, VerificationStatus.APPROVED, expires_on_input=expiry).status_code == 302
        cases.append(case)
    cases[0].refresh_from_db()
    assert cases[0].status == VerificationStatus.SUPERSEDED
    assert cases[0].actions.filter(new_value=VerificationStatus.SUPERSEDED).exists()
    assert applicant.get(f"{ROOT}/account/").json()["identity_verified"]
    assert not outsider.get(f"{ROOT}/account/").json()["identity_verified"]
    assert outsider.get(path).json()["count"] == 0
    assert client.get(f"{DISCOVERY}/providers/").json()["count"] == 0


def test_review_burst_flag_and_per_account_rate_limit():
    profile = provider("Popular practice")
    path = f"{ROOT}/providers/{profile.pk}/submit/"
    for number in range(5):
        reviewer = session(consumer(f"burst-{number}"))
        assert reviewer.post(path, payload(), format="json").status_code == 201
    assert profile.reviews.filter(burst_flagged=True).count() == 1
    for number in range(3):
        other = provider(f"Other practice {number}")
        response = reviewer.post(f"{ROOT}/providers/{other.pk}/submit/", payload(), format="json")
        assert response.status_code == (201 if number < 2 else 429)
