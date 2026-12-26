import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.permissions import IsProfileOwner
from .helpers import SAMPLE_PASSWORD, csrf_token

pytestmark = pytest.mark.django_db


def test_profile_is_private_and_updates_only_owner_fields(browser, account):
    other = get_user_model().objects.create_user(username="samir")
    url = reverse("profile")
    assert browser.get(url).status_code == 403
    assert browser.login(username=account.username, password=SAMPLE_PASSWORD)
    assert browser.patch(url, {"city": "Pune"}, format="json").status_code == 403
    response = browser.patch(
        url,
        {"id": other.pk, "city": "Pune", "email": "new@example.test", "is_staff": True},
        format="json",
        HTTP_X_CSRFTOKEN=csrf_token(browser),
    )
    assert response.status_code == 200
    account.refresh_from_db()
    other.refresh_from_db()
    assert account.city == "Pune" and other.city == ""
    assert account.email == "neha@example.test" and not account.is_staff
    request = response.renderer_context["request"]
    assert not IsProfileOwner().has_object_permission(request, None, other)


def test_role_endpoints_and_django_admin_use_groups(account):
    client = APIClient()
    moderation = reverse("moderation-access")
    administration = reverse("administration-access")
    user_admin = reverse("admin:accounts_user_changelist")
    assert client.get(moderation).status_code == 403
    assert client.login(username=account.username, password=SAMPLE_PASSWORD)
    assert client.get(moderation).status_code == 403
    assert client.get(administration).status_code == 403
    assert client.get(user_admin).status_code == 302

    account.groups.add(Group.objects.get(name="Moderators"))
    assert client.get(moderation).status_code == 200
    assert client.get(administration).status_code == 403

    account.is_staff = True
    account.save(update_fields=["is_staff"])
    assert client.get(administration).status_code == 403
    assert client.get(user_admin).status_code == 403

    account.groups.add(Group.objects.get(name="Administrators"))
    assert client.get(administration).status_code == 200
    assert client.get(user_admin).status_code == 200
