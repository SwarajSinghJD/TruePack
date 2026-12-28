from django.conf import settings
from django.contrib.staticfiles.views import serve as django_static
from django.urls import path, re_path
from django.views.static import serve

from config.urls import urlpatterns as app_urls


urlpatterns = [
    *app_urls,
    path("static/<path:path>", django_static, {"insecure": True}),
    path("assets/<path:path>", serve, {"document_root": settings.ROOT_DIR / "frontend/dist/assets"}),
    re_path(
        r"^(?:search|adoptions|compare|listings|login|register|reset-password|profile|verify-email|dashboard|business)(?:/.*)?$",
        serve, {"path": "index.html", "document_root": settings.ROOT_DIR / "frontend/dist"},
    ),
]
