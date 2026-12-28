from django.db import transaction
from django.urls import reverse
from rest_framework import serializers

from .models import (
    ADOPTION_CATEGORIES,
    AdoptionListing,
    Breed,
    GalleryImage,
    Inquiry,
    InquiryEvent,
    Listing,
    Locality,
    Organization,
    OrganizationMembership,
    ProviderCategory,
    ProviderProfile,
    ServiceOffering,
)


class ReferenceSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    slug = serializers.SlugField()


class LocalitySerializer(ReferenceSerializer):
    city = ReferenceSerializer()


class BreedSerializer(ReferenceSerializer):
    species = serializers.ChoiceField(choices=Breed._meta.get_field("species").choices)


class CatalogSerializer(serializers.Serializer):
    categories = ReferenceSerializer(many=True)
    cities = ReferenceSerializer(many=True)
    localities = LocalitySerializer(many=True)
    breeds = BreedSerializer(many=True)
    breeder_discovery_enabled = serializers.BooleanField()


class ImageSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()

    class Meta:
        model = GalleryImage
        fields = ["id", "alt", "url"]

    def get_url(self, image) -> str:
        return reverse("discovery-image", args=[image.pk])


class UploadSerializer(serializers.Serializer):
    image = serializers.FileField()
    alt = serializers.CharField(max_length=150)


class ProviderSerializer(serializers.ModelSerializer):
    category = ReferenceSerializer()
    locality = LocalitySerializer()
    breeds = BreedSerializer(many=True)
    images = ImageSerializer(many=True)
    average_rating = serializers.FloatField(allow_null=True, read_only=True, default=None)
    review_count = serializers.IntegerField(read_only=True, default=0)
    latest_review_at = serializers.DateTimeField(allow_null=True, read_only=True, default=None)
    business_verified = serializers.BooleanField(read_only=True, default=False)
    documents_verified = serializers.BooleanField(read_only=True, default=False)
    breeder_compliance_verified = serializers.BooleanField(read_only=True, default=False)

    class Meta:
        model = ProviderProfile
        fields = [
            "id", "name", "description", "category", "locality", "breeds", "images",
            "contact_email", "contact_phone", "website", "address", "experience_years",
            "breeding_practices", "health_screening", "documentation", "is_demo",
            "average_rating", "review_count", "latest_review_at", "business_verified",
            "documents_verified", "breeder_compliance_verified",
        ]


class BusinessProviderSerializer(ProviderSerializer):
    publicly_visible = serializers.SerializerMethodField()

    class Meta(ProviderSerializer.Meta):
        fields = [*ProviderSerializer.Meta.fields, "status", "review_note", "organization_id", "publicly_visible"]

    def get_publicly_visible(self, profile) -> bool:
        from .queries import visible_providers

        if hasattr(profile, "publicly_visible"):
            return profile.publicly_visible
        return visible_providers().filter(pk=profile.pk).exists()


class ProviderInput(serializers.ModelSerializer):
    category_id = serializers.PrimaryKeyRelatedField(source="category", queryset=ProviderCategory.objects.all())
    locality_id = serializers.PrimaryKeyRelatedField(source="locality", queryset=Locality.objects.all())
    breed_ids = serializers.PrimaryKeyRelatedField(
        source="breeds", many=True, queryset=Breed.objects.all(), required=False,
    )
    description = serializers.CharField(max_length=5000)
    breeding_practices = serializers.CharField(max_length=3000, required=False, allow_blank=True)
    health_screening = serializers.CharField(max_length=3000, required=False, allow_blank=True)
    documentation = serializers.CharField(max_length=3000, required=False, allow_blank=True)
    experience_years = serializers.IntegerField(min_value=0, max_value=100, allow_null=True, required=False)
    contact_phone = serializers.RegexField(r"^\+?[0-9 ()-]{6,30}$", allow_blank=True, required=False)

    class Meta:
        model = ProviderProfile
        fields = [
            "name", "description", "category_id", "locality_id", "breed_ids", "contact_email",
            "contact_phone", "website", "address", "experience_years", "breeding_practices",
            "health_screening", "documentation",
        ]

    def validate_website(self, value):
        if value and not value.lower().startswith(("https://", "http://")):
            raise serializers.ValidationError("Use an HTTP or HTTPS website.")
        return value

    def validate(self, attrs):
        previous = self.instance
        category = attrs.get("category") or previous.category
        if (
            previous and category.slug not in ADOPTION_CATEGORIES
            and previous.listings.filter(kind=Listing.Kind.ADOPTION).exists()
        ):
            raise serializers.ValidationError({"category_id": "This profile has adoption listings."})
        if category.slug != "breeders":
            for field in ("breeding_practices", "health_screening", "documentation"):
                if attrs.get(field):
                    raise serializers.ValidationError({field: "This field is for breeder profiles."})
                attrs[field] = ""
        if "breeds" in attrs and len(attrs["breeds"]) > 30:
            raise serializers.ValidationError({"breed_ids": "Choose up to 30 breeds."})
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        user = self.context["request"].user
        breeds = validated_data.pop("breeds", [])
        organization = Organization.objects.create(name=validated_data["name"])
        OrganizationMembership.objects.create(
            organization=organization, user=user, role=OrganizationMembership.Role.OWNER,
        )
        provider = ProviderProfile.objects.create(organization=organization, **validated_data)
        provider.breeds.set(breeds)
        return provider

    @transaction.atomic
    def update(self, instance, validated_data):
        instance = super().update(instance, validated_data)
        if "name" in validated_data:
            Organization.objects.filter(pk=instance.organization_id).update(name=instance.name)
        return instance


class AdoptionSerializer(serializers.ModelSerializer):
    breed = BreedSerializer(read_only=True)
    breed_id = serializers.PrimaryKeyRelatedField(
        source="breed", queryset=Breed.objects.all(), allow_null=True, required=False, write_only=True,
    )
    age_months = serializers.IntegerField(min_value=0, max_value=600, allow_null=True, required=False)
    care_notes = serializers.CharField(max_length=3000, required=False, allow_blank=True)

    class Meta:
        model = AdoptionListing
        fields = ["species", "breed", "breed_id", "age_months", "sex", "availability", "care_notes"]


class ServiceSerializer(serializers.ModelSerializer):
    booking_notes = serializers.CharField(max_length=3000, required=False, allow_blank=True)

    class Meta:
        model = ServiceOffering
        fields = ["hours", "booking_notes"]


class ListingSerializer(serializers.ModelSerializer):
    adoption = AdoptionSerializer(read_only=True)
    service = ServiceSerializer(read_only=True)
    images = ImageSerializer(many=True)
    provider_name = serializers.CharField(source="provider.name")
    locality = LocalitySerializer(source="provider.locality")
    is_demo = serializers.BooleanField(source="provider.is_demo")

    class Meta:
        model = Listing
        fields = [
            "id", "provider_id", "provider_name", "locality", "kind", "title", "description",
            "adoption", "service", "images", "is_demo",
        ]


class BusinessListingSerializer(ListingSerializer):
    class Meta(ListingSerializer.Meta):
        fields = [*ListingSerializer.Meta.fields, "status", "review_note"]


class ListingInput(serializers.ModelSerializer):
    description = serializers.CharField(max_length=5000)
    adoption = AdoptionSerializer(required=False)
    service = ServiceSerializer(required=False)

    class Meta:
        model = Listing
        fields = ["kind", "title", "description", "adoption", "service"]

    def validate(self, attrs):
        listing = self.instance
        kind = attrs.get("kind") or listing.kind
        provider = self.context["provider"]
        if listing and kind != listing.kind:
            raise serializers.ValidationError({"kind": "The listing type cannot be changed."})
        if kind == Listing.Kind.ADOPTION:
            if provider.category.slug not in ADOPTION_CATEGORIES or "service" in attrs:
                raise serializers.ValidationError("Adoption listings require a shelter, adoption centre or welfare profile.")
            details = attrs.get("adoption", {})
            current = listing.adoption if listing else None
            species = details.get("species", current.species if current else None)
            breed = details.get("breed", current.breed if current else None)
            if species is None:
                raise serializers.ValidationError({"adoption": "Choose the animal's species."})
            if breed and breed.species != species:
                raise serializers.ValidationError({"adoption": "Choose a breed matching the animal's species."})
        elif "adoption" in attrs:
            raise serializers.ValidationError("Service listings cannot contain adoption details.")
        return attrs

    def save_details(self, listing, adoption, service):
        if listing.kind == Listing.Kind.ADOPTION:
            AdoptionListing.objects.update_or_create(listing=listing, defaults=adoption)
        else:
            ServiceOffering.objects.update_or_create(listing=listing, defaults=service)

    @transaction.atomic
    def create(self, validated_data):
        adoption = validated_data.pop("adoption", {})
        service = validated_data.pop("service", {})
        listing = Listing.objects.create(**validated_data)
        self.save_details(listing, adoption, service)
        return listing

    @transaction.atomic
    def update(self, instance, validated_data):
        adoption = validated_data.pop("adoption", {})
        service = validated_data.pop("service", {})
        listing = super().update(instance, validated_data)
        self.save_details(listing, adoption, service)
        # Reverse one-to-one relations may have been cached during validation.
        listing.refresh_from_db()
        return listing


class AvailabilityInput(serializers.Serializer):
    availability = serializers.ChoiceField(choices=AdoptionListing.Availability.choices)


class InquiryInput(serializers.Serializer):
    provider_id = serializers.IntegerField(min_value=1)
    listing_id = serializers.IntegerField(min_value=1, required=False, allow_null=True)
    subject = serializers.CharField(max_length=120)
    message = serializers.CharField(min_length=15, max_length=2000)


class InquiryEventSerializer(serializers.ModelSerializer):
    actor = serializers.SerializerMethodField()

    class Meta:
        model = InquiryEvent
        fields = ["id", "kind", "actor", "message", "status", "created_at"]

    def get_actor(self, event) -> str | None:
        if event.actor_id is None:
            return None
        return "Consumer" if event.actor_id == event.inquiry.consumer_id else "Provider team"


class InquirySerializer(serializers.ModelSerializer):
    provider_name = serializers.CharField(source="provider.name")
    listing_title = serializers.CharField(source="listing.title", allow_null=True, default=None)
    consumer_name = serializers.SerializerMethodField()

    class Meta:
        model = Inquiry
        fields = [
            "id", "provider_id", "provider_name", "listing_id", "listing_title",
            "consumer_name", "subject", "status", "created_at", "updated_at",
        ]


    def get_consumer_name(self, inquiry) -> str:
        return "TruePack member"


class InquiryDetailSerializer(InquirySerializer):
    events = InquiryEventSerializer(many=True)

    class Meta(InquirySerializer.Meta):
        fields = [*InquirySerializer.Meta.fields, "events"]


class InquiryEventInput(serializers.Serializer):
    message = serializers.CharField(max_length=2000, required=False)
    status = serializers.ChoiceField(choices=Inquiry.Status.choices, required=False)

    def validate(self, attrs):
        if len(attrs) != 1:
            raise serializers.ValidationError("Supply a message or a status change.")
        return attrs
