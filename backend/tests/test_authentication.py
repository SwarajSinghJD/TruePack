import re
from urllib.parse import urlsplit

import pytest
from django.contrib.auth import get_user_model
from django.core import mail
from django.urls import reverse

from .helpers import SAMPLE_PASSWORD, csrf_token

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    ("endpoint", "data"),
    [
        ("register", {"username": "neha", "password": SAMPLE_PASSWORD}),
        ("login", {"username": "neha", "password": SAMPLE_PASSWORD}),
        ("password-reset", {"email": "neha@example.test"}),
    ],
)
def test_public_writes_require_csrf(browser, endpoint, data):
    assert browser.post(reverse(endpoint), data, format="json").status_code == 403
    token = csrf_token(browser)
    response = browser.post(
        reverse(endpoint),
        data,
        format="json",
        HTTP_X_CSRFTOKEN=token,
        HTTP_ORIGIN="https://unrelated.example.test",
    )
    assert response.status_code == 403


def test_registration_normalizes_identifiers_and_prevents_privilege_assignment(browser):
    url = reverse("register")
    token = csrf_token(browser)
    account_data = {
        "username": "\uff43hitra",
        "email": "Chitra@Example.test",
        "password": SAMPLE_PASSWORD,
        "is_staff": True,
        "is_superuser": True,
    }
    response = browser.post(url, account_data, format="json", HTTP_X_CSRFTOKEN=token)
    assert response.status_code == 201
    assert "password" not in response.json()
    user = get_user_model().objects.get(username="chitra")
    assert user.email == "chitra@example.test"
    assert user.check_password(SAMPLE_PASSWORD)
    assert not user.is_staff and not user.is_superuser and not user.groups.exists()
    assert browser.get(reverse("profile")).status_code == 403

    account_data["email"] = "other@example.test"
    assert browser.post(url, account_data, format="json", HTTP_X_CSRFTOKEN=token).status_code == 400
    account_data["username"] = "chitra2"
    account_data["email"] = user.email
    assert browser.post(url, account_data, format="json", HTTP_X_CSRFTOKEN=token).status_code == 400
    account_data.update(email="other@example.test", password="password")
    response = browser.post(url, account_data, format="json", HTTP_X_CSRFTOKEN=token)
    assert "password" in response.json()


def test_session_login_rotates_csrf_and_logout_invalidates_session(browser, account):
    old_token = csrf_token(browser)
    invalid = browser.post(
        reverse("login"),
        {"username": account.username, "password": "wrong"},
        format="json",
        HTTP_X_CSRFTOKEN=old_token,
    )
    assert invalid.status_code == 400

    response = browser.post(
        reverse("login"),
        {"username": "\uff4eeha", "password": SAMPLE_PASSWORD},
        format="json",
        HTTP_X_CSRFTOKEN=old_token,
    )
    assert response.status_code == 200
    assert response.cookies["sessionid"]["httponly"]
    assert response.cookies["sessionid"]["secure"]
    assert response.cookies["csrftoken"]["httponly"]
    assert response.cookies["csrftoken"]["secure"]
    assert browser.get(reverse("profile")).json()["id"] == account.pk

    logout_url = reverse("logout")
    assert browser.post(logout_url).status_code == 403
    assert browser.post(logout_url, HTTP_X_CSRFTOKEN=old_token).status_code == 403
    assert browser.post(logout_url, HTTP_X_CSRFTOKEN=csrf_token(browser)).status_code == 204
    assert browser.get(reverse("profile")).status_code == 403


def test_password_reset_generic_response_and_one_time_link(browser, account):
    url = reverse("password-reset")
    token = csrf_token(browser)
    unknown = browser.post(
        url, {"email": "unknown@example.test"}, format="json", HTTP_X_CSRFTOKEN=token
    )
    assert unknown.status_code == 200
    assert mail.outbox == []

    known = browser.post(url, {"email": account.email}, format="json", HTTP_X_CSRFTOKEN=token)
    assert known.status_code == 200
    assert known.json() == unknown.json()
    assert mail.outbox[0].to == [account.email]
    reset_link = re.search(r"https?://\S+", mail.outbox[0].body).group()
    path = urlsplit(reset_link).path
    redirect = browser.get(path)
    assert redirect.status_code == 302
    form = browser.get(redirect.url)
    assert form.status_code == 200
    form_token = re.search(rb'name="csrfmiddlewaretoken" value="([^"]+)"', form.content)[1].decode()
    new_password = "Meadow-bridge-example!6423"
    response = browser.post(
        redirect.url,
        {
            "csrfmiddlewaretoken": form_token,
            "new_password1": new_password,
            "new_password2": new_password,
        },
        format="multipart",
    )
    assert response.url == reverse("password_reset_complete")
    account.refresh_from_db()
    assert account.check_password(new_password)
    assert browser.get(path).context_data["validlink"] is False
