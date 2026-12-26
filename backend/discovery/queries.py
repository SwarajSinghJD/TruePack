from django.db.models import Exists, OuterRef
from rest_framework.pagination import PageNumberPagination

from .models import Listing, OrganizationMembership, ProviderProfile, PublicationStatus


class DiscoveryPagination(PageNumberPagination):
    page_size = 12


def member_organizations(user):
    return OrganizationMembership.objects.filter(
        user=user, role__in=OrganizationMembership.Role.values,
    ).values("organization_id")


def provider_cards(queryset=None):
    if queryset is None:
        queryset = ProviderProfile.objects.all()
    return queryset.select_related("category", "locality__city").prefetch_related("breeds", "images")


def published_providers():
    return provider_cards(ProviderProfile.objects.filter(status=PublicationStatus.APPROVED))


def listing_cards(queryset=None):
    if queryset is None:
        queryset = Listing.objects.all()
    return queryset.select_related(
        "provider__locality__city", "adoption__breed", "service",
    ).prefetch_related("images")


def published_listings():
    return listing_cards(Listing.objects.filter(
        status=PublicationStatus.APPROVED, provider__status=PublicationStatus.APPROVED,
    ))


def with_breed(queryset, slug):
    return queryset.filter(Exists(
        ProviderProfile.breeds.through.objects.filter(provider_id=OuterRef("pk"), breed__slug=slug)
    ))
