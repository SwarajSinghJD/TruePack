from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[3]
BACKEND_DIR = ROOT_DIR / "backend"

DEBUG = False
ALLOWED_HOSTS = []

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.sitemaps",
    "django.contrib.postgres",
    "rest_framework",
    "drf_spectacular",
    "drf_spectacular_sidecar",
    "accounts.apps.AccountsConfig",
    "core",
    "discovery",
    "reputation",
    "monetization",
]

MIDDLEWARE = [
    "core.operations.RequestLogMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "core.operations.AccountRateLimitMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BACKEND_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    }
]

AUTH_USER_MODEL = "accounts.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": f"django.contrib.auth.password_validation.{validator}"}
    for validator in (
        "UserAttributeSimilarityValidator",
        "MinimumLengthValidator",
        "CommonPasswordValidator",
        "NumericPasswordValidator",
    )
]

LANGUAGE_CODE = "en-in"
TIME_ZONE = "Asia/Kolkata"
USE_I18N = True
USE_TZ = True
STATIC_URL = "/static/"
MEDIA_ROOT = ROOT_DIR / "media"
PETSTOP_PRIVATE_MEDIA_ROOT = ROOT_DIR / "private-media"
PETSTOP_LOCAL_BREEDER_PREVIEW = False
PETSTOP_ENABLE_COMMERCIAL_BREEDERS = False
TRUEPACK_SIMULATED_PROMOTIONS = True
TRUEPACK_TRUST_EDGE_IP = False
TRUEPACK_STRUCTURED_REQUEST_LOGS = False
TRUEPACK_INDEX_PUBLIC = False
TRUEPACK_ASSET_MANIFEST = ROOT_DIR / "frontend/dist/.vite/manifest.json"
PUBLIC_ORIGIN = ""
TRUEPACK_ACCOUNT_BUDGETS = {
    "login": (20, 300), "register": (8, 3600), "reset": (8, 3600),
    "reset_confirm": (15, 900), "email_confirm": (20, 900),
}
DATA_UPLOAD_MAX_MEMORY_SIZE = 512 * 1024
DATA_UPLOAD_MAX_NUMBER_FIELDS = 200
DATA_UPLOAD_MAX_NUMBER_FILES = 4
FILE_UPLOAD_MAX_MEMORY_SIZE = 512 * 1024
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SECURE = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_HTTPONLY = True
CSRF_COOKIE_SECURE = True
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_FAILURE_VIEW = "core.views.csrf_failure"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "TruePack API",
    "DESCRIPTION": "TruePack accounts, discovery, reputation, promotions and analytics.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "ENUM_NAME_OVERRIDES": {
        "HealthState": ["ok", "unavailable"],
        "PublicationState": "discovery.models.PublicationStatus",
        "ListingKind": [("adoption", "Adoption"), ("service", "Service or products")],
        "InquiryState": [("new", "New"), ("in_progress", "In progress"), ("closed", "Closed")],
        "InquiryEventKind": [("message", "Message"), ("status", "Status change")],
        "ReviewPublicationStatus": "reputation.models.ContentStatus",
        "ReviewReportStatus": [("open", "Open"), ("upheld", "Upheld"), ("dismissed", "Dismissed")],
        "VerificationStatus": "reputation.models.VerificationStatus",
        "VerificationKind": "reputation.models.VerificationKind",
    },
    "SWAGGER_UI_DIST": "SIDECAR",
    "SWAGGER_UI_FAVICON_HREF": "SIDECAR",
}
