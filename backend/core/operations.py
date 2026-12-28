import json
import logging
from datetime import UTC, datetime, timedelta
from ipaddress import ip_address, ip_network
from time import perf_counter
from uuid import uuid4

from django.conf import settings
from django.db import connection
from django.http import JsonResponse
from django.urls import Resolver404, resolve
from django.utils import timezone
from django.utils.crypto import salted_hmac


logger = logging.getLogger("truepack.http")


class ProductionLogFormatter(logging.Formatter):
    def format(self, record):
        entry = {
            "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "severity": record.levelname,
            "logger": record.name,
        }
        for field in ("request_id", "method", "route", "status_code", "duration_ms"):
            value = getattr(record, field, None)
            if value is not None:
                entry[field] = value
        if record.exc_info and record.exc_info[0]:
            entry["error_type"] = record.exc_info[0].__name__
        return json.dumps(entry, separators=(",", ":"))


class RequestLogMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        start = perf_counter()
        request_id = uuid4().hex
        response = self.get_response(request)
        response["X-Request-ID"] = request_id
        if settings.TRUEPACK_STRUCTURED_REQUEST_LOGS:
            match = request.resolver_match
            logger.info("request", extra={
                "request_id": request_id,
                "method": request.method if request.method in {"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"} else "OTHER",
                "route": match.route if match else "",
                "status_code": response.status_code,
                "duration_ms": round((perf_counter() - start) * 1000, 2),
            })
        return response


def request_network(request):
    edge = request.META.get("HTTP_X_TRUEPACK_CLIENT_IP") if settings.TRUEPACK_TRUST_EDGE_IP else None
    try:
        address = ip_address(edge or request.META.get("REMOTE_ADDR", ""))
    except ValueError:
        return "unknown"
    if address.version == 6 and address.ipv4_mapped:
        address = address.ipv4_mapped
    if address.version == 6:
        return str(ip_network(f"{address}/64", strict=False))
    return str(address)


def consume_budget(scope, identity, limit, seconds):
    now = timezone.now()
    window = int(now.timestamp()) // seconds
    expires_at = datetime.fromtimestamp((window + 1) * seconds, UTC)
    key = salted_hmac("truepack.request-budget", f"{scope}:{identity}:{window}", algorithm="sha256").hexdigest()
    with connection.cursor() as cursor:
        cursor.execute(
            "INSERT INTO core_requestbudget (key, hits, expires_at) VALUES (%s, 1, %s) "
            "ON CONFLICT (key) DO UPDATE SET hits = core_requestbudget.hits + 1 "
            "WHERE core_requestbudget.hits < %s RETURNING hits",
            [key, expires_at, limit],
        )
        if cursor.fetchone():
            return None
    remaining = expires_at - now
    return max(1, int((remaining + timedelta(seconds=1)).total_seconds()))


class AccountRateLimitMiddleware:
    scopes = {
        "login": ("authentication", "login"),
        "admin:login": ("authentication", "login"),
        "register": ("registration", "register"),
        "password-reset": ("recovery", "reset"),
        "password_reset_confirm": ("recovery confirmation", "reset_confirm"),
        "reputation-email-confirm": ("email confirmation", "email_confirm"),
    }

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.method == "POST" and request.path_info.startswith((
            "/api/v1/auth/", "/admin/", "/account-recovery/", "/api/v1/reputation/account/email/",
        )):
            try:
                view_name = resolve(request.path_info).view_name
            except Resolver404:
                return self.get_response(request)
            if view_name in self.scopes:
                scope, settings_key = self.scopes[view_name]
                limit, seconds = settings.TRUEPACK_ACCOUNT_BUDGETS[settings_key]
                retry = consume_budget(scope, request_network(request), limit, seconds)
                if retry is not None:
                    return JsonResponse(
                        {"detail": "Too many attempts. Try again later."},
                        status=429, headers={"Retry-After": str(retry), "Cache-Control": "no-store"},
                    )
        return self.get_response(request)
