from django.http import Http404, HttpResponse
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from drf_spectacular.utils import OpenApiTypes, extend_schema
from rest_framework import generics, serializers, status
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from discovery.models import ProviderProfile
from discovery.queries import DiscoveryPagination, member_organizations, visible_providers

from .email import confirm_challenge, has_verified_email, send_challenge
from .models import (
    ContentStatus, PrivateDocument, PrivateEvidenceAccess, RatingCriterion, Review, VerificationKind,
    VerificationRequest,
)
from .queries import active_verifications, published_reviews, rating_detail
from .serializers import (
    AccountTrustSerializer, BusinessReviewSerializer, DocumentInput, DocumentSerializer,
    EligibilitySerializer, EmailChallengeResult, EmailProofInput, OwnReviewSerializer, PublicReviewSerializer,
    RatingDetailSerializer, ReportInput, ResponseInput, ResponseSerializer, ReviewInput,
    VerificationInput, VerificationSerializer,
)
from .services import (
    attach_review_evidence, platform_exchanges, request_verification, submit_report, submit_response, submit_review,
)


def review_cards(queryset):
    return queryset.select_related("business_response").prefetch_related("components__criterion").order_by(
        "-submitted_at", "-pk",
    )


@method_decorator(never_cache, name="dispatch")
class AccountTrustView(APIView):
    @extend_schema(responses=AccountTrustSerializer)
    def get(self, request):
        user = request.user
        identity = active_verifications().filter(
            kind=VerificationKind.IDENTITY, submitted_by=user, provider__isnull=True,
        ).exists()
        return Response({"email": user.email, "email_verified": has_verified_email(user), "identity_verified": identity})


@method_decorator(never_cache, name="dispatch")
class EmailChallengeView(APIView):
    @extend_schema(request=None, responses=EmailChallengeResult)
    def post(self, request):
        return Response({"sent": send_challenge(request)})


@method_decorator(never_cache, name="dispatch")
class EmailProofView(APIView):
    @extend_schema(request=EmailProofInput, responses={204: None})
    def post(self, request):
        form = EmailProofInput(data=request.data)
        form.is_valid(raise_exception=True)
        confirm_challenge(request.user, form.validated_data["token"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class RatingDetailView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(responses=RatingDetailSerializer)
    def get(self, request, provider_id: int):
        profile = generics.get_object_or_404(visible_providers(), pk=provider_id)
        summary = rating_detail(profile)
        summary["criteria"] = RatingCriterion.objects.filter(category=profile.category, is_active=True)
        return Response(RatingDetailSerializer(summary).data)


class PublicReviewList(generics.ListAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    pagination_class = DiscoveryPagination
    serializer_class = PublicReviewSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Review.objects.none()
        profile = generics.get_object_or_404(visible_providers(), pk=self.kwargs["provider_id"])
        return review_cards(published_reviews(profile))


@method_decorator(never_cache, name="dispatch")
class EligibilityView(APIView):
    @extend_schema(responses=EligibilitySerializer)
    def get(self, request, provider_id: int):
        profile = generics.get_object_or_404(visible_providers(), pk=provider_id)
        user = request.user
        reason = ""
        if not has_verified_email(user):
            reason = "Verify your account email before reviewing a provider."
        elif member_organizations(user).filter(organization_id=profile.organization_id).exists():
            reason = "Members cannot review their own business."
        elif profile.reviews.filter(author=user).exists():
            reason = "You already reviewed this provider."
        inquiries = platform_exchanges(user, profile).order_by("-updated_at")[:30] if not reason else []
        return Response(EligibilitySerializer({"eligible": not reason, "reason": reason, "inquiries": inquiries}).data)


class ReviewSubmitView(APIView):
    @extend_schema(request=ReviewInput, responses={201: OwnReviewSerializer})
    def post(self, request, provider_id: int):
        form = ReviewInput(data=request.data)
        form.is_valid(raise_exception=True)
        review = submit_review(request.user, provider_id, form.validated_data)
        return Response(OwnReviewSerializer(review).data, status=status.HTTP_201_CREATED)


@method_decorator(never_cache, name="dispatch")
class OwnReviewList(generics.ListAPIView):
    pagination_class = DiscoveryPagination
    serializer_class = OwnReviewSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Review.objects.none()
        return Review.objects.filter(author=self.request.user).select_related("provider").prefetch_related(
            "documents",
        ).order_by("-submitted_at", "-pk")


class ReviewEvidenceView(APIView):
    parser_classes = [MultiPartParser]

    @extend_schema(request=DocumentInput, responses={201: DocumentSerializer})
    def post(self, request, review_id: int):
        generics.get_object_or_404(Review, pk=review_id, author=request.user)
        form = DocumentInput(data=request.data)
        form.is_valid(raise_exception=True)
        document = attach_review_evidence(request.user, review_id, form.validated_data["document"])
        return Response(DocumentSerializer(document).data, status=status.HTTP_201_CREATED)


class ReportView(APIView):
    @extend_schema(request=ReportInput, responses={204: None})
    def post(self, request, review_id: int):
        form = ReportInput(data=request.data)
        form.is_valid(raise_exception=True)
        submit_report(request.user, review_id, form.validated_data)
        return Response(status=status.HTTP_204_NO_CONTENT)


@method_decorator(never_cache, name="dispatch")
class BusinessReviewList(generics.ListAPIView):
    pagination_class = DiscoveryPagination
    serializer_class = BusinessReviewSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Review.objects.none()
        profile = generics.get_object_or_404(
            ProviderProfile.objects.filter(organization_id__in=member_organizations(self.request.user)),
            pk=self.kwargs["provider_id"],
        )
        return review_cards(published_reviews(profile))


class ResponseView(APIView):
    @extend_schema(request=ResponseInput, responses=ResponseSerializer)
    def post(self, request, review_id: int):
        form = ResponseInput(data=request.data)
        form.is_valid(raise_exception=True)
        reply = submit_response(request.user, review_id, form.validated_data["body"])
        return Response(ResponseSerializer(reply).data)


@method_decorator(never_cache, name="dispatch")
class VerificationView(generics.ListAPIView):
    parser_classes = [MultiPartParser]
    pagination_class = DiscoveryPagination
    serializer_class = VerificationSerializer

    def provider_id(self):
        return self.kwargs.get("provider_id")

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return VerificationRequest.objects.none()
        user = self.request.user
        provider_id = self.provider_id()
        if provider_id is None:
            queryset = VerificationRequest.objects.filter(provider__isnull=True, submitted_by=user)
        else:
            provider = generics.get_object_or_404(
                ProviderProfile.objects.filter(organization_id__in=member_organizations(user)), pk=provider_id,
            )
            queryset = VerificationRequest.objects.filter(provider=provider)
        return queryset.prefetch_related("documents").order_by("-created_at", "-pk")

    @extend_schema(request=VerificationInput, responses={201: VerificationSerializer})
    def post(self, request, provider_id=None):
        if provider_id is not None:
            generics.get_object_or_404(
                ProviderProfile.objects.filter(organization_id__in=member_organizations(request.user)), pk=provider_id,
            )
        form = VerificationInput(data={
            "kind": request.data.get("kind"),
            "note": request.data.get("note", ""),
            "documents": request.FILES.getlist("documents"),
        })
        form.is_valid(raise_exception=True)
        data = form.validated_data
        if (provider_id is None) != (data["kind"] == VerificationKind.IDENTITY):
            raise serializers.ValidationError("Use the identity form for yourself or a business verification form for a provider.")
        case = request_verification(request.user, provider_id, data["kind"], data["note"], data["documents"])
        return Response(self.get_serializer(case).data, status=status.HTTP_201_CREATED)


@method_decorator(never_cache, name="dispatch")
class PrivateDocumentView(APIView):
    @extend_schema(responses={(200, "application/octet-stream"): OpenApiTypes.BINARY})
    def get(self, request, pk: int):
        document = generics.get_object_or_404(
            PrivateDocument.objects.select_related("review", "verification"), pk=pk,
        )
        owner_id = document.review.author_id if document.review_id else document.verification.submitted_by_id
        permission = "reputation.change_review" if document.review_id else "reputation.change_verificationrequest"
        if request.user.pk != owner_id and not (request.user.is_staff and request.user.has_perm(permission)):
            raise Http404
        try:
            with document.file.open("rb") as evidence:
                response = HttpResponse(evidence.read(), content_type="application/octet-stream")
        except FileNotFoundError as exc:
            raise Http404 from exc
        PrivateEvidenceAccess.objects.create(
            document_id=document.pk, actor=request.user, staff_access=request.user.pk != owner_id,
        )
        response["Content-Disposition"] = f'attachment; filename="truepack-evidence-{document.pk}.webp"'
        response["X-Content-Type-Options"] = "nosniff"
        return response
