import pytest
from django.conf import settings
from django.db import DEFAULT_DB_ALIAS


def pytest_configure(config):
    if settings.SETTINGS_MODULE != "config.settings.test":
        raise pytest.UsageError("PetStop pytest runs require config.settings.test.")

    database = settings.DATABASES[DEFAULT_DB_ALIAS]
    if (
        set(settings.DATABASES) != {DEFAULT_DB_ALIAS}
        or database["NAME"] != "petstop_test"
        or database["TEST"]["NAME"] != "petstop_test"
        or database["USER"] != "petstop_test"
    ):
        raise pytest.UsageError("PetStop pytest runs require the disposable petstop_test database and role.")
