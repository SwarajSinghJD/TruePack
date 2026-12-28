from django.urls import reverse
from django.utils import timezone
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from .models import (
    ContentStatus, PrivateDocument, RatingCriterion, Review, ReviewComponent, ReviewReport,
    ReviewResponse, VerificationKind, VerificationRequest, VerificationStatus,
)


class AccountTrustSerializer(serializers.Serializer):
    email = serializers.EmailField(allow_blank=True)
    email_verified = serializers.BooleanField()
    identity_verified = serializers.BooleanField()


class EmailChallengeResult(serializers.Serializer):
    sent = serializers.BooleanField()


class EmailProofInput(serializers.Serializer):
    token = serializers.CharField(max_length=500)


class CriterionSerializer(serializers.ModelSerializer):
    class Meta:
        model = RatingCriterion
        fields = ["id", "name", "slug"]


class RatingBucket(serializers.Serializer):
    rating = serializers.IntegerField()
    count = serializers.IntegerField()


class CriterionAverage(serializers.Serializer):
    criterion_id = serializers.IntegerField()
    name = serializers.CharField()
    average = serializers.FloatField()
    count = serializers.IntegerField()


class RatingDetailSerializer(serializers.Serializer):
    average_rating = serializers.FloatField(allow_null=True)
    review_count = serializers.IntegerField()
    latest_review_at = serializers.DateTimeField(allow_null=True)
    distribution = RatingBucket(many=True)
    components = CriterionAverage(many=True)
    criteria = CriterionSerializer(many=True)


class ComponentScoreInput(serializers.Serializer):
    criterion_id = serializers.IntegerField(min_value=1)
    rating = serializers.IntegerField(min_value=1, max_value=5)


class ReviewInput(serializers.Serializer):
    rating = serializers.IntegerField(min_value=1, max_value=5)
    body = serializers.CharField(min_length=30, max_length=3500)
    experienced_on = serializers.DateField()
    components = ComponentScoreInput(many=True, max_length=12, required=False)
    inquiry_id = serializers.IntegerField(min_value=1, required=False, allow_null=True)
    incentive_disclosed = serializers.BooleanField(required=True)

    def validate_experienced_on(self, date):
        if date > timezone.localdate():
            raise serializers.ValidationError("Choose a date on or before today.")
        return date


class ComponentSerializer(serializers.ModelSerializer):
    criterion = CriterionSerializer()

    class Meta:
        model = ReviewComponent
        fields = ["criterion", "rating"]


class ResponseSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReviewResponse
        fields = ["body", "status", "submitted_at", "published_at"]


class PublicReviewSerializer(serializers.ModelSerializer):
    author_name = serializers.SerializerMethodField()
    components = ComponentSerializer(many=True)
    response = serializers.SerializerMethodField()

    class Meta:
        model = Review
        fields = [
            "id", "author_name", "rating", "body", "experienced_on", "submitted_at", "provenance", "components", "response",
        ]

    def get_author_name(self, review) -> str:
        return "TruePack member"

    @extend_schema_field(ResponseSerializer(allow_null=True))
    def get_response(self, review):
        reply = getattr(review, "business_response", None)
        if reply and reply.status == ContentStatus.PUBLISHED:
            return ResponseSerializer(reply).data
        return None


class BusinessReviewSerializer(PublicReviewSerializer):
    @extend_schema_field(ResponseSerializer(allow_null=True))
    def get_response(self, review):
        reply = getattr(review, "business_response", None)
        return ResponseSerializer(reply).data if reply else None


class DocumentSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()

    class Meta:
        model = PrivateDocument
        fields = ["id", "url", "created_at"]

    def get_url(self, document) -> str:
        return reverse("reputation-document", args=[document.pk])


class OwnReviewSerializer(serializers.ModelSerializer):
    provider_name = serializers.CharField(source="provider.name")
    documents = DocumentSerializer(many=True)

    class Meta:
        model = Review
        fields = [
            "id", "provider_id", "provider_name", "status", "rating", "body", "provenance", "incentive_disclosed",
            "submitted_at", "documents",
        ]


class ExchangeSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    subject = serializers.CharField()


class EligibilitySerializer(serializers.Serializer):
    eligible = serializers.BooleanField()
    reason = serializers.CharField(allow_blank=True)
    inquiries = ExchangeSerializer(many=True)


class ResponseInput(serializers.Serializer):
    body = serializers.CharField(min_length=10, max_length=2000)


class ReportInput(serializers.Serializer):
    reason = serializers.ChoiceField(choices=ReviewReport.Reason.choices)
    details = serializers.CharField(max_length=1500, required=False, allow_blank=True)


class DocumentInput(serializers.Serializer):
    document = serializers.FileField()


class VerificationInput(serializers.Serializer):
    kind = serializers.ChoiceField(choices=VerificationKind.choices)
    note = serializers.CharField(max_length=1500, required=False, allow_blank=True, default="")
    documents = serializers.ListField(child=serializers.FileField(), min_length=1, max_length=4)


class VerificationSerializer(serializers.ModelSerializer):
    documents = serializers.SerializerMethodField()
    active = serializers.SerializerMethodField()
    decision_reason = serializers.SerializerMethodField()

    class Meta:
        model = VerificationRequest
        fields = ["id", "kind", "status", "active", "created_at", "expires_on", "decision_reason", "documents"]

    @extend_schema_field(DocumentSerializer(many=True))
    def get_documents(self, case):
        if case.submitted_by_id != self.context["request"].user.pk:
            return []
        return DocumentSerializer(case.documents.all(), many=True).data

    def get_active(self, case) -> bool:
        return bool(case.status == VerificationStatus.APPROVED and case.expires_on and case.expires_on >= timezone.localdate())

    def get_decision_reason(self, case) -> str:
        return case.decision_reason if case.submitted_by_id == self.context["request"].user.pk else ""
