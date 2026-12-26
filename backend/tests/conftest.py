import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from .helpers import SAMPLE_PASSWORD


@pytest.fixture
def account(db):
    return get_user_model().objects.create_user(
        username="neha", email="neha@example.test", password=SAMPLE_PASSWORD
    )


@pytest.fixture
def browser():
    return APIClient(enforce_csrf_checks=True)
