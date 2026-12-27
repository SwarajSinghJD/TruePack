from django.db import transaction
from django.db.models import Exists, OuterRef
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import generics, mixins, serializers, status
from rest_framework.decorators import action
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.viewsets import GenericViewSet
from monetization.events import record_event
from monetization.models import AnalyticsEvent
from reputation.services import invalidate_provider_verifications

from .images import store_image
from .models import AdoptionListing, Listing, ProviderProfile, PublicationStatus
from .queries import DiscoveryPagination, listing_cards, member_organizations, provider_cards, visible_providers
from .serializers import (
    AvailabilityInput,
    BusinessListingSerializer,
    BusinessProviderSerializer,
    ImageSerializer,
    ListingInput,
    ProviderInput,
    UploadSerializer,
)


def owned_profiles(user):
    return ProviderProfile.objects.filter(organization_id__in=member_organizations(user))


def editable(publication):
    if publication.status in (PublicationStatus.PENDING, PublicationStatus.SUSPENDED):
        raise serializers.ValidationError("Pending or suspended content cannot be edited.")


def unpublish_edit(publication):
    if publication.status != PublicationStatus.DRAFT:
        publication.status = PublicationStatus.DRAFT
        publication.review_note = ""
        publication.save(update_fields=["status", "review_note", "updated_at"])


def submit(publication):
    if publication.status not in (PublicationStatus.DRAFT, PublicationStatus.REJECTED):
        raise serializers.ValidationError("Only drafts and rejected submissions can be submitted.")
    publication.status = PublicationStatus.PENDING
    publication.review_note = ""
    publication.save(update_fields=["status", "review_note", "updated_at"])


class ManageImages:
    @extend_schema(request=UploadSerializer, responses={201: ImageSerializer})
    @action(detail=True, methods=["post"], parser_classes=[MultiPartParser])
    @transaction.atomic
    def images(self, request, **kwargs):
        parent = self.locked_object()
        editable(parent)
        form = UploadSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        unpublish_edit(parent)
        photo = store_image(parent, self.image_parent, form.validated_data["image"], form.validated_data["alt"])
        return Response(ImageSerializer(photo).data, status=status.HTTP_201_CREATED)

    @extend_schema(responses={204: None})
    @action(detail=True, methods=["delete"], url_path=r"images/(?P<image_id>[0-9]+)")
    @transaction.atomic
    def remove_image(self, request, image_id, **kwargs):
        parent = self.locked_object()
        editable(parent)
        photo = generics.get_object_or_404(parent.images, pk=image_id)
        unpublish_edit(parent)
        photo.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


@method_decorator(never_cache, name="dispatch")
@extend_schema_view(partial_update=extend_schema(request=ProviderInput, responses=BusinessProviderSerializer))
class BusinessProviderViewSet(ManageImages, mixins.ListModelMixin, mixins.RetrieveModelMixin, GenericViewSet):
    serializer_class = BusinessProviderSerializer
    pagination_class = DiscoveryPagination
    lookup_value_regex = "[0-9]+"
    image_parent = "provider"

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return ProviderProfile.objects.none()
        return provider_cards(owned_profiles(self.request.user).annotate(
            publicly_visible=Exists(visible_providers().filter(pk=OuterRef("pk"))),
        )).order_by("-created_at", "pk")

    def locked_object(self):
        return generics.get_object_or_404(
            owned_profiles(self.request.user).select_related("category").select_for_update(of=("self",)),
            pk=self.kwargs["pk"],
        )

    @extend_schema(request=ProviderInput, responses={201: BusinessProviderSerializer})
    @transaction.atomic
    def create(self, request):
        form = ProviderInput(data=request.data, context=self.get_serializer_context())
        form.is_valid(raise_exception=True)
        provider = form.save()
        record_event(AnalyticsEvent.Kind.REGISTER, user=request.user, identity=provider.pk, provider_id=provider.pk)
        return Response(self.get_serializer(provider).data, status=status.HTTP_201_CREATED)

    @transaction.atomic
    def partial_update(self, request, pk=None):
        provider = self.locked_object()
        editable(provider)
        form = ProviderInput(provider, data=request.data, partial=True, context=self.get_serializer_context())
        form.is_valid(raise_exception=True)
        affects_verification = any(
            field in form.validated_data and form.validated_data[field] != getattr(provider, field)
            for field in ("name", "address", "category", "locality")
        )
        unpublish_edit(provider)
        provider = form.save()
        if affects_verification:
            invalidate_provider_verifications(provider, request.user)
        return Response(self.get_serializer(provider).data)

    @extend_schema(request=None, responses=BusinessProviderSerializer)
    @action(detail=True, methods=["post"])
    @transaction.atomic
    def submit(self, request, pk=None):
        provider = self.locked_object()
        if not (provider.contact_email or provider.contact_phone or provider.website):
            raise serializers.ValidationError("Add a public email, phone or website before submitting.")
        submit(provider)
        return Response(self.get_serializer(provider).data)


@method_decorator(never_cache, name="dispatch")
class BusinessListingViewSet(ManageImages, mixins.ListModelMixin, mixins.RetrieveModelMixin, GenericViewSet):
    serializer_class = BusinessListingSerializer
    pagination_class = DiscoveryPagination
    lookup_value_regex = "[0-9]+"
    image_parent = "listing"

    def provider(self, *, lock=False):
        queryset = owned_profiles(self.request.user).select_related("category")
        if lock:
            queryset = queryset.select_for_update(of=("self",))
        return generics.get_object_or_404(queryset, pk=self.kwargs["provider_id"])

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Listing.objects.none()
        return listing_cards(self.provider().listings.all()).order_by("-created_at", "pk")

    def locked_object(self):
        provider = self.provider(lock=True)
        if provider.status == PublicationStatus.SUSPENDED:
            raise serializers.ValidationError("This business is suspended.")
        return generics.get_object_or_404(provider.listings.select_for_update(), pk=self.kwargs["pk"])

    @extend_schema(request=ListingInput, responses={201: BusinessListingSerializer})
    @transaction.atomic
    def create(self, request, provider_id):
        provider = self.provider(lock=True)
        if provider.status == PublicationStatus.SUSPENDED:
            raise serializers.ValidationError("This business is suspended.")
        form = ListingInput(data=request.data, context={"provider": provider})
        form.is_valid(raise_exception=True)
        return Response(self.get_serializer(form.save(provider=provider)).data, status=status.HTTP_201_CREATED)

    @extend_schema(request=ListingInput, responses=BusinessListingSerializer)
    @transaction.atomic
    def partial_update(self, request, provider_id, pk=None):
        listing = self.locked_object()
        editable(listing)
        form = ListingInput(listing, data=request.data, partial=True, context={"provider": listing.provider})
        form.is_valid(raise_exception=True)
        unpublish_edit(listing)
        return Response(self.get_serializer(form.save()).data)

    @extend_schema(request=None, responses=BusinessListingSerializer)
    @action(detail=True, methods=["post"])
    @transaction.atomic
    def submit(self, request, provider_id, pk=None):
        listing = self.locked_object()
        if listing.provider.status != PublicationStatus.APPROVED:
            raise serializers.ValidationError("Your business profile must be approved before you submit listings.")
        submit(listing)
        return Response(self.get_serializer(listing).data)

    @extend_schema(request=AvailabilityInput, responses=BusinessListingSerializer)
    @action(detail=True, methods=["patch"])
    @transaction.atomic
    def availability(self, request, provider_id, pk=None):
        listing = self.locked_object()
        if listing.status in (PublicationStatus.PENDING, PublicationStatus.SUSPENDED):
            raise serializers.ValidationError("Pending or suspended listings cannot be changed.")
        animal = generics.get_object_or_404(AdoptionListing, listing=listing)
        form = AvailabilityInput(data=request.data)
        form.is_valid(raise_exception=True)
        animal.availability = form.validated_data["availability"]
        animal.save(update_fields=["availability"])
        listing.adoption = animal
        return Response(self.get_serializer(listing).data)
