import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.core.validators import DomainNameValidator

from .base import *  # noqa: F403


def required(name):
    value = os.environ.get(name)
    if not value or not value.strip():
        raise ImproperlyConfigured(f"Set {name} in the production environment.")
    return value


DEBUG = False
SECRET_KEY = required("PETSTOP_SECRET_KEY")
if len(SECRET_KEY) < 50 or len(set(SECRET_KEY)) < 8 or SECRET_KEY.startswith(("django-insecure-", "replace-")):
    raise ImproperlyConfigured("PETSTOP_SECRET_KEY must be a unique random production secret.")

PUBLIC_HOST = required("TRUEPACK_HOST")
try:
    DomainNameValidator(accept_idna=False)(PUBLIC_HOST)
except ValidationError as exc:
    raise ImproperlyConfigured("TRUEPACK_HOST must be one DNS name without a scheme or port.") from exc
ALLOWED_HOSTS = [PUBLIC_HOST]
PUBLIC_ORIGIN = f"https://{PUBLIC_HOST}"
TRUEPACK_INDEX_PUBLIC = os.environ.get("TRUEPACK_INDEX_PUBLIC", "0") == "1"
TRUEPACK_ASSET_MANIFEST = Path(os.environ.get("TRUEPACK_ASSET_MANIFEST", ROOT_DIR / "frontend/dist/.vite/manifest.json"))

# Only the private Caddy-to-Django network can reach the application port.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
TRUEPACK_TRUST_EDGE_IP = True
TRUEPACK_STRUCTURED_REQUEST_LOGS = True
SECURE_SSL_REDIRECT = True
SECURE_REDIRECT_EXEMPT = [r"^internal/(livez|readyz)/$"]
SECURE_HSTS_SECONDS = 31_536_000
SECURE_HSTS_INCLUDE_SUBDOMAINS = False
SECURE_HSTS_PRELOAD = False
# This policy covers the configured host. Preload and subdomains require control of the larger domain.
SILENCED_SYSTEM_CHECKS = ["security.W005", "security.W021"]
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
SESSION_COOKIE_AGE = 60 * 60 * 24 * 7
PASSWORD_RESET_TIMEOUT = 3600

PETSTOP_LOCAL_BREEDER_PREVIEW = False
PETSTOP_ENABLE_COMMERCIAL_BREEDERS = False
TRUEPACK_SIMULATED_PROMOTIONS = False

db_host = required("PETSTOP_DB_HOST")
db_name = required("PETSTOP_DB_NAME")
db_user = required("PETSTOP_DB_USER")
db_sslmode = os.environ.get("TRUEPACK_DB_SSLMODE", "verify-full")
if db_name in {"postgres", "petstop_dev", "petstop_test"} or db_user in {"postgres", "petstop_app", "petstop_test"}:
    raise ImproperlyConfigured("Provision a dedicated production database and a non-superuser production role.")
if db_sslmode != "verify-full" and not (db_sslmode == "disable" and db_host == "postgres"):
    raise ImproperlyConfigured("Use verify-full for remote PostgreSQL. Only the private compose service permits disable.")

db_options = {"sslmode": db_sslmode, "connect_timeout": 3}
if db_sslmode == "verify-full":
    db_options["sslrootcert"] = os.environ.get("TRUEPACK_DB_SSLROOTCERT", "system")

DATABASES = {"default": {
    "ENGINE": "django.db.backends.postgresql", "NAME": db_name, "USER": db_user,
    "PASSWORD": required("PETSTOP_DB_PASSWORD"), "HOST": db_host, "PORT": os.environ.get("PETSTOP_DB_PORT", "5432"),
    "CONN_MAX_AGE": 60, "CONN_HEALTH_CHECKS": True, "OPTIONS": db_options,
}}

STATIC_ROOT = Path(os.environ.get("TRUEPACK_STATIC_ROOT", "/srv/truepack/static")).resolve()
MEDIA_ROOT = Path(os.environ.get("PETSTOP_MEDIA_ROOT", "/srv/truepack/media")).resolve()
PETSTOP_PRIVATE_MEDIA_ROOT = Path(os.environ.get("PETSTOP_PRIVATE_MEDIA_ROOT", "/srv/truepack/evidence")).resolve()
asset_root = TRUEPACK_ASSET_MANIFEST.resolve().parent.parent
roots = (STATIC_ROOT, MEDIA_ROOT, PETSTOP_PRIVATE_MEDIA_ROOT, asset_root)
if any(left == right or left.is_relative_to(right) or right.is_relative_to(left)
       for index, left in enumerate(roots) for right in roots[index + 1:]):
    raise ImproperlyConfigured("Use separate, non-overlapping directories for evidence, gallery, static and frontend files.")

EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = required("TRUEPACK_SMTP_HOST")
try:
    EMAIL_PORT = int(os.environ.get("TRUEPACK_SMTP_PORT", "587"))
except ValueError as exc:
    raise ImproperlyConfigured("TRUEPACK_SMTP_PORT must be a port number.") from exc
EMAIL_HOST_USER = required("TRUEPACK_SMTP_USER")
EMAIL_HOST_PASSWORD = required("TRUEPACK_SMTP_PASSWORD")
EMAIL_USE_TLS = True
EMAIL_TIMEOUT = 8
DEFAULT_FROM_EMAIL = required("PETSTOP_DEFAULT_FROM_EMAIL")

SPECTACULAR_SETTINGS = {
    **SPECTACULAR_SETTINGS,
    "SERVE_PERMISSIONS": ["rest_framework.permissions.IsAdminUser"],
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"safe_json": {"()": "core.operations.ProductionLogFormatter"}},
    "handlers": {"stderr": {"class": "logging.StreamHandler", "formatter": "safe_json"}},
    "loggers": {
        "django": {"handlers": ["stderr"], "level": "WARNING", "propagate": False},
        "truepack": {"handlers": ["stderr"], "level": "INFO", "propagate": False},
    },
    "root": {"handlers": ["stderr"], "level": "WARNING"},
}
