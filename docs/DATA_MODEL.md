# TruePack application ER diagram

```mermaid
erDiagram
    ACCOUNT ||--o{ MEMBERSHIP : holds
    ORGANIZATION ||--o{ MEMBERSHIP : grants
    ORGANIZATION ||--o| PROVIDER : publishes
    CATEGORY ||--o{ PROVIDER : classifies
    CITY ||--o{ LOCALITY : contains
    LOCALITY ||--o{ PROVIDER : locates
    PROVIDER ||--o{ PROVIDER_BREED : lists
    BREED ||--o{ PROVIDER_BREED : identifies
    PROVIDER ||--o{ LISTING : owns
    LISTING ||--o| ADOPTION_DETAIL : describes
    LISTING ||--o| SERVICE_DETAIL : describes
    PROVIDER o|--o{ GALLERY_IMAGE : owns
    LISTING o|--o{ GALLERY_IMAGE : owns
    ACCOUNT ||--o{ SAVED_PROVIDER : saves
    PROVIDER ||--o{ SAVED_PROVIDER : appears
    ACCOUNT ||--o{ INQUIRY : submits
    PROVIDER ||--o{ INQUIRY : receives
    LISTING o|--o{ INQUIRY : concerns
    INQUIRY ||--o{ INQUIRY_EVENT : records
    ACCOUNT ||--o{ REVIEW : writes
    PROVIDER ||--o{ REVIEW : receives
    REVIEW ||--o{ REVIEW_COMPONENT : includes
    RATING_CRITERION ||--o{ REVIEW_COMPONENT : measures
    REVIEW ||--o| REVIEW_RESPONSE : receives
    REVIEW ||--o{ REVIEW_REPORT : receives
    ACCOUNT ||--o{ VERIFICATION_REQUEST : submits
    PROVIDER o|--o{ VERIFICATION_REQUEST : concerns
    REVIEW o|--o{ PRIVATE_DOCUMENT : supports
    VERIFICATION_REQUEST o|--o{ PRIVATE_DOCUMENT : supports
    ACCOUNT o|--o{ EVIDENCE_ACCESS : makes
    PROVIDER ||--o{ PROMOTION_CAMPAIGN : runs
    PROMOTION_CAMPAIGN ||--o{ PROMOTION_PLACEMENT : allocates
    PROMOTION_PLACEMENT ||--o{ PROMOTION_IMPRESSION : records
    PROMOTION_IMPRESSION ||--o| PROMOTION_CLICK : enables
    PROMOTION_CLICK ||--o| ATTRIBUTED_INQUIRY : credits
    INQUIRY ||--o| ATTRIBUTED_INQUIRY : receives
    ORGANIZATION ||--o| PROVIDER_SUBSCRIPTION : holds
    SUBSCRIPTION_PLAN ||--o{ PROVIDER_SUBSCRIPTION : defines
    PROVIDER o|--o{ ANALYTICS_EVENT : contextualizes
```

A gallery image belongs to one provider or listing. A private document belongs to a review or verification request. Evidence access records retain a document identifier rather than a foreign key so that deleting the document preserves the administrative access history. Registration, login and recovery counters record keyed network buckets, counts and expiration times.

PostgreSQL reporting views aggregate analytics events and selected business tables. Browser and operational analytics events store controlled dimensions and pseudonyms. Cross-module references use database constraints for supported foreign keys and uniqueness. See the [discovery ER detail](MODULE_2_DATA_MODEL.md), [reputation decisions](MODULE_3_REPUTATION.md) and [analytics definitions](MODULE_4_MONETIZATION_ANALYTICS.md).
