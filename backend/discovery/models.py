from django.conf import settings
from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVector
from django.db import models


class NamedReference(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=100, unique=True)

    class Meta:
        abstract = True
        ordering = ["name"]

    def __str__(self):
        return self.name


class ProviderCategory(NamedReference):
    pass


class City(NamedReference):
    region = models.CharField(max_length=100)


class Locality(NamedReference):
    slug = models.SlugField(max_length=100)
    city = models.ForeignKey(City, on_delete=models.PROTECT, related_name="localities")

    class Meta(NamedReference.Meta):
        constraints = [models.UniqueConstraint(fields=["city", "slug"], name="locality_city_slug_unique")]


class Species(models.TextChoices):
    DOG = "dog", "Dog"
    CAT = "cat", "Cat"
    OTHER = "other", "Other"


class Breed(NamedReference):
    species = models.CharField(max_length=12, choices=Species.choices)


class Organization(models.Model):
    name = models.CharField(max_length=150)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class OrganizationMembership(models.Model):
    class Role(models.TextChoices):
        OWNER = "owner", "Owner"
        MANAGER = "manager", "Manager"

    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="organization_memberships")
    role = models.CharField(max_length=12, choices=Role.choices)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["organization", "user"], name="organization_user_unique"),
            models.CheckConstraint(condition=models.Q(role__in=["owner", "manager"]), name="membership_valid_role"),
        ]


class PublicationStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    PENDING = "pending", "Pending"
    APPROVED = "approved", "Approved"
    REJECTED = "rejected", "Rejected"
    SUSPENDED = "suspended", "Suspended"


class Publication(models.Model):
    status = models.CharField(max_length=12, choices=PublicationStatus.choices, default=PublicationStatus.DRAFT)
    review_note = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


ADOPTION_CATEGORIES = ("shelters", "adoption-centres", "welfare")


def provider_search_vector():
    return SearchVector("name", "description", config="simple")


class ProviderProfile(Publication):
    organization = models.OneToOneField(Organization, on_delete=models.CASCADE, related_name="provider")
    category = models.ForeignKey(ProviderCategory, on_delete=models.PROTECT, related_name="providers")
    locality = models.ForeignKey(Locality, on_delete=models.PROTECT, related_name="providers")
    name = models.CharField(max_length=150)
    description = models.TextField()
    contact_email = models.EmailField(blank=True)
    contact_phone = models.CharField(max_length=30, blank=True)
    website = models.URLField(blank=True)
    address = models.CharField(max_length=250, blank=True)
    experience_years = models.PositiveSmallIntegerField(null=True, blank=True)
    breeding_practices = models.TextField(blank=True)
    health_screening = models.TextField(blank=True)
    documentation = models.TextField(blank=True)
    is_demo = models.BooleanField(default=False)
    breeds = models.ManyToManyField(Breed, through="ProviderBreed", related_name="providers")

    class Meta:
        indexes = [
            GinIndex(provider_search_vector(), name="provider_search_gin"),
            models.Index(fields=["status", "category"], name="provider_status_category"),
            models.Index(fields=["status", "locality"], name="provider_status_locality"),
            models.Index(fields=["status", "-created_at", "id"], name="provider_public_order"),
        ]
        constraints = [
            models.CheckConstraint(condition=models.Q(status__in=PublicationStatus.values), name="provider_valid_status"),
            models.CheckConstraint(condition=models.Q(experience_years__lte=100), name="provider_valid_experience"),
        ]

    def __str__(self):
        return self.name


class ProviderBreed(models.Model):
    provider = models.ForeignKey(ProviderProfile, on_delete=models.CASCADE)
    breed = models.ForeignKey(Breed, on_delete=models.PROTECT)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["provider", "breed"], name="provider_breed_unique")]


class Listing(Publication):
    class Kind(models.TextChoices):
        ADOPTION = "adoption", "Adoption"
        SERVICE = "service", "Service or products"

    provider = models.ForeignKey(ProviderProfile, on_delete=models.CASCADE, related_name="listings")
    kind = models.CharField(max_length=12, choices=Kind.choices)
    title = models.CharField(max_length=150)
    description = models.TextField()

    class Meta:
        indexes = [models.Index(fields=["provider", "status", "-created_at"], name="provider_listing_queue")]
        constraints = [
            models.CheckConstraint(condition=models.Q(status__in=PublicationStatus.values), name="listing_valid_status"),
            models.CheckConstraint(condition=models.Q(kind__in=["adoption", "service"]), name="listing_valid_kind"),
        ]

    def __str__(self):
        return self.title


class AdoptionListing(models.Model):
    class Availability(models.TextChoices):
        AVAILABLE = "available", "Available"
        ON_HOLD = "on_hold", "On hold"
        ADOPTED = "adopted", "Adopted"

    class Sex(models.TextChoices):
        FEMALE = "female", "Female"
        MALE = "male", "Male"
        UNKNOWN = "unknown", "Unknown"

    listing = models.OneToOneField(Listing, on_delete=models.CASCADE, related_name="adoption")
    species = models.CharField(max_length=12, choices=Species.choices)
    breed = models.ForeignKey(Breed, null=True, blank=True, on_delete=models.PROTECT)
    age_months = models.PositiveSmallIntegerField(null=True, blank=True)
    sex = models.CharField(max_length=12, choices=Sex.choices, default=Sex.UNKNOWN)
    availability = models.CharField(max_length=12, choices=Availability.choices, default=Availability.AVAILABLE)
    care_notes = models.TextField(blank=True)


class ServiceOffering(models.Model):
    listing = models.OneToOneField(Listing, on_delete=models.CASCADE, related_name="service")
    booking_notes = models.TextField(blank=True)
    hours = models.CharField(max_length=150, blank=True)


class GalleryImage(models.Model):
    provider = models.ForeignKey(ProviderProfile, null=True, blank=True, on_delete=models.CASCADE, related_name="images")
    listing = models.ForeignKey(Listing, null=True, blank=True, on_delete=models.CASCADE, related_name="images")
    file = models.FileField(upload_to="gallery/")
    alt = models.CharField(max_length=150)

    class Meta:
        ordering = ["pk"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(provider__isnull=False, listing__isnull=True)
                | models.Q(provider__isnull=True, listing__isnull=False),
                name="gallery_exactly_one_parent",
            ),
        ]


class SavedProvider(models.Model):
    consumer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="saved_providers")
    provider = models.ForeignKey(ProviderProfile, on_delete=models.CASCADE, related_name="saves")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["consumer", "provider"], name="consumer_saved_provider_unique")]


class Inquiry(models.Model):
    class Status(models.TextChoices):
        NEW = "new", "New"
        IN_PROGRESS = "in_progress", "In progress"
        CLOSED = "closed", "Closed"

    consumer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="inquiries")
    provider = models.ForeignKey(ProviderProfile, on_delete=models.CASCADE, related_name="inquiries")
    listing = models.ForeignKey(Listing, null=True, blank=True, on_delete=models.SET_NULL, related_name="inquiries")
    subject = models.CharField(max_length=120)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.NEW)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["consumer", "-created_at"], name="consumer_inquiry_recent"),
            models.Index(fields=["provider", "status", "-updated_at"], name="provider_inquiry_queue"),
        ]


class InquiryEvent(models.Model):
    class Kind(models.TextChoices):
        MESSAGE = "message", "Message"
        STATUS = "status", "Status change"

    inquiry = models.ForeignKey(Inquiry, on_delete=models.CASCADE, related_name="events")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    kind = models.CharField(max_length=12, choices=Kind.choices)
    message = models.TextField(blank=True)
    status = models.CharField(max_length=12, choices=Inquiry.Status.choices, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["pk"]
