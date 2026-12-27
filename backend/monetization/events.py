from dataclasses import dataclass
from uuid import uuid4

from django.utils import timezone
from django.utils.crypto import salted_hmac

from .models import AnalyticsEvent


def digest(namespace, value):
    return salted_hmac(f"truepack.analytics.{namespace}.v1", str(value), algorithm="sha256").hexdigest()


def account_key(user):
    return digest("account", user.pk)


def browser_key(request, *, create=False):
    marker = request.session.get("truepack_analytics")
    if marker is None and create:
        marker = uuid4().hex
        request.session["truepack_analytics"] = marker
    return digest("browser", marker) if marker else None


@dataclass(frozen=True)
class Visitor:
    actor: str
    browser: str | None
    is_account: bool


def visitor_for(request):
    browser = browser_key(request, create=True)
    if request.user.is_authenticated:
        return Visitor(account_key(request.user), browser, True)
    return Visitor(browser, browser, False)


def telemetry_disabled(request):
    return request.headers.get("Sec-GPC") == "1" or request.headers.get("DNT") == "1"


def record_event(kind, *, identity, user=None, visitor=None, at=None, **dimensions):
    actor = visitor.actor if visitor else account_key(user) if user else None
    is_account = visitor.is_account if visitor else user is not None
    AnalyticsEvent.objects.get_or_create(
        dedupe_key=digest("event", (kind.value, identity)),
        defaults={
            "kind": kind, "actor": actor, "account_actor": is_account,
            "occurred_at": at or timezone.now(), **dimensions,
        },
    )
