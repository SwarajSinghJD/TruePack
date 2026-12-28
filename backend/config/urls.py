from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerSplitView

from core.views import internal_health
from discovery import seo

admin.site.site_header = "TruePack administration"
admin.site.site_title = "TruePack Admin"
admin.site.index_title = "TruePack management"

api_v1 = [
    path("", include("core.urls")),
    path("auth/", include("accounts.urls")),
    path("discovery/", include("discovery.urls")),
    path("reputation/", include("reputation.urls")),
    path("monetization/", include("monetization.urls")),
    path("schema/", SpectacularAPIView.as_view(), name="api-schema"),
    path("docs/", SpectacularSwaggerSplitView.as_view(url_name="api-schema"), name="api-docs"),
]

urlpatterns = [
    path("", seo.home_page, name="public-home"),
    path("providers/<int:pk>", seo.provider_page, name="public-provider"),
    path("categories/<slug:slug>", seo.category_page, name="public-category"),
    path("robots.txt", seo.robots, name="public-robots"),
    path("sitemap.xml", seo.sitemap, name="public-sitemap"),
    path("sitemaps/<slug:section>.xml", seo.sitemap, name="public-sitemap-section"),
    path("internal/livez/", internal_health, {"check_database": False}, name="livez"),
    path("internal/readyz/", internal_health, {"check_database": True}, name="readyz"),
    path("admin/", admin.site.urls),
    path("api/v1/", include(api_v1)),
    path(
        "account-recovery/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(),
        name="password_reset_confirm",
    ),
    path(
        "account-recovery/complete/",
        auth_views.PasswordResetCompleteView.as_view(),
        name="password_reset_complete",
    ),
]
