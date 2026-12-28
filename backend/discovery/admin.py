from django.contrib import admin, messages
from django.db import transaction
from django.utils import timezone
from monetization.events import record_event
from monetization.models import AnalyticsEvent

from .models import (
    Breed, City, Listing, Locality, Organization, OrganizationMembership, ProviderCategory,
    ProviderProfile, PublicationStatus,
)


@admin.register(ProviderCategory, City, Breed)
class ReferenceAdmin(admin.ModelAdmin):
    search_fields = ["name", "slug"]
    prepopulated_fields = {"slug": ["name"]}


@admin.register(Locality)
class LocalityAdmin(ReferenceAdmin):
    list_display = ["name", "city"]
    list_filter = ["city"]


class MemberInline(admin.TabularInline):
    model = OrganizationMembership
    autocomplete_fields = ["user"]
    extra = 0


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    search_fields = ["name"]
    inlines = [MemberInline]


class ModerationAdmin(admin.ModelAdmin):
    list_filter = ["status"]
    actions = ["approve_pending", "reject_pending", "suspend_approved", "restore_suspended"]

    def get_readonly_fields(self, request, obj=None):
        return [field.name for field in self.model._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def changeform_view(self, request, object_id=None, form_url="", extra_context=None):
        context = {**(extra_context or {}), "show_save": False, "show_save_and_continue": False}
        return super().changeform_view(request, object_id, form_url, context)

    def transition(self, request, queryset, source, target, note=""):
        rows = queryset.filter(status=source)
        if self.model is Listing and target == PublicationStatus.APPROVED:
            rows = rows.filter(provider__status=PublicationStatus.APPROVED)
        with transaction.atomic():
            selected = list(rows.order_by("pk").select_for_update(of=("self",)))
            ids = [item.pk for item in selected]
            updated_at = timezone.now()
            count = self.model.objects.filter(pk__in=ids).update(
                status=target, review_note=note, updated_at=updated_at,
            )
            for item in selected:
                self.log_change(request, item, f"Publication changed from {source} to {target}.")
            if self.model is Listing and target == PublicationStatus.APPROVED:
                for item in selected:
                    record_event(
                        AnalyticsEvent.Kind.LISTING_APPROVED, identity=(item.pk, updated_at.isoformat()),
                        at=updated_at, provider_id=item.provider_id,
                    )
        self.message_user(request, f"Moved {count} item(s) to {target}.", messages.SUCCESS)

    @admin.action(description="Approve selected pending items", permissions=["change"])
    def approve_pending(self, request, queryset):
        self.transition(request, queryset, PublicationStatus.PENDING, PublicationStatus.APPROVED)

    @admin.action(description="Reject selected pending items", permissions=["change"])
    def reject_pending(self, request, queryset):
        self.transition(request, queryset, PublicationStatus.PENDING, PublicationStatus.REJECTED, "TruePack staff declined this submission. Review the public details before resubmitting.")

    @admin.action(description="Suspend selected approved items", permissions=["change"])
    def suspend_approved(self, request, queryset):
        self.transition(request, queryset, PublicationStatus.APPROVED, PublicationStatus.SUSPENDED, "TruePack staff suspended this item.")

    @admin.action(description="Restore selected suspended items", permissions=["change"])
    def restore_suspended(self, request, queryset):
        self.transition(request, queryset, PublicationStatus.SUSPENDED, PublicationStatus.APPROVED)


@admin.register(ProviderProfile)
class ProviderAdmin(ModerationAdmin):
    list_display = ["name", "category", "locality", "status", "is_demo", "updated_at"]
    list_filter = ["status", "category", "is_demo"]
    list_select_related = ["category", "locality"]
    search_fields = ["name", "description"]

    def get_readonly_fields(self, request, obj=None):
        return [*super().get_readonly_fields(request, obj), "specializations", "photos"]

    @admin.display(description="Breed specializations")
    def specializations(self, profile):
        return ", ".join(profile.breeds.values_list("name", flat=True))

    @admin.display(description="Submitted photos")
    def photos(self, profile):
        return photo_links(profile)


@admin.register(Listing)
class ListingAdmin(ModerationAdmin):
    list_display = ["title", "provider", "kind", "status", "updated_at"]
    list_select_related = ["provider"]
    list_filter = ["status", "kind"]
    search_fields = ["title", "provider__name"]

    def get_readonly_fields(self, request, obj=None):
        return [*super().get_readonly_fields(request, obj), "listing_details", "photos"]

    @admin.display(description="Listing details")
    def listing_details(self, listing):
        if listing.kind == Listing.Kind.ADOPTION:
            animal = listing.adoption
            return " · ".join(str(value) for value in (
                animal.get_species_display(), animal.breed or "Breed unspecified",
                animal.get_sex_display(), animal.get_availability_display(), animal.care_notes,
            ) if value)
        return " · ".join(filter(None, (listing.service.hours, listing.service.booking_notes)))

    @admin.display(description="Submitted photos")
    def photos(self, listing):
        return photo_links(listing)


def photo_links(parent):
    from django.urls import reverse
    from django.utils.html import format_html_join

    return format_html_join(" ", '<a href="{}">{}</a>', (
        (reverse("discovery-image", args=[image.pk]), image.alt) for image in parent.images.all()
    ))
