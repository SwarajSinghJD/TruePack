from django.urls import path

from . import views


urlpatterns = [
    path("account/", views.AccountTrustView.as_view(), name="reputation-account"),
    path("account/email/send/", views.EmailChallengeView.as_view(), name="reputation-email-send"),
    path("account/email/confirm/", views.EmailProofView.as_view(), name="reputation-email-confirm"),
    path("account/reviews/", views.OwnReviewList.as_view(), name="reputation-own-reviews"),
    path("account/verification/", views.VerificationView.as_view(), name="reputation-identity-verification"),
    path("providers/<int:provider_id>/ratings/", views.RatingDetailView.as_view(), name="reputation-ratings"),
    path("providers/<int:provider_id>/reviews/", views.PublicReviewList.as_view(), name="reputation-public-reviews"),
    path("providers/<int:provider_id>/eligibility/", views.EligibilityView.as_view(), name="reputation-eligibility"),
    path("providers/<int:provider_id>/submit/", views.ReviewSubmitView.as_view(), name="reputation-submit-review"),
    path("business/<int:provider_id>/reviews/", views.BusinessReviewList.as_view(), name="reputation-business-reviews"),
    path("business/<int:provider_id>/verification/", views.VerificationView.as_view(), name="reputation-business-verification"),
    path("reviews/<int:review_id>/evidence/", views.ReviewEvidenceView.as_view(), name="reputation-review-evidence"),
    path("reviews/<int:review_id>/report/", views.ReportView.as_view(), name="reputation-report"),
    path("reviews/<int:review_id>/response/", views.ResponseView.as_view(), name="reputation-response"),
    path("documents/<int:pk>/", views.PrivateDocumentView.as_view(), name="reputation-document"),
]
