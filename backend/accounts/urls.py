from django.urls import path

from .views import (
    AdministrationAccessView,
    CsrfView,
    LoginView,
    LogoutView,
    ModerationAccessView,
    PasswordResetRequestView,
    ProfileView,
    RegisterView,
)

urlpatterns = [
    path("csrf/", CsrfView.as_view(), name="csrf"),
    path("register/", RegisterView.as_view(), name="register"),
    path("login/", LoginView.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("profile/", ProfileView.as_view(), name="profile"),
    path("password-reset/", PasswordResetRequestView.as_view(), name="password-reset"),
    path("moderation/", ModerationAccessView.as_view(), name="moderation-access"),
    path("administration/", AdministrationAccessView.as_view(), name="administration-access"),
]
