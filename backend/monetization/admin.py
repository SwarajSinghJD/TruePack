import csv

from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpResponse
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache

from .models import AnalyticsEvent, PromotionCampaign, PromotionPlacement, ProviderSubscription, SubscriptionPlan
from .reports import REPORTS, platform_report


@admin.register(PromotionCampaign)
class PromotionCampaignAdmin(admin.ModelAdmin):
    list_display = ["name", "provider", "status", "starts_at", "ends_at", "impressions_used", "impression_allocation"]
    list_filter = ["status"]
    list_select_related = ["provider"]
    search_fields = ["name", "provider__name"]

    def get_readonly_fields(self, request, obj=None):
        return ["impressions_used", "provider"] if obj else ["impressions_used"]

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        # Django wraps the POST change form in a transaction.
        return queryset.select_for_update(of=("self",)) if request.method == "POST" else queryset

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(PromotionPlacement)
class PromotionPlacementAdmin(admin.ModelAdmin):
    list_display = ["campaign", "surface", "enabled"]
    list_filter = ["surface", "enabled"]
    list_select_related = ["campaign"]
    search_fields = ["campaign__name"]

    def get_readonly_fields(self, request, obj=None):
        return ["campaign", "surface"] if obj else []

    def save_model(self, request, obj, form, change):
        if change:
            # Share the campaign lock used by engagement recording.
            PromotionCampaign.objects.select_for_update().get(pk=obj.campaign_id)
        super().save_model(request, obj, form, change)

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(SubscriptionPlan)
class SubscriptionPlanAdmin(admin.ModelAdmin):
    list_display = ["name", "monthly_price_paise", "promotion_credits", "welfare_only"]

    def get_readonly_fields(self, request, obj=None):
        if obj and obj.code == "basic":
            return [field.name for field in self.model._meta.fields]
        return ["code"] if obj else []

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ProviderSubscription)
class ProviderSubscriptionAdmin(admin.ModelAdmin):
    list_display = ["organization", "plan", "enabled", "starts_at", "ends_at", "welfare_eligibility_confirmed"]
    list_filter = ["plan", "enabled", "welfare_eligibility_confirmed"]
    list_select_related = ["organization", "plan"]
    search_fields = ["organization__name"]


def csv_cell(value):
    if isinstance(value, str) and value.lstrip(" ").startswith(("=", "+", "-", "@", "\t", "\r", "\n")):
        return f"'{value}"
    return value


@admin.register(AnalyticsEvent)
class PlatformAnalyticsAdmin(admin.ModelAdmin):
    def get_urls(self):
        return [
            path("", self.admin_site.admin_view(self.changelist_view), name="monetization_analyticsevent_changelist"),
            path("export/<slug:key>/", self.admin_site.admin_view(self.export), name="monetization_analytics_export"),
        ]

    def has_view_permission(self, request, obj=None):
        return request.user.has_perm("monetization.view_platform_analytics")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @method_decorator(never_cache)
    def changelist_view(self, request, extra_context=None):
        if not self.has_view_permission(request):
            raise PermissionDenied
        selected = request.GET.get("report", "overview")
        if selected not in REPORTS:
            raise Http404
        tables = []
        for key in ("overview", "campaigns") if selected == "overview" else (selected,):
            title = REPORTS[key][0]
            columns, rows = platform_report(key, limit=25)
            tables.append({
                "title": title, "headers": [column.replace("_", " ").capitalize() for column in columns],
                "rows": rows, "export": reverse("admin:monetization_analytics_export", args=[key]),
            })
        request.current_app = self.admin_site.name
        return TemplateResponse(request, "admin/monetization/platform.html", {
            **self.admin_site.each_context(request), "title": "Platform analytics", "tables": tables,
            "reports": [(key, report[0]) for key, report in REPORTS.items()], "selected_report": selected,
        })

    @method_decorator(never_cache)
    def export(self, request, key):
        if not self.has_view_permission(request):
            raise PermissionDenied
        if key not in REPORTS:
            raise Http404
        columns, rows = platform_report(key)
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="truepack-{key}.csv"'
        writer = csv.writer(response)
        writer.writerow(columns)
        writer.writerows([csv_cell(value) for value in row] for row in rows)
        return response
