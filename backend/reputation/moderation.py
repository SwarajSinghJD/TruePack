from datetime import timedelta

from django.core.exceptions import ValidationError
from django.utils import timezone

from discovery.queries import member_organizations

from .email import has_verified_email
from .models import ContentStatus, Review, ReviewReport, ReviewResponse, VerificationRequest, VerificationStatus
from .services import log_action


CONTENT_TRANSITIONS = {
    ContentStatus.PENDING: [ContentStatus.PUBLISHED, ContentStatus.REJECTED],
    ContentStatus.PUBLISHED: [ContentStatus.HIDDEN],
    ContentStatus.HIDDEN: [ContentStatus.PUBLISHED, ContentStatus.REJECTED],
    ContentStatus.REJECTED: [ContentStatus.PUBLISHED],
}
CONFIRM_EVIDENCE = "confirm_evidence"
REVOKE_EVIDENCE = "revoke_evidence"


def allowed_decisions(item):
    if isinstance(item, ReviewReport):
        return [(code, code.label) for code in (ReviewReport.Status.UPHELD, ReviewReport.Status.DISMISSED)] if item.status == ReviewReport.Status.OPEN else []
    if isinstance(item, VerificationRequest):
        if item.status == VerificationStatus.PENDING:
            return [(code, code.label) for code in (VerificationStatus.APPROVED, VerificationStatus.REJECTED)]
        if item.status == VerificationStatus.APPROVED:
            return [(VerificationStatus.REVOKED, "Revoke")]
        return []
    decisions = [(code, code.label) for code in CONTENT_TRANSITIONS.get(item.status, ())]
    if isinstance(item, Review):
        if item.provenance == Review.Provenance.EVIDENCE_REVIEWED:
            decisions.append((REVOKE_EVIDENCE, "Withdraw evidence label"))
        elif item.documents.exists():
            decisions.append((CONFIRM_EVIDENCE, "Confirm evidence of experience"))
    return decisions


def validate_decision(item, decision, expires_on, actor):
    if decision not in dict(allowed_decisions(item)):
        raise ValidationError("This decision is unavailable for the current case.")
    if isinstance(item, Review):
        if item.author_id == actor.pk or member_organizations(actor).filter(
            organization_id=item.provider.organization_id,
        ).exists():
            raise ValidationError("A reviewer or member of this business cannot moderate the review.")
        if decision == ContentStatus.PUBLISHED:
            if item.incentive_disclosed:
                raise ValidationError("Incentivized reviews are ineligible for publication.")
            if not item.author.is_active or not has_verified_email(item.author) or member_organizations(item.author).filter(
                organization_id=item.provider.organization_id,
            ).exists():
                raise ValidationError("The author's account or business relationship makes this review ineligible.")
    if isinstance(item, ReviewResponse) and (
        item.author_id == actor.pk or item.review.author_id == actor.pk
        or member_organizations(actor).filter(organization_id=item.review.provider.organization_id).exists()
    ):
        raise ValidationError("A participant cannot moderate this response.")
    if isinstance(item, ReviewReport) and item.reporter_id == actor.pk:
        raise ValidationError("A reporter cannot decide their own case.")
    if isinstance(item, VerificationRequest):
        if item.submitted_by_id == actor.pk or (
            item.provider_id and member_organizations(actor).filter(organization_id=item.provider.organization_id).exists()
        ):
            raise ValidationError("A requester or business member cannot decide this verification.")
        if decision == VerificationStatus.APPROVED:
            today = timezone.localdate()
            if not expires_on or not today < expires_on <= today + timedelta(days=365):
                raise ValidationError("Enter an expiry within one year and on or before the document expiry.")
            if not item.documents.exists():
                raise ValidationError("Review the supporting documents before approving.")
        elif expires_on:
            raise ValidationError("Set an expiry only when approving a verification request.")


def apply_decision(item, decision, reason, expires_on, actor):
    relation = {
        Review: "review", ReviewResponse: "response", ReviewReport: "report", VerificationRequest: "verification",
    }[type(item)]
    previous = item.status
    field = "status"
    if decision in (CONFIRM_EVIDENCE, REVOKE_EVIDENCE):
        field, previous = "provenance", item.provenance
        item.provenance = Review.Provenance.EVIDENCE_REVIEWED if decision == CONFIRM_EVIDENCE else (
            Review.Provenance.PLATFORM_EXCHANGE if item.inquiry_id else Review.Provenance.GENERAL
        )
    else:
        item.status = decision
        if isinstance(item, (Review, ReviewResponse)) and decision == ContentStatus.PUBLISHED:
            item.published_at = timezone.now()
        if isinstance(item, VerificationRequest):
            item.decision_reason = reason
            if decision == VerificationStatus.APPROVED:
                prior = VerificationRequest.objects.select_for_update().filter(
                    kind=item.kind, status=VerificationStatus.APPROVED, provider_id=item.provider_id,
                )
                if item.provider_id is None:
                    prior = prior.filter(submitted_by_id=item.submitted_by_id)
                for older in prior:
                    older.status = VerificationStatus.SUPERSEDED
                    older.save(update_fields=["status"])
                    log_action(older, relation, actor, "status", VerificationStatus.APPROVED,
                               older.status, f"Replaced by approved renewal {item.pk}.")
                item.expires_on = expires_on
    item.save()
    log_action(item, relation, actor, field, previous, getattr(item, field), reason)
