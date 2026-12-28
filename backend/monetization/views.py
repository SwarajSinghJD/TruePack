from django.conf import settings
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import SimpleRateThrottle
from rest_framework.views import APIView

from discovery.business import owned_profiles
from discovery.public import filter_providers
from discovery.queries import visible_providers
from reputation.queries import with_review_stats

from core.operations import request_network
from .events import digest, telemetry_disabled
from .models import PromotionPlacement
from .observations import record_observation
from .promotions import placements_for, register_engagement
from .reports import provider_metrics
from .serializers import EngagementInput, ObservationInput, OfferQuery, ProviderMetrics, SponsoredOffer


class TelemetryThrottle(SimpleRateThrottle):
    rate = "120/min"
    scope = "truepack-telemetry"

    def get_cache_key(self, request, view):
        return self.cache_format % {
            "scope": self.scope, "ident": digest("throttle", request_network(request)),
        }


@method_decorator(never_cache, name="dispatch")
@method_decorator(csrf_protect, name="dispatch")
class PublicTelemetryView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [TelemetryThrottle]


class ObservationView(PublicTelemetryView):
    @extend_schema(request=ObservationInput, responses={204: None})
    def post(self, request):
        form = ObservationInput(data=request.data)
        form.is_valid(raise_exception=True)
        if not telemetry_disabled(request):
            record_observation(request, form.validated_data)
        return Response(status=status.HTTP_204_NO_CONTENT)


class PromotionEngagementView(PublicTelemetryView):
    @extend_schema(request=EngagementInput, responses={204: None})
    def post(self, request):
        form = EngagementInput(data=request.data)
        form.is_valid(raise_exception=True)
        if settings.TRUEPACK_SIMULATED_PROMOTIONS and not telemetry_disabled(request):
            data = form.validated_data
            register_engagement(request, data["token"], click=data["action"] == "click")
        return Response(status=status.HTTP_204_NO_CONTENT)


@method_decorator(never_cache, name="dispatch")
class SponsoredOffersView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [TelemetryThrottle]

    @extend_schema(parameters=[OfferQuery], responses=SponsoredOffer(many=True))
    def get(self, request):
        if not settings.TRUEPACK_SIMULATED_PROMOTIONS:
            return Response([])
        form = OfferQuery(data=request.query_params)
        form.is_valid(raise_exception=True)
        values = form.validated_data
        surface = values["surface"]
        kinds = PromotionPlacement.Surface
        profiles = visible_providers()
        if surface == kinds.PROFILE:
            anchor = generics.get_object_or_404(visible_providers(), pk=values.get("profile"))
            profiles = profiles.filter(category_id=anchor.category_id, locality__city_id=anchor.locality.city_id).exclude(
                pk=anchor.pk,
            )
        elif surface != kinds.HOME:
            if surface == kinds.CATEGORY and not values.get("category"):
                return Response([])
            if surface == kinds.LOCALITY and not (values.get("city") and values.get("locality")):
                return Response([])
            if "min_rating" in values:
                profiles = with_review_stats(profiles)
            profiles = filter_providers(profiles, values)
        return Response(SponsoredOffer(placements_for(profiles, surface, request.user), many=True).data)


@method_decorator(never_cache, name="dispatch")
class ProviderMetricsView(APIView):
    @extend_schema(responses=ProviderMetrics)
    def get(self, request, pk):
        provider = generics.get_object_or_404(owned_profiles(request.user).select_related("category"), pk=pk)
        return Response(ProviderMetrics(provider_metrics(provider)).data)
