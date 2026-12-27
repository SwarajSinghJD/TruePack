from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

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
    path("docs/", SpectacularSwaggerView.as_view(url_name="api-schema"), name="api-docs"),
]

urlpatterns = [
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
