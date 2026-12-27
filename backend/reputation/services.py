from datetime import timedelta
from math import ceil
from uuid import uuid4

from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, Throttled, ValidationError
from rest_framework.generics import get_object_or_404

from core.photos import normalize_photo
from discovery.models import Inquiry, InquiryEvent, ProviderProfile
from discovery.queries import member_organizations, visible_providers
from monetization.events import record_event
from monetization.models import AnalyticsEvent

from .email import locked_account, require_verified_email
from .models import (
    ContentStatus, ModerationAction, PrivateDocument, RatingCriterion, Review, ReviewComponent,
    ReviewReport, ReviewResponse, VerificationKind, VerificationRequest, VerificationStatus,
)


def rate_limit(queryset, timestamp, max_count):
    now = timezone.now()
    span = timedelta(days=1)
    recent = list(queryset.filter(**{f"{timestamp}__gt": now - span}).order_by(
        f"-{timestamp}",
    ).values_list(timestamp, flat=True)[:max_count])
    if len(recent) == max_count:
        raise Throttled(wait=ceil((recent[-1] + span - now).total_seconds()))


def platform_exchanges(user, provider):
    return Inquiry.objects.filter(
        consumer=user, provider=provider,
        pk__in=InquiryEvent.objects.filter(kind=InquiryEvent.Kind.MESSAGE, actor__isnull=False)
        .exclude(actor=user).values("inquiry_id"),
    )


@transaction.atomic
def submit_review(user, provider_id, data):
    user = locked_account(user)
    require_verified_email(user)
    profile = get_object_or_404(visible_providers().select_for_update(of=("self",)), pk=provider_id)
    if member_organizations(user).filter(organization_id=profile.organization_id).exists():
        raise PermissionDenied("Members cannot review their own business.")
    own = Review.objects.filter(author=user)
    if own.filter(provider=profile).exists():
        raise ValidationError("You already reviewed this provider.")
    rate_limit(own, "submitted_at", 3)
    scores = data.pop("components", [])
    criteria = RatingCriterion.objects.filter(category=profile.category, is_active=True).in_bulk(
        [item["criterion_id"] for item in scores],
    )
    if len(criteria) != len(scores):
        raise ValidationError({"components": "Choose distinct criteria for this provider category."})
    inquiry_id = data.pop("inquiry_id", None)
    inquiry = None
    if inquiry_id:
        inquiry = platform_exchanges(user, profile).filter(pk=inquiry_id).first()
        if not inquiry:
            raise ValidationError({"inquiry_id": "Choose one of your inquiries with a provider reply."})
    flagged = profile.reviews.filter(submitted_at__gte=timezone.now() - timedelta(days=1)).count() >= 4
    review = Review.objects.create(
        author=user, provider=profile, category=profile.category, inquiry=inquiry, burst_flagged=flagged,
        provenance=Review.Provenance.PLATFORM_EXCHANGE if inquiry else Review.Provenance.GENERAL, **data,
    )
    ReviewComponent.objects.bulk_create([
        ReviewComponent(review=review, criterion=criteria[item["criterion_id"]], rating=item["rating"]) for item in scores
    ])
    record_event(AnalyticsEvent.Kind.REVIEW, user=user, provider_id=profile.pk, identity=review.pk)
    return review


@transaction.atomic
def submit_report(user, review_id, data):
    locked_account(user)
    review = get_object_or_404(
        Review.objects.filter(status=ContentStatus.PUBLISHED, provider_id__in=visible_providers().values("pk")),
        pk=review_id,
    )
    reports = ReviewReport.objects.filter(reporter=user)
    if reports.filter(review=review).exists():
        raise ValidationError("You already reported this review.")
    rate_limit(reports, "created_at", 8)
    return reports.create(reporter=user, review=review, **data)


def log_action(target, relation, actor, changed, previous, current, reason):
    return ModerationAction.objects.create(
        **{relation: target}, actor=actor, actor_name=actor.get_username(), field_changed=changed,
        previous_value=previous, new_value=current, reason=reason,
    )


@transaction.atomic
def submit_response(user, review_id, body):
    review = get_object_or_404(
        Review.objects.select_for_update(of=("self",)).filter(
            provider__organization_id__in=member_organizations(user), status=ContentStatus.PUBLISHED,
        ), pk=review_id,
    )
    reply = ReviewResponse.objects.select_for_update().filter(review=review).first()
    if reply is None:
        return ReviewResponse.objects.create(review=review, author=user, body=body)
    if reply.status == ContentStatus.PENDING:
        raise ValidationError("Your current response is awaiting moderation.")
    previous = reply.status
    reply.status = ContentStatus.PENDING
    reply.body = body
    reply.author = user
    reply.published_at = None
    reply.save(update_fields=["status", "body", "author", "published_at"])
    log_action(reply, "response", user, "status", previous, reply.status, "Business submitted a revised response.")
    return reply


def save_document(target, relation, normalized):
    document = PrivateDocument(**{relation: target})
    document.file.save(f"{uuid4().hex}.webp", ContentFile(normalized), save=False)
    try:
        document.save()
    except Exception:
        document.file.delete(save=False)
        raise
    return document


def attach_review_evidence(user, review_id, upload):
    normalized = normalize_photo(upload, field="document", edge=2800, quality=92)
    document = None
    try:
        with transaction.atomic():
            review = get_object_or_404(Review.objects.select_for_update(), pk=review_id, author=user)
            if review.documents.count() >= 3:
                raise ValidationError("This review already has three supporting images.")
            document = save_document(review, "review", normalized)
    except Exception:
        if document:
            document.file.delete(save=False)
        raise
    return document


def request_verification(user, provider_id, kind, note, uploads):
    normalized = [normalize_photo(upload, field="documents", edge=2800, quality=92) for upload in uploads]
    documents = []
    try:
        with transaction.atomic():
            user = locked_account(user)
            require_verified_email(user)
            pending = VerificationRequest.objects.filter(status=VerificationStatus.PENDING, kind=kind)
            provider = None
            if provider_id is not None:
                provider = get_object_or_404(
                    ProviderProfile.objects.select_for_update().filter(organization_id__in=member_organizations(user)),
                    pk=provider_id,
                )
                if kind == VerificationKind.BREEDER_COMPLIANCE and provider.category.slug != "breeders":
                    raise ValidationError("Breeder compliance is available for breeder profiles.")
                if kind == VerificationKind.BREEDER_COMPLIANCE and not provider.address.strip():
                    raise ValidationError("Add the registered establishment address before requesting breeder compliance.")
                pending = pending.filter(provider=provider)
            else:
                pending = pending.filter(submitted_by=user, provider__isnull=True)
            if pending.exists():
                raise ValidationError("There is already a pending request for this verification.")
            rate_limit(VerificationRequest.objects.filter(submitted_by=user), "created_at", 5)
            case = VerificationRequest.objects.create(submitted_by=user, provider=provider, kind=kind, note=note)
            for image in normalized:
                documents.append(save_document(case, "verification", image))
    except Exception:
        for document in documents:
            document.file.delete(save=False)
        raise
    return case


def invalidate_provider_verifications(provider, actor):
    cases = VerificationRequest.objects.select_for_update().filter(
        provider=provider, status__in=[VerificationStatus.PENDING, VerificationStatus.APPROVED],
    ).order_by("pk")
    for case in cases:
        previous = case.status
        case.status = VerificationStatus.REVOKED if previous == VerificationStatus.APPROVED else VerificationStatus.REJECTED
        case.decision_reason = "The business name, category or establishment location changed. Submit updated evidence."
        case.save(update_fields=["status", "decision_reason"])
        log_action(case, "verification", actor, "status", previous, case.status, case.decision_reason)
