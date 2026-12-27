from django import forms
from django.contrib import admin
from django.urls import reverse
from django.utils.html import format_html, format_html_join

from .models import ModerationAction, RatingCriterion, Review, ReviewReport, ReviewResponse, VerificationRequest
from .moderation import allowed_decisions, apply_decision, validate_decision


class DecisionForm(forms.ModelForm):
    decision = forms.ChoiceField(choices=())
    decision_reason_input = forms.CharField(
        label="Decision reason", max_length=600, widget=forms.Textarea(attrs={"rows": 3}),
        help_text="Record the basis of the decision without including private document numbers.",
    )
    actor = None

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if "decision" in self.fields:
            self.fields["decision"].choices = [("", "Choose a decision"), *allowed_decisions(self.instance)]

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("decision"):
            validate_decision(self.instance, cleaned["decision"], cleaned.get("expires_on_input"), self.actor)
        return cleaned


class VerificationForm(DecisionForm):
    expires_on_input = forms.DateField(
        required=False, label="Approval expiry",
        help_text="Use the earlier of the evidence expiry and one year from today.",
        widget=forms.DateInput(attrs={"type": "date"}),
    )


class CaseAdmin(admin.ModelAdmin):
    form = DecisionForm
    list_filter = ["status"]
    extras = ()

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_readonly_fields(self, request, obj=None):
        return [field.name for field in self.model._meta.fields] + list(self.extras)

    def get_object(self, request, object_id, from_field=None):
        case = super().get_object(request, object_id, from_field)
        if case is not None and request.method == "POST":
            case = self.model.objects.select_for_update().filter(pk=case.pk).first()
        return case

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        form.actor = request.user
        return form

    def save_model(self, request, obj, form, change):
        data = form.cleaned_data
        apply_decision(obj, data["decision"], data["decision_reason_input"], data.get("expires_on_input"), request.user)

    @admin.display(description="Private evidence")
    def evidence(self, obj):
        return format_html_join(" · ", '<a href="{}">Download image {}</a>', (
            (reverse("reputation-document", args=[document.pk]), index)
            for index, document in enumerate(obj.documents.all(), 1)
        ))

    @admin.display(description="Decision history")
    def history(self, obj):
        return format_html_join("", "<p>{} · {} · {} → {} · {}</p>", (
            (event.created_at, event.actor_name, event.previous_value, event.new_value, event.reason)
            for event in obj.actions.all()
        ))


@admin.register(Review)
class ReviewAdmin(CaseAdmin):
    list_display = ["id", "provider", "author", "rating", "status", "provenance", "burst_flagged", "incentive_disclosed", "submitted_at"]
    list_select_related = ["provider", "author"]
    list_filter = ["status", "provenance", "burst_flagged", "incentive_disclosed"]
    search_fields = ["provider__name", "author__username", "body"]
    extras = ("criterion_scores", "evidence", "history")

    @admin.display(description="Criterion scores")
    def criterion_scores(self, review):
        return " · ".join(
            f"{component.criterion.name}: {component.rating}" for component in review.components.select_related("criterion")
        )


@admin.register(ReviewResponse)
class ResponseAdmin(CaseAdmin):
    list_display = ["id", "review", "author", "status", "submitted_at"]
    list_select_related = ["review__provider", "author"]
    extras = ("history",)


@admin.register(ReviewReport)
class ReportAdmin(CaseAdmin):
    list_display = ["id", "review", "reporter", "reason", "status", "created_at"]
    list_select_related = ["review__provider", "reporter"]
    list_filter = ["status", "reason"]
    extras = ("review_link", "history")

    @admin.display(description="Review")
    def review_link(self, report):
        return format_html(
            '<a href="{}">Open reported review</a>', reverse("admin:reputation_review_change", args=[report.review_id]),
        )


@admin.register(VerificationRequest)
class VerificationAdmin(CaseAdmin):
    form = VerificationForm
    list_display = ["id", "kind", "submitted_by", "provider", "status", "created_at", "expires_on"]
    list_select_related = ["provider", "submitted_by"]
    list_filter = ["kind", "status"]
    extras = ("evidence", "history")


@admin.register(ModerationAction)
class AuditAdmin(admin.ModelAdmin):
    list_display = ["id", "actor_name", "field_changed", "previous_value", "new_value", "created_at"]
    search_fields = ["actor_name", "reason"]
    readonly_fields = [field.name for field in ModerationAction._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(RatingCriterion)
class CriterionAdmin(admin.ModelAdmin):
    list_display = ["name", "category", "position", "is_active"]
    list_filter = ["category", "is_active"]
    list_select_related = ["category"]

    def get_readonly_fields(self, request, obj=None):
        return ["category", "slug", "name"] if obj else []

    def has_delete_permission(self, request, obj=None):
        return False
