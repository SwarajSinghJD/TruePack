from django.db.models import Avg, Count, Exists, ExpressionWrapper, F, FilteredRelation, FloatField, Max, OuterRef, Q, Sum, Value
from django.db.models.functions import Cast
from django.utils import timezone

from .models import ContentStatus, Review, ReviewComponent, VerificationKind, VerificationRequest, VerificationStatus


PRIOR_MEAN = 3.5
PRIOR_COUNT = 10


def active_verifications():
    return VerificationRequest.objects.filter(status=VerificationStatus.APPROVED, expires_on__gte=timezone.localdate())


def with_verification_flags(queryset):
    active = active_verifications().filter(provider_id=OuterRef("pk"))
    return queryset.annotate(
        business_verified=Exists(active.filter(kind=VerificationKind.BUSINESS)),
        documents_verified=Exists(active.filter(kind=VerificationKind.DOCUMENTS)),
        breeder_compliance_verified=Exists(active.filter(kind=VerificationKind.BREEDER_COMPLIANCE)),
    )


def with_review_stats(queryset):
    return queryset.alias(
        published_reviews=FilteredRelation("reviews", condition=Q(reviews__status=ContentStatus.PUBLISHED)),
    ).annotate(
        average_rating=Avg("published_reviews__rating"),
        review_count=Count("published_reviews"),
        latest_review_at=Max("published_reviews__submitted_at"),
    )


def organic_order(queryset):
    score = ExpressionWrapper(
        (Cast(Sum("published_reviews__rating"), FloatField())
         + Value(PRIOR_MEAN * PRIOR_COUNT))
        / (F("review_count") + Value(PRIOR_COUNT)),
        output_field=FloatField(),
    )
    return queryset.alias(organic_score=score).order_by(
        F("organic_score").desc(nulls_last=True), "-review_count", "pk",
    )


def published_reviews(provider):
    return Review.objects.filter(provider=provider, status=ContentStatus.PUBLISHED)


def rating_detail(provider):
    buckets = list(published_reviews(provider).order_by().values("rating").annotate(
        count=Count("pk"), latest=Max("submitted_at"),
    ))
    frequencies = {row["rating"]: row["count"] for row in buckets}
    total = sum(frequencies.values())
    components = ReviewComponent.objects.filter(
        review__provider=provider, review__status=ContentStatus.PUBLISHED,
        criterion__category_id=provider.category_id,
    ).order_by().values(
        "criterion_id", name=F("criterion__name"), position=F("criterion__position"),
    ).annotate(average=Avg("rating"), count=Count("pk")).order_by("position", "criterion_id")
    return {
        "average_rating": sum(score * count for score, count in frequencies.items()) / total if total else None,
        "review_count": total,
        "latest_review_at": max((row["latest"] for row in buckets), default=None),
        "distribution": [{"rating": score, "count": frequencies.get(score, 0)} for score in range(5, 0, -1)],
        "components": list(components),
    }
