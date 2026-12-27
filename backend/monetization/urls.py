from django.urls import path

from .views import ObservationView, PromotionEngagementView, ProviderMetricsView, SponsoredOffersView


urlpatterns = [
    path("observe/", ObservationView.as_view(), name="analytics-observe"),
    path("sponsored/", SponsoredOffersView.as_view(), name="promotion-offers"),
    path("sponsored/engagement/", PromotionEngagementView.as_view(), name="promotion-engagement"),
    path("providers/<int:pk>/metrics/", ProviderMetricsView.as_view(), name="provider-metrics"),
]
