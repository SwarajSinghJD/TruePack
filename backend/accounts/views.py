from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.forms import PasswordResetForm
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import User
from .permissions import CanAdminister, CanModerate, IsProfileOwner
from .serializers import (
    CsrfSerializer,
    DetailSerializer,
    LoginSerializer,
    PasswordResetRequestSerializer,
    ProfileSerializer,
    RegistrationSerializer,
)


@method_decorator(never_cache, name="dispatch")
class CsrfView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(responses={200: CsrfSerializer})
    def get(self, request):
        return Response({"csrfToken": get_token(request._request)})


@method_decorator(never_cache, name="dispatch")
@method_decorator(csrf_protect, name="dispatch")
class PublicAccountWriteView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]


class RegisterView(PublicAccountWriteView):
    @extend_schema(request=RegistrationSerializer, responses={201: ProfileSerializer})
    def post(self, request):
        serializer = RegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(ProfileSerializer(user).data, status=status.HTTP_201_CREATED)


class LoginView(PublicAccountWriteView):
    @extend_schema(request=LoginSerializer, responses={200: ProfileSerializer, 400: DetailSerializer})
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = authenticate(request._request, **serializer.validated_data)
        if user is None:
            return Response(
                {"detail": "Invalid username or password."}, status=status.HTTP_400_BAD_REQUEST
            )
        login(request._request, user)
        return Response(ProfileSerializer(user).data)


@method_decorator(never_cache, name="dispatch")
class LogoutView(APIView):
    @extend_schema(request=None, responses={204: None})
    def post(self, request):
        logout(request._request)
        return Response(status=status.HTTP_204_NO_CONTENT)


@method_decorator(never_cache, name="dispatch")
class ProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = ProfileSerializer
    permission_classes = [IsAuthenticated, IsProfileOwner]
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        account = generics.get_object_or_404(User, pk=self.request.user.pk)
        self.check_object_permissions(self.request, account)
        return account


class PasswordResetRequestView(PublicAccountWriteView):
    @extend_schema(request=PasswordResetRequestSerializer, responses={200: DetailSerializer})
    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        form = PasswordResetForm(serializer.validated_data)
        if form.is_valid():
            form.save(
                request=request._request, use_https=request.is_secure(),
                domain_override=settings.PUBLIC_ORIGIN.removeprefix("https://") or None,
            )
        return Response({"detail": "If an eligible account exists, a reset link will be sent."})


class ModerationAccessView(APIView):
    permission_classes = [IsAuthenticated, CanModerate]

    @extend_schema(responses={200: DetailSerializer})
    def get(self, request):
        return Response({"detail": "Moderation access granted."})


class AdministrationAccessView(APIView):
    permission_classes = [IsAuthenticated, CanAdminister]

    @extend_schema(responses={200: DetailSerializer})
    def get(self, request):
        return Response({"detail": "Administration access granted."})
