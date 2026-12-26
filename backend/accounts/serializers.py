from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from rest_framework import serializers
from rest_framework.validators import UniqueValidator

from .models import User


class UsernameField(serializers.CharField):
    def to_internal_value(self, data):
        value = super().to_internal_value(data)
        return User.normalize_username(value) if len(value) <= self.max_length else value


class ProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "username", "email", "first_name", "last_name", "city")
        read_only_fields = ("id", "username", "email")

    def update(self, instance, validated_data):
        for field, value in validated_data.items():
            setattr(instance, field, value)
        if validated_data:
            instance.save(update_fields=validated_data)
        return instance


class RegistrationSerializer(serializers.ModelSerializer):
    username = UsernameField(
        max_length=150,
        validators=[User.username_validator, UniqueValidator(queryset=User.objects.all())],
    )
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=128)

    class Meta:
        model = User
        fields = ("username", "email", "password")

    def validate_email(self, value):
        value = value.lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("An account already uses this email address.")
        return value

    def validate(self, attrs):
        user = User(username=attrs["username"], email=attrs["email"])
        try:
            password_validation.validate_password(attrs["password"], user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": exc.messages}) from exc
        return attrs

    def create(self, validated_data):
        try:
            with transaction.atomic():
                return User.objects.create_user(**validated_data)
        except IntegrityError as exc:
            diagnostic = getattr(exc.__cause__, "diag", None)
            constraint = getattr(diagnostic, "constraint_name", None)
            errors = {
                "accounts_user_username_key": ("username", "An account already uses this username."),
                "accounts_user_unique_email": ("email", "An account already uses this email address."),
            }
            if constraint not in errors:
                raise
            field, message = errors[constraint]
            raise serializers.ValidationError({field: message}) from exc


class LoginSerializer(serializers.Serializer):
    username = UsernameField(max_length=150)
    password = serializers.CharField(trim_whitespace=False, write_only=True)


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)


class CsrfSerializer(serializers.Serializer):
    csrfToken = serializers.CharField()


class DetailSerializer(serializers.Serializer):
    detail = serializers.CharField()
