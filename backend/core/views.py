from django.db import DatabaseError, connection
from django.http import JsonResponse
from django.views.decorators.http import require_safe
from django.views.csrf import csrf_failure as django_csrf_failure
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView


class HealthResponseSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["ok", "unavailable"])
    database = serializers.ChoiceField(choices=["ok", "unavailable"])


class HealthView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(responses={200: HealthResponseSerializer, 503: HealthResponseSerializer})
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
        except DatabaseError:
            return Response(
                {"status": "unavailable", "database": "unavailable"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
                headers={"Cache-Control": "no-store"},
            )
        return Response(
            {"status": "ok", "database": "ok"}, headers={"Cache-Control": "no-store"}
        )


def csrf_failure(request, reason=""):
    if request.path_info.startswith("/api/"):
        return JsonResponse({"detail": "CSRF verification failed."}, status=403)
    return django_csrf_failure(request, reason=reason)


@require_safe
def internal_health(request, check_database):
    ready = True
    if check_database:
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT to_regclass('core_requestbudget') IS NOT NULL "
                    "AND to_regclass('reputation_privateevidenceaccess') IS NOT NULL "
                    "AND to_regclass('truepack_platform_overview') IS NOT NULL",
                )
                ready = cursor.fetchone()[0]
        except DatabaseError:
            ready = False
    return JsonResponse(
        {"status": "ok" if ready else "unavailable"}, status=200 if ready else 503,
        headers={"Cache-Control": "no-store"},
    )
