from django.conf import settings
from django.db.models import Exists, OuterRef, Q
from rest_framework.pagination import PageNumberPagination

from reputation.queries import with_review_stats, with_verification_flags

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


def breeder_discovery_enabled():
    return (settings.DEBUG and settings.PETSTOP_LOCAL_BREEDER_PREVIEW) or settings.PETSTOP_ENABLE_COMMERCIAL_BREEDERS


def visible_providers():
    queryset = with_verification_flags(ProviderProfile.objects.filter(status=PublicationStatus.APPROVED))
    if settings.DEBUG and settings.PETSTOP_LOCAL_BREEDER_PREVIEW:
        return queryset
    queryset = queryset.filter(is_demo=False)
    if settings.PETSTOP_ENABLE_COMMERCIAL_BREEDERS:
        return queryset.filter(
            ~Q(category__slug="breeders") | Q(business_verified=True, breeder_compliance_verified=True),
        )
    return queryset.exclude(category__slug="breeders")


def published_providers():
    return provider_cards(with_review_stats(visible_providers()))


def listing_cards(queryset=None):
    if queryset is None:
        queryset = Listing.objects.all()
    return queryset.select_related(
        "provider__locality__city", "adoption__breed", "service",
    ).prefetch_related("images")


def published_listings():
    return listing_cards(Listing.objects.filter(
        status=PublicationStatus.APPROVED, provider_id__in=visible_providers().values("pk"),
    ))


def with_breed(queryset, slug):
    return queryset.filter(Exists(
        ProviderProfile.breeds.through.objects.filter(provider_id=OuterRef("pk"), breed__slug=slug)
    ))
