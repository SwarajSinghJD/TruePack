from datetime import timedelta
from math import ceil

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Prefetch
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from drf_spectacular.utils import extend_schema
from rest_framework import generics, mixins, serializers, status
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, Throttled
from rest_framework.response import Response
from rest_framework.viewsets import GenericViewSet
from monetization.events import record_event, telemetry_disabled
from monetization.models import AnalyticsEvent
from monetization.promotions import attribute_inquiry

from .models import AdoptionListing, Inquiry, InquiryEvent, Listing, PublicationStatus
from .queries import DiscoveryPagination, member_organizations, visible_providers
from .serializers import (
    InquiryDetailSerializer, InquiryEventInput, InquiryEventSerializer, InquiryInput, InquirySerializer,
)


STATUS_TRANSITIONS = {
    Inquiry.Status.NEW: {Inquiry.Status.IN_PROGRESS, Inquiry.Status.CLOSED},
    Inquiry.Status.IN_PROGRESS: {Inquiry.Status.CLOSED},
    Inquiry.Status.CLOSED: {Inquiry.Status.IN_PROGRESS},
}


@method_decorator(never_cache, name="dispatch")
class InquiryViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, GenericViewSet):
    serializer_class = InquirySerializer
    pagination_class = DiscoveryPagination
    lookup_value_regex = "[0-9]+"
    inbox = False

    def base_queryset(self):
        queryset = Inquiry.objects.all()
        if self.inbox:
            return queryset.filter(provider__organization_id__in=member_organizations(self.request.user))
        return queryset.filter(consumer=self.request.user)

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Inquiry.objects.none()
        queryset = self.base_queryset().select_related("provider", "listing")
        if self.action == "retrieve":
            return queryset.prefetch_related(Prefetch("events", InquiryEvent.objects.select_related("inquiry")))
        if self.inbox and "status" in self.request.query_params:
            status_filter = serializers.ChoiceField(choices=Inquiry.Status.choices)
            queryset = queryset.filter(status=status_filter.run_validation(self.request.query_params["status"]))
        return queryset.order_by("-updated_at", "pk")

    def get_serializer_class(self):
        return InquiryDetailSerializer if self.action == "retrieve" else InquirySerializer

    @extend_schema(request=InquiryInput, responses={201: InquirySerializer})
    @transaction.atomic
    def create(self, request):
        form = InquiryInput(data=request.data)
        form.is_valid(raise_exception=True)
        data = form.validated_data
        user = request.user
        # Serialize each sender's submissions so concurrent requests cannot bypass the daily cap.
        get_user_model().objects.select_for_update().get(pk=user.pk)
        profile = generics.get_object_or_404(
            visible_providers().select_for_update(of=("self",)),
            pk=data["provider_id"],
        )
        if member_organizations(user).filter(organization_id=profile.organization_id).exists():
            raise serializers.ValidationError("You cannot send an inquiry to your own business.")
        listing = None
        if data.get("listing_id"):
            listing = generics.get_object_or_404(
                Listing.objects.select_for_update(), pk=data["listing_id"], provider=profile,
                status=PublicationStatus.APPROVED,
            )
            if (
                listing.kind == Listing.Kind.ADOPTION
                and listing.adoption.availability != AdoptionListing.Availability.AVAILABLE
            ):
                raise serializers.ValidationError("This animal is currently unavailable for adoption inquiries.")
        sent = Inquiry.objects.filter(consumer=user)
        now = timezone.now()
        window = timedelta(days=1)
        recent = list(sent.filter(created_at__gt=now - window).order_by("-created_at").values_list("created_at", flat=True)[:8])
        if len(recent) == 8:
            retry_after = ceil((recent[-1] + window - now).total_seconds())
            raise Throttled(wait=retry_after, detail="You have reached the daily inquiry limit.")
        if sent.filter(provider=profile, listing=listing).exclude(status=Inquiry.Status.CLOSED).exists():
            raise serializers.ValidationError("You already have an open inquiry for this provider or listing.")
        inquiry = sent.create(consumer=user, provider=profile, listing=listing, subject=data["subject"])
        InquiryEvent.objects.create(
            inquiry=inquiry, actor=user, kind=InquiryEvent.Kind.MESSAGE, message=data["message"],
        )
        record_event(AnalyticsEvent.Kind.INQUIRY, user=user, provider_id=profile.pk, identity=inquiry.pk)
        if settings.TRUEPACK_SIMULATED_PROMOTIONS and not telemetry_disabled(request):
            attribute_inquiry(request, inquiry)
        return Response(InquirySerializer(inquiry).data, status=status.HTTP_201_CREATED)

    @extend_schema(request=InquiryEventInput, responses={201: InquiryEventSerializer})
    @action(detail=True, methods=["post"])
    @transaction.atomic
    def events(self, request, pk=None):
        inquiry = generics.get_object_or_404(self.base_queryset().select_for_update(), pk=pk)
        form = InquiryEventInput(data=request.data)
        form.is_valid(raise_exception=True)
        data = form.validated_data
        if "status" in data:
            if not self.inbox:
                raise PermissionDenied("Only the receiving business can change inquiry status.")
            if data["status"] not in STATUS_TRANSITIONS[inquiry.status]:
                raise serializers.ValidationError("This inquiry cannot move to that status.")
            inquiry.status = data["status"]
            kind = InquiryEvent.Kind.STATUS
        else:
            if inquiry.status == Inquiry.Status.CLOSED:
                raise serializers.ValidationError("This inquiry is closed.")
            if inquiry.events.filter(
                actor=request.user, created_at__gte=timezone.now() - timedelta(hours=1),
            ).count() >= 20:
                raise Throttled(wait=3600)
            kind = InquiryEvent.Kind.MESSAGE
        inquiry.save(update_fields=["status", "updated_at"])
        first_reply = self.inbox and kind == InquiryEvent.Kind.MESSAGE and not inquiry.events.filter(
            kind=InquiryEvent.Kind.MESSAGE, actor__isnull=False,
        ).exclude(actor_id=inquiry.consumer_id).exists()
        event = InquiryEvent.objects.create(inquiry=inquiry, actor=request.user, kind=kind, **data)
        if first_reply:
            record_event(
                AnalyticsEvent.Kind.ANSWER, user=request.user, provider_id=inquiry.provider_id, identity=inquiry.pk,
                at=event.created_at,
            )
        return Response(InquiryEventSerializer(event).data, status=status.HTTP_201_CREATED)


class ProviderInquiryViewSet(InquiryViewSet):
    inbox = True
    http_method_names = ["get", "head", "options", "post"]

    @extend_schema(exclude=True)
    def create(self, request):
        return Response(status=status.HTTP_405_METHOD_NOT_ALLOWED)
