from uuid import uuid4

from django.conf import settings
from django.db import models

from .storage import PrivateEvidenceStorage


class PrivateEvidenceAccess(models.Model):
    document_id = models.PositiveBigIntegerField()
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    staff_access = models.BooleanField()
    accessed_at = models.DateTimeField(auto_now_add=True, db_index=True)


class EmailVerification(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reputation_email")
    email = models.EmailField()
    nonce = models.UUIDField(default=uuid4)
    sent_at = models.DateTimeField(null=True, blank=True)
    window_started_at = models.DateTimeField(null=True, blank=True)
    sent_in_window = models.PositiveSmallIntegerField(default=0)
    verified_at = models.DateTimeField(null=True, blank=True)

    def matches(self, user):
        return bool(user.email and self.verified_at and self.email.casefold() == user.email.casefold())


class RatingCriterion(models.Model):
    category = models.ForeignKey("discovery.ProviderCategory", on_delete=models.PROTECT, related_name="rating_criteria")
    slug = models.SlugField(max_length=50)
    name = models.CharField(max_length=80)
    position = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["position", "pk"]
        constraints = [models.UniqueConstraint(fields=["category", "slug"], name="criterion_category_slug_unique")]

    def __str__(self):
        return f"{self.category.name} · {self.name}"


class ContentStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    PUBLISHED = "published", "Published"
    REJECTED = "rejected", "Rejected"
    HIDDEN = "hidden", "Hidden"


class Review(models.Model):
    class Provenance(models.TextChoices):
        GENERAL = "general", "Consumer-reported experience"
        PLATFORM_EXCHANGE = "platform_exchange", "Platform exchange confirmed"
        EVIDENCE_REVIEWED = "evidence_reviewed", "Experience evidence reviewed"

    provider = models.ForeignKey("discovery.ProviderProfile", on_delete=models.PROTECT, related_name="reviews")
    category = models.ForeignKey("discovery.ProviderCategory", on_delete=models.PROTECT, related_name="reviews")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="provider_reviews")
    inquiry = models.ForeignKey("discovery.Inquiry", on_delete=models.SET_NULL, null=True, blank=True, related_name="reviews")
    rating = models.PositiveSmallIntegerField()
    body = models.TextField()
    experienced_on = models.DateField()
    incentive_disclosed = models.BooleanField(default=False)
    burst_flagged = models.BooleanField(default=False)
    provenance = models.CharField(max_length=22, choices=Provenance.choices, default=Provenance.GENERAL)
    status = models.CharField(max_length=12, choices=ContentStatus.choices, default=ContentStatus.PENDING)
    submitted_at = models.DateTimeField(auto_now_add=True)
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["provider", "author"], name="review_provider_author_unique"),
            models.CheckConstraint(condition=models.Q(rating__range=(1, 5)), name="review_rating_in_range"),
            models.CheckConstraint(condition=models.Q(status__in=ContentStatus.values), name="review_valid_status"),
            models.CheckConstraint(
                condition=~models.Q(status=ContentStatus.PUBLISHED) | models.Q(
                    incentive_disclosed=False, published_at__isnull=False,
                ), name="review_publication_requirements",
            ),
        ]
        indexes = [
            models.Index(fields=["provider", "-submitted_at"], name="review_provider_recent"),
            models.Index(fields=["author", "-submitted_at"], name="review_author_recent"),
            models.Index(fields=["provider", "-submitted_at", "id"], condition=models.Q(status=ContentStatus.PUBLISHED),
                         name="review_published_recent"),
        ]

    def __str__(self):
        return f"Review {self.pk} · {self.provider.name}"


class ReviewComponent(models.Model):
    review = models.ForeignKey(Review, on_delete=models.CASCADE, related_name="components")
    criterion = models.ForeignKey(RatingCriterion, on_delete=models.PROTECT, related_name="ratings")
    rating = models.PositiveSmallIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["review", "criterion"], name="review_component_unique"),
            models.CheckConstraint(condition=models.Q(rating__range=(1, 5)), name="review_component_in_range"),
        ]
        ordering = ["criterion__position", "pk"]


class ReviewResponse(models.Model):
    review = models.OneToOneField(Review, on_delete=models.PROTECT, related_name="business_response")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="review_responses")
    body = models.TextField()
    status = models.CharField(max_length=12, choices=ContentStatus.choices, default=ContentStatus.PENDING)
    submitted_at = models.DateTimeField(auto_now_add=True)
    published_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Response to review {self.review_id}"


class ReviewReport(models.Model):
    class Reason(models.TextChoices):
        SPAM = "spam", "Spam or suspected fake review"
        ABUSE = "abuse", "Harassment or abusive content"
        PRIVACY = "privacy", "Personal or sensitive information"
        INCENTIVE = "incentive", "Suspected paid or incentivized review"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        UPHELD = "upheld", "Upheld"
        DISMISSED = "dismissed", "Dismissed"

    review = models.ForeignKey(Review, on_delete=models.PROTECT, related_name="reports")
    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="review_reports")
    reason = models.CharField(max_length=12, choices=Reason.choices)
    details = models.TextField(blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.OPEN)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["review", "reporter"], name="review_reporter_unique")]
        indexes = [models.Index(fields=["reporter", "-created_at"], name="review_reporter_recent")]

    def __str__(self):
        return f"Report {self.pk} on review {self.review_id}"


class VerificationKind(models.TextChoices):
    IDENTITY = "identity", "Identity"
    BUSINESS = "business", "Business information"
    DOCUMENTS = "documents", "Supporting documents"
    BREEDER_COMPLIANCE = "breeder_compliance", "Breeder compliance"


class VerificationStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    APPROVED = "approved", "Approved"
    REJECTED = "rejected", "Rejected"
    REVOKED = "revoked", "Revoked"
    SUPERSEDED = "superseded", "Superseded"


class VerificationRequest(models.Model):
    submitted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="verification_requests")
    provider = models.ForeignKey("discovery.ProviderProfile", on_delete=models.PROTECT, null=True, blank=True,
                                 related_name="verification_requests")
    kind = models.CharField(max_length=20, choices=VerificationKind.choices)
    status = models.CharField(max_length=12, choices=VerificationStatus.choices, default=VerificationStatus.PENDING)
    note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_on = models.DateField(null=True, blank=True)
    decision_reason = models.CharField(max_length=600, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(kind=VerificationKind.IDENTITY, provider__isnull=True)
                | (~models.Q(kind=VerificationKind.IDENTITY) & models.Q(provider__isnull=False)),
                name="verification_scope_matches_kind",
            ),
            models.CheckConstraint(
                condition=~models.Q(status=VerificationStatus.APPROVED) | models.Q(expires_on__isnull=False),
                name="verification_approval_expires",
            ),
            models.UniqueConstraint(fields=["provider", "kind", "status"], condition=models.Q(
                provider__isnull=False, status__in=[VerificationStatus.PENDING, VerificationStatus.APPROVED],
            ), name="verification_provider_active_slot"),
            models.UniqueConstraint(fields=["submitted_by", "kind", "status"], condition=models.Q(
                provider__isnull=True, status__in=[VerificationStatus.PENDING, VerificationStatus.APPROVED],
            ), name="verification_identity_active_slot"),
        ]

    def __str__(self):
        return f"{self.get_kind_display()} request {self.pk}"


class PrivateDocument(models.Model):
    review = models.ForeignKey(Review, on_delete=models.PROTECT, null=True, blank=True, related_name="documents")
    verification = models.ForeignKey(VerificationRequest, on_delete=models.PROTECT, null=True, blank=True,
                                     related_name="documents")
    file = models.FileField(upload_to="evidence/", storage=PrivateEvidenceStorage())
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.CheckConstraint(
            condition=models.Q(review__isnull=False, verification__isnull=True)
            | models.Q(review__isnull=True, verification__isnull=False),
            name="private_document_one_parent",
        )]


class ModerationAction(models.Model):
    review = models.ForeignKey(Review, on_delete=models.PROTECT, null=True, blank=True, related_name="actions")
    response = models.ForeignKey(ReviewResponse, on_delete=models.PROTECT, null=True, blank=True, related_name="actions")
    report = models.ForeignKey(ReviewReport, on_delete=models.PROTECT, null=True, blank=True, related_name="actions")
    verification = models.ForeignKey(VerificationRequest, on_delete=models.PROTECT, null=True, blank=True,
                                     related_name="actions")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    actor_name = models.CharField(max_length=150)
    field_changed = models.CharField(max_length=20)
    previous_value = models.CharField(max_length=32, blank=True)
    new_value = models.CharField(max_length=32)
    reason = models.CharField(max_length=600)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        constraints = [models.CheckConstraint(
            condition=models.Q(review__isnull=False, response__isnull=True, report__isnull=True, verification__isnull=True)
            | models.Q(review__isnull=True, response__isnull=False, report__isnull=True, verification__isnull=True)
            | models.Q(review__isnull=True, response__isnull=True, report__isnull=False, verification__isnull=True)
            | models.Q(review__isnull=True, response__isnull=True, report__isnull=True, verification__isnull=False),
            name="moderation_action_one_target",
        )]
