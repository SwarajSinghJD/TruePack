from datetime import timedelta
from math import ceil
from urllib.parse import quote
from uuid import uuid4

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core import signing
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import Throttled, ValidationError

from .models import EmailVerification


SALT = "petstop.reputation.email.v1"
MAX_AGE = timedelta(hours=24)
RESEND_DELAY = timedelta(minutes=1)


def locked_account(user):
    return get_user_model().objects.select_for_update().get(pk=user.pk)


def has_verified_email(user):
    proof = EmailVerification.objects.filter(user=user).first()
    return bool(proof and proof.matches(user))


def require_verified_email(user):
    if not has_verified_email(user):
        raise ValidationError("Verify your account email before continuing.")


@transaction.atomic
def send_challenge(request):
    user = locked_account(request.user)
    if not user.email:
        raise ValidationError("Your account needs an email address.")
    proof, _ = EmailVerification.objects.get_or_create(user=user, defaults={"email": user.email})
    if proof.matches(user):
        return False
    now = timezone.now()
    if proof.sent_at and now < proof.sent_at + RESEND_DELAY:
        raise Throttled(wait=ceil((proof.sent_at + RESEND_DELAY - now).total_seconds()))
    if not proof.window_started_at or now >= proof.window_started_at + MAX_AGE:
        proof.window_started_at = now
        proof.sent_in_window = 0
    if proof.sent_in_window >= 5:
        raise Throttled(wait=ceil((proof.window_started_at + MAX_AGE - now).total_seconds()))
    proof.email = user.email
    proof.verified_at = None
    proof.nonce = uuid4()
    proof.sent_at = now
    proof.sent_in_window += 1
    proof.save()
    token = signing.dumps({"user": user.pk, "nonce": str(proof.nonce)}, salt=SALT)
    link = request.build_absolute_uri("/verify-email") + "#token=" + quote(token, safe="")
    send_mail(
        "Verify your TruePack email",
        f"Open this link in the browser where you are signed in to TruePack. It expires in 24 hours.\n\n{link}",
        settings.DEFAULT_FROM_EMAIL, [user.email],
    )
    return True


@transaction.atomic
def confirm_challenge(user, token):
    user = locked_account(user)
    error = ValidationError("This verification link is invalid, expired, or belongs to another account.")
    try:
        payload = signing.loads(token, salt=SALT, max_age=MAX_AGE)
    except signing.BadSignature as exc:
        raise error from exc
    proof = EmailVerification.objects.filter(user=user).first()
    if (
        not isinstance(payload, dict) or payload.get("user") != user.pk or not proof
        or payload.get("nonce") != str(proof.nonce) or not proof.sent_at
        or proof.email.casefold() != user.email.casefold()
    ):
        raise error
    proof.verified_at = timezone.now()
    proof.nonce = uuid4()
    proof.save(update_fields=["verified_at", "nonce"])
