import os

from django.core.management.utils import get_random_secret_key
from dotenv import dotenv_values

from .base import *  # noqa: F403

env = {**dotenv_values(ROOT_DIR / ".env.test", interpolate=False), **os.environ}  # noqa: F405
SECRET_KEY = get_random_secret_key()
ALLOWED_HOSTS = ["testserver", "127.0.0.1", "localhost"]
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": "petstop_test",
        "USER": "petstop_test",
        "PASSWORD": env.get("PETSTOP_TEST_DB_PASSWORD") or "",
        "HOST": env.get("PETSTOP_TEST_DB_HOST", "localhost"),
        "PORT": env.get("PETSTOP_TEST_DB_PORT", "5432"),
        "TEST": {"NAME": "petstop_test"},
    }
}
