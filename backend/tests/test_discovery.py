from io import BytesIO
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image
from rest_framework.test import APIClient

from discovery.models import (
    AdoptionListing, Breed, GalleryImage, Listing, Locality, Organization, OrganizationMembership,
    ProviderCategory, ProviderProfile, PublicationStatus,
)

from .helpers import csrf_token


pytestmark = pytest.mark.django_db
STATUS = PublicationStatus
ROOT = "/api/v1/discovery"


def user(username):
    return get_user_model().objects.create_user(username=username)


def session(account):
    client = APIClient()
    client.force_login(account)
    return client


def provider(name, category="veterinary", state=STATUS.APPROVED, locality="baner", owner=None):
    profile = ProviderProfile.objects.create(
        organization=Organization.objects.create(name=name), name=name,
        category=ProviderCategory.objects.get(slug=category), status=state,
        locality=Locality.objects.get(city__slug="pune", slug=locality),
        description="Quiet socialization and Golden Retriever meet-ups.",
    )
    if owner:
        OrganizationMembership.objects.create(organization=profile.organization, user=owner, role="owner")
    return profile


def animal(profile, title, state=STATUS.APPROVED):
    listing = Listing.objects.create(
        provider=profile, kind=Listing.Kind.ADOPTION, title=title, description="An animal looking for a home.",
        status=state,
    )
    AdoptionListing.objects.create(listing=listing, species="dog", breed=Breed.objects.get(slug="indie-dog"))
    return listing


def moderation(admin_client, model, item, action):
    url = reverse(f"admin:discovery_{model}_changelist")
    response = admin_client.post(url, {"action": action, "_selected_action": [item.pk]})
    assert response.status_code == 302
    item.refresh_from_db()


def test_catalog_search_breed_location_ordering_and_pagination(client, settings):
    settings.DEBUG = True
    settings.PETSTOP_LOCAL_BREEDER_PREVIEW = True
    assert len(client.get(f"{ROOT}/catalog/").json()["categories"]) == 11
    first = provider("Arbor Dogs", category="breeders")
    second = provider("Birch Dogs", locality="aundh")
    first.breeds.add(Breed.objects.get(slug="golden-retriever"))
    first.breeds.add(Breed.objects.get(slug="labrador"))
    provider("Hidden dogs", state=STATUS.PENDING).breeds.add(*first.breeds.all())

    response = client.get(f"{ROOT}/providers/", {
        "q": "golden retriever", "breed": "golden-retriever", "city": "pune",
        "category": "breeders", "locality": "baner",
    })
    assert response.status_code == 200
    assert [entry["id"] for entry in response.json()["results"]] == [first.pk]
    for index in range(12):
        provider(f"Club {index:02}")
    first_page = client.get(f"{ROOT}/providers/", {"sort": "name"}).json()
    assert first_page["count"] == 14 and len(first_page["results"]) == 12
    assert [entry["id"] for entry in first_page["results"][:2]] == [first.pk, second.pk]
    assert client.get(first_page["next"], {"sort": "name", "page": 2}).status_code == 200


def test_comparison_and_saved_providers_only_expose_live_profiles(client):
    first = provider("First")
    second = provider("Second")
    hidden = provider("Review pending", state=STATUS.PENDING)
    response = client.get(f"{ROOT}/providers/compare/", {"ids": f"{second.pk},{first.pk}"})
    assert [profile["id"] for profile in response.json()] == [second.pk, first.pk]
    assert client.get(f"{ROOT}/providers/compare/", {"ids": f"{hidden.pk},{first.pk}"}).status_code == 404
    assert client.get(f"{ROOT}/providers/compare/", {"ids": f"{first.pk},{first.pk}"}).status_code == 400
    owner = session(user("saver"))
    outsider = session(user("other-saver"))
    for _ in range(2):
        assert owner.put(f"{ROOT}/saved/{first.pk}/").json() == {"saved": True}
    assert owner.get(f"{ROOT}/saved/").json()["count"] == 1
    assert outsider.get(f"{ROOT}/saved/").json()["count"] == 0
    first.status = STATUS.SUSPENDED
    first.save(update_fields=["status"])
    assert owner.get(f"{ROOT}/saved/").json()["count"] == 0
    assert owner.delete(f"{ROOT}/saved/{first.pk}/").status_code == 204


def test_business_ownership_submission_approval_and_edit_workflow(admin_client, client):
    owner = user("business-owner")
    authorized = session(owner)
    outsider = session(user("outside-owner"))
    payload = {
        "name": "Household Pet Care", "category_id": ProviderCategory.objects.get(slug="grooming").pk,
        "locality_id": Locality.objects.get(city__slug="pune", slug="baner").pk,
        "description": "Appointment-based grooming.", "contact_email": "care@example.test",
        "status": "approved", "is_demo": True,
    }
    response = authorized.post(f"{ROOT}/business/providers/", payload, format="json")
    assert response.status_code == 201, response.data
    assert response.json()["status"] == "draft" and response.json()["is_demo"] is False
    profile = ProviderProfile.objects.get(pk=response.json()["id"])
    assert OrganizationMembership.objects.get(organization=profile.organization, user=owner).role == "owner"
    path = f"{ROOT}/business/providers/{profile.pk}/"
    assert outsider.patch(path, {"name": "Taken over"}, format="json").status_code == 404
    assert client.get(f"{ROOT}/providers/{profile.pk}/").status_code == 404
    assert authorized.post(f"{path}submit/").json()["status"] == "pending"
    assert authorized.patch(path, {"name": "Pending change"}, format="json").status_code == 400

    moderation(admin_client, "providerprofile", profile, "reject_pending")
    assert profile.status == STATUS.REJECTED and profile.review_note
    assert authorized.post(f"{path}submit/").status_code == 200
    moderation(admin_client, "providerprofile", profile, "approve_pending")
    assert profile.status == STATUS.APPROVED
    assert client.get(f"{ROOT}/providers/{profile.pk}/").status_code == 200

    response = authorized.post(f"{path}listings/", {
        "kind": "service", "title": "Grooming appointment", "description": "A gentle visit.",
        "service": {"hours": "Weekdays", "booking_notes": "Request a time."},
    }, format="json")
    assert response.status_code == 201, response.data
    listing = Listing.objects.get(pk=response.json()["id"])
    listing_path = f"{path}listings/{listing.pk}/"
    assert outsider.get(listing_path).status_code == 404
    assert authorized.post(f"{listing_path}submit/").json()["status"] == "pending"
    moderation(admin_client, "listing", listing, "approve_pending")
    assert client.get(f"{ROOT}/listings/{listing.pk}/").json()["service"]["hours"] == "Weekdays"

    response = authorized.patch(path, {"name": "Household Grooming"}, format="json")
    assert response.json()["status"] == "draft"
    profile.organization.refresh_from_db()
    assert profile.organization.name == "Household Grooming"
    assert client.get(f"{ROOT}/listings/{listing.pk}/").status_code == 404


def test_adoption_details_availability_and_inquiry_target(client):
    owner = user("shelter-owner")
    shelter = provider("Shelter", "shelters", owner=owner)
    other_shelter = provider("Other shelter", "adoption-centres")
    published = animal(shelter, "Miso")
    animal(shelter, "Pending animal", STATUS.PENDING)
    not_owned = animal(other_shelter, "Alfie")
    results = client.get(f"{ROOT}/adoptions/", {"breed": "indie-dog", "city": "pune"}).json()["results"]
    assert {entry["id"] for entry in results} == {published.pk, not_owned.pk}

    consumer = session(user("adopter"))
    payload = {"provider_id": shelter.pk, "listing_id": not_owned.pk, "subject": "Adoption", "message": "Can you tell me about this animal?"}
    assert consumer.post(f"{ROOT}/inquiries/", payload, format="json").status_code == 404

    owner_client = session(owner)
    path = f"{ROOT}/business/providers/{shelter.pk}/listings/{published.pk}/availability/"
    response = owner_client.patch(path, {"availability": "adopted"}, format="json")
    assert response.status_code == 200, response.data
    assert response.json()["status"] == "approved"
    assert client.get(f"{ROOT}/listings/{published.pk}/").json()["adoption"]["availability"] == "adopted"
    payload["listing_id"] = published.pk
    assert consumer.post(f"{ROOT}/inquiries/", payload, format="json").status_code == 400


def test_inquiry_permissions_replies_history_and_csrf(browser):
    owner = user("inbox-owner")
    profile = provider("Care provider", owner=owner)
    sender = user("sender")
    browser.force_login(sender)
    payload = {"provider_id": profile.pk, "subject": "A first visit", "message": "Do you have appointments next week?"}
    assert browser.post(f"{ROOT}/inquiries/", payload, format="json").status_code == 403
    token = csrf_token(browser)
    response = browser.post(f"{ROOT}/inquiries/", payload, format="json", HTTP_X_CSRFTOKEN=token)
    assert response.status_code == 201, response.data
    assert browser.post(f"{ROOT}/inquiries/", payload, format="json", HTTP_X_CSRFTOKEN=token).status_code == 400
    inquiry = response.json()["id"]
    consumer_path = f"{ROOT}/inquiries/{inquiry}/"
    inbox_path = f"{ROOT}/business/inquiries/{inquiry}/"
    outsider = session(user("unrelated"))
    assert outsider.get(consumer_path).status_code == 404
    assert outsider.get(inbox_path).status_code == 404
    assert browser.post(f"{consumer_path}events/", {"status": "closed"}, format="json", HTTP_X_CSRFTOKEN=token).status_code == 403
    owner_client = session(owner)
    assert owner_client.get(consumer_path).status_code == 404
    assert owner_client.post(f"{inbox_path}events/", {"message": "Tuesday is available."}, format="json").status_code == 201
    assert owner_client.post(f"{inbox_path}events/", {"status": "closed"}, format="json").status_code == 201
    history = browser.get(consumer_path).json()
    assert history["status"] == "closed"
    assert [event["kind"] for event in history["events"]] == ["message", "message", "status"]
    assert browser.post(f"{consumer_path}events/", {"message": "Thank you."}, format="json", HTTP_X_CSRFTOKEN=token).status_code == 400


def test_inquiries_have_a_per_consumer_daily_limit():
    consumer = session(user("frequent-inquirer"))
    for index in range(9):
        profile = provider(f"Business {index}")
        response = consumer.post(f"{ROOT}/inquiries/", {
            "provider_id": profile.pk, "subject": "Appointments", "message": "Can I ask about your hours next week?",
        }, format="json")
        assert response.status_code == (201 if index < 8 else 429)
    assert 0 < int(response["Retry-After"]) <= 24 * 60 * 60


def test_gallery_reencodes_uploads_and_honors_moderation(
    settings, tmp_path, client, admin_client, django_capture_on_commit_callbacks,
):
    settings.MEDIA_ROOT = tmp_path
    owner = user("gallery-owner")
    profile = provider("Photo studio", state=STATUS.DRAFT, owner=owner)
    profile.contact_email = "studio@example.test"
    profile.save(update_fields=["contact_email"])
    path = f"{ROOT}/business/providers/{profile.pk}/"
    owner_client = session(owner)
    invalid = SimpleUploadedFile("fake.jpg", b"not an image", content_type="image/jpeg")
    assert owner_client.post(f"{path}images/", {"image": invalid, "alt": "Fake"}).status_code == 400
    buffer = BytesIO()
    Image.new("RGB", (48, 32), "beige").save(buffer, format="JPEG")
    image = SimpleUploadedFile("fixture.jpg", buffer.getvalue(), content_type="image/jpeg")
    response = owner_client.post(f"{path}images/", {"image": image, "alt": "The photo"})
    assert response.status_code == 201, response.data
    media_url = response.json()["url"]
    assert client.get(media_url).status_code == 404
    assert admin_client.get(media_url).status_code == 200
    assert owner_client.get(media_url)["Content-Type"] == "image/webp"
    assert owner_client.post(f"{path}submit/").status_code == 200
    moderation(admin_client, "providerprofile", profile, "approve_pending")
    assert client.get(media_url).status_code == 200
    stored_path = Path(GalleryImage.objects.get(pk=response.json()["id"]).file.path)
    assert stored_path.is_file()
    with django_capture_on_commit_callbacks(execute=True):
        assert owner_client.delete(f"{path}images/{response.json()['id']}/").status_code == 204
    assert not GalleryImage.objects.exists()
    assert client.get(media_url).status_code == 404
    assert not stored_path.exists()
