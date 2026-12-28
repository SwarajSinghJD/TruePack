from django.contrib.postgres.search import SearchQuery, SearchRank
from django.db import transaction
from django.db.models.functions import Lower
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from drf_spectacular.utils import extend_schema
from rest_framework import generics, serializers, status
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ReadOnlyModelViewSet
from monetization.events import record_event
from monetization.models import AnalyticsEvent
from reputation.queries import organic_order

from .models import AdoptionListing, Breed, City, Listing, Locality, ProviderCategory, SavedProvider, provider_search_vector
from .queries import (
    DiscoveryPagination, breeder_discovery_enabled, published_listings, published_providers, visible_providers,
    with_breed,
)
from .serializers import CatalogSerializer, ListingSerializer, ProviderSerializer


class ProviderFilters(serializers.Serializer):
    q = serializers.CharField(max_length=120, allow_blank=True, required=False)
    category = serializers.SlugField(required=False)
    city = serializers.SlugField(required=False)
    locality = serializers.SlugField(required=False)
    breed = serializers.SlugField(required=False)
    min_rating = serializers.DecimalField(max_digits=2, decimal_places=1, min_value=1, max_value=5, required=False)
    verified_business = serializers.BooleanField(required=False)
    sort = serializers.ChoiceField(choices=["relevance", "top_rated", "most_reviewed", "newest", "name"], required=False)


def filter_providers(queryset, values):
    for param, field in (
        ("category", "category__slug"), ("city", "locality__city__slug"), ("locality", "locality__slug"),
    ):
        if param in values:
            queryset = queryset.filter(**{field: values[param]})
    if values.get("breed"):
        queryset = with_breed(queryset, values["breed"])
    if "min_rating" in values:
        queryset = queryset.filter(average_rating__gte=values["min_rating"])
    if values.get("verified_business"):
        queryset = queryset.filter(business_verified=True)
    if values.get("q"):
        vector = provider_search_vector()
        search = SearchQuery(values["q"], config="simple", search_type="websearch")
        queryset = queryset.alias(search=vector, rank=SearchRank(vector, search)).filter(search=search)
    return queryset


def order_providers(queryset, values):
    sort = values.get("sort", "relevance")
    if values.get("q") and sort == "relevance":
        return queryset.order_by("-rank", "pk")
    if sort == "name":
        return queryset.order_by(Lower("name"), "pk")
    if sort == "top_rated":
        return organic_order(queryset)
    if sort == "most_reviewed":
        return queryset.order_by("-review_count", "pk")
    return queryset.order_by("-created_at", "pk")


class AdoptionFilters(serializers.Serializer):
    city = serializers.SlugField(required=False)
    locality = serializers.SlugField(required=False)
    breed = serializers.SlugField(required=False)
    availability = serializers.ChoiceField(
        choices=AdoptionListing.Availability.choices, default=AdoptionListing.Availability.AVAILABLE,
    )


class CompareFilters(serializers.Serializer):
    ids = serializers.CharField(max_length=80)

    def validate_ids(self, value):
        parts = value.split(",")
        if not 2 <= len(parts) <= 4 or any(
            not part.isascii() or not part.isdecimal() or len(part) > 18 or int(part) < 1 for part in parts
        ):
            raise serializers.ValidationError("Supply two to four distinct provider IDs.")
        ids = list(map(int, parts))
        if len(set(ids)) != len(ids):
            raise serializers.ValidationError("Supply two to four distinct provider IDs.")
        return ids


class CatalogView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(responses=CatalogSerializer)
    def get(self, request):
        catalog = {
            "categories": ProviderCategory.objects.all(),
            "cities": City.objects.all(),
            "localities": Locality.objects.select_related("city"),
            "breeds": Breed.objects.all(),
            "breeder_discovery_enabled": breeder_discovery_enabled(),
        }
        return Response(CatalogSerializer(catalog).data)


class ProviderViewSet(ReadOnlyModelViewSet):
    permission_classes = [AllowAny]
    authentication_classes = []
    serializer_class = ProviderSerializer
    pagination_class = DiscoveryPagination
    lookup_value_regex = "[0-9]+"

    def get_queryset(self):
        queryset = published_providers()
        if self.action != "list":
            return queryset
        values = self.list_filters()
        return order_providers(filter_providers(queryset, values), values)

    def list_filters(self):
        filters = ProviderFilters(data=self.request.query_params)
        filters.is_valid(raise_exception=True)
        return filters.validated_data

    @extend_schema(parameters=[ProviderFilters])
    def list(self, request, *args, **kwargs):
        values = self.list_filters()
        if "min_rating" in values or values.get("sort") in {"top_rated", "most_reviewed"}:
            return super().list(request, *args, **kwargs)
        matching = order_providers(filter_providers(visible_providers(), values), values)
        ids = self.paginate_queryset(matching.values_list("pk", flat=True))
        cards = {profile.pk: profile for profile in published_providers().filter(pk__in=ids)}
        results = [cards[pk] for pk in ids if pk in cards]
        return self.get_paginated_response(self.get_serializer(results, many=True).data)

    @extend_schema(parameters=[CompareFilters], responses=ProviderSerializer(many=True), filters=False)
    @action(detail=False, pagination_class=None)
    def compare(self, request):
        filters = CompareFilters(data=request.query_params)
        filters.is_valid(raise_exception=True)
        ids = filters.validated_data["ids"]
        profiles = {profile.pk: profile for profile in self.get_queryset().filter(pk__in=ids)}
        if len(profiles) != len(ids):
            return Response({"detail": "A selected provider is unavailable."}, status=status.HTTP_404_NOT_FOUND)
        return Response(self.get_serializer([profiles[pk] for pk in ids], many=True).data)

    @extend_schema(responses=ListingSerializer(many=True))
    @action(detail=True)
    def listings(self, request, pk=None):
        profile = self.get_object()
        listings = published_listings().filter(provider=profile).order_by("-created_at", "pk")
        page = self.paginate_queryset(listings)
        return self.get_paginated_response(ListingSerializer(page, many=True).data)


class PublicListingDetail(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    serializer_class = ListingSerializer

    def get_queryset(self):
        return published_listings()


class AdoptionList(generics.ListAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    serializer_class = ListingSerializer
    pagination_class = DiscoveryPagination

    @extend_schema(parameters=[AdoptionFilters])
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        filters = AdoptionFilters(data=self.request.query_params)
        filters.is_valid(raise_exception=True)
        values = filters.validated_data
        queryset = published_listings().filter(kind=Listing.Kind.ADOPTION, adoption__availability=values["availability"])
        for param, field in (
            ("city", "provider__locality__city__slug"), ("locality", "provider__locality__slug"),
            ("breed", "adoption__breed__slug"),
        ):
            if param in values:
                queryset = queryset.filter(**{field: values[param]})
        return queryset.order_by("-created_at", "pk")


@method_decorator(never_cache, name="dispatch")
class SavedList(generics.ListAPIView):
    serializer_class = ProviderSerializer
    pagination_class = DiscoveryPagination

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return published_providers().none()
        return published_providers().filter(saves__consumer=self.request.user).order_by("-saves__created_at", "pk")


@method_decorator(never_cache, name="dispatch")
class SavedState(APIView):
    class State(serializers.Serializer):
        saved = serializers.BooleanField()

    @extend_schema(responses=State)
    def get(self, request, pk):
        saved = SavedProvider.objects.filter(consumer=request.user, provider_id=pk).exists()
        return Response({"saved": saved}, headers={"Cache-Control": "private, no-store"})

    @extend_schema(request=None, responses=State)
    @transaction.atomic
    def put(self, request, pk):
        profile = generics.get_object_or_404(published_providers(), pk=pk)
        saved, created = SavedProvider.objects.get_or_create(consumer=request.user, provider=profile)
        if created:
            record_event(AnalyticsEvent.Kind.SAVE, user=request.user, provider_id=pk, identity=saved.pk)
        return Response({"saved": True})

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        SavedProvider.objects.filter(consumer=request.user, provider_id=pk).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
