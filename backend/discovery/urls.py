from django.urls import include, path
from rest_framework.routers import SimpleRouter

from .business import BusinessListingViewSet, BusinessProviderViewSet
from .images import ImageView
from .inquiries import InquiryViewSet, ProviderInquiryViewSet
from .public import AdoptionList, CatalogView, ProviderViewSet, PublicListingDetail, SavedList, SavedState

router = SimpleRouter()
router.register("providers", ProviderViewSet, basename="discovery-provider")
router.register("inquiries", InquiryViewSet, basename="discovery-inquiry")
router.register("business/providers", BusinessProviderViewSet, basename="discovery-business")
router.register(r"business/providers/(?P<provider_id>[0-9]+)/listings", BusinessListingViewSet, basename="discovery-business-listing")
router.register("business/inquiries", ProviderInquiryViewSet, basename="discovery-business-inquiry")

urlpatterns = [
    path("catalog/", CatalogView.as_view(), name="discovery-catalog"),
    path("adoptions/", AdoptionList.as_view(), name="discovery-adoptions"),
    path("listings/<int:pk>/", PublicListingDetail.as_view(), name="discovery-listing"),
    path("saved/", SavedList.as_view(), name="discovery-saved"),
    path("saved/<int:pk>/", SavedState.as_view(), name="discovery-saved-state"),
    path("images/<int:pk>/", ImageView.as_view(), name="discovery-image"),
    path("", include(router.urls)),
]
