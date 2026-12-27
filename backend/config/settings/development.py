import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import dotenv_values

from .base import *  # noqa: F403

env = {**dotenv_values(ROOT_DIR / ".env", interpolate=False), **os.environ}  # noqa: F405
SECRET_KEY = env.get("PETSTOP_SECRET_KEY")
if not SECRET_KEY:
    raise ImproperlyConfigured("Set PETSTOP_SECRET_KEY in the root .env file.")

DEBUG = True
ALLOWED_HOSTS = ["127.0.0.1", "localhost"]
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
DEFAULT_FROM_EMAIL = env.get("PETSTOP_DEFAULT_FROM_EMAIL", "accounts@petstop.local")
if env.get("PETSTOP_MEDIA_ROOT"):
    MEDIA_ROOT = Path(env["PETSTOP_MEDIA_ROOT"])
if env.get("PETSTOP_PRIVATE_MEDIA_ROOT"):
    PETSTOP_PRIVATE_MEDIA_ROOT = Path(env["PETSTOP_PRIVATE_MEDIA_ROOT"])
PETSTOP_LOCAL_BREEDER_PREVIEW = env.get("PETSTOP_LOCAL_BREEDER_PREVIEW", "1") == "1"
PETSTOP_ENABLE_COMMERCIAL_BREEDERS = env.get("PETSTOP_ENABLE_COMMERCIAL_BREEDERS", "0") == "1"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env.get("PETSTOP_DB_NAME", "petstop_dev"),
        "USER": env.get("PETSTOP_DB_USER", "petstop_app"),
        "PASSWORD": env.get("PETSTOP_DB_PASSWORD") or "",
        "HOST": env.get("PETSTOP_DB_HOST", "localhost"),
        "PORT": env.get("PETSTOP_DB_PORT", "5432"),
    }
}
