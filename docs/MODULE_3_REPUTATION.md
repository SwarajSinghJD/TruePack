# Module 3 trust and reputation

```mermaid
erDiagram
    USER ||--o| EMAIL_VERIFICATION : confirms
    USER ||--o{ REVIEW : writes
    PROVIDER_PROFILE ||--o{ REVIEW : receives
    PROVIDER_CATEGORY ||--o{ REVIEW : recorded_as
    PROVIDER_CATEGORY ||--o{ RATING_CRITERION : defines
    INQUIRY o|--o{ REVIEW : supports
    REVIEW ||--o{ REVIEW_COMPONENT : contains
    RATING_CRITERION ||--o{ REVIEW_COMPONENT : scores
    REVIEW ||--o| REVIEW_RESPONSE : receives
    REVIEW ||--o{ REVIEW_REPORT : receives
    USER ||--o{ VERIFICATION_REQUEST : submits
    PROVIDER_PROFILE o|--o{ VERIFICATION_REQUEST : concerns
    REVIEW o|--o{ PRIVATE_DOCUMENT : supports
    VERIFICATION_REQUEST o|--o{ PRIVATE_DOCUMENT : supports
    REVIEW o|--o{ MODERATION_ACTION : audited
    REVIEW_RESPONSE o|--o{ MODERATION_ACTION : audited
    REVIEW_REPORT o|--o{ MODERATION_ACTION : audited
    VERIFICATION_REQUEST o|--o{ MODERATION_ACTION : audited
```

## Eligibility and provenance

A signed-in consumer must confirm control of the current account email. Email links expire after 24 hours, belong to the signed-in account, and can be used once. The email check and private identity-document checks are separate. An organization member cannot review that business. One review per consumer and provider is enforced by PostgreSQL.

An account can submit up to three reviews and eight reports in a rolling 24-hour window. Each review is moderated before publication. The fifth and later recent submissions for a provider are flagged in the review queue. Consumers explicitly disclose incentives. Incentivized submissions cannot enter published reviews or organic ratings. Report totals do not change visibility or score automatically. An authorized moderator decides the report, then separately decides whether to hide the review.

Staff assess firsthand experience, relevance, suspected coordination, conflicts of interest, harassment, private information, and incentives using the same criteria for positive and negative reviews. The Bureau of Indian Standards publishes IS 19000:2022 on the collection, moderation and publication of online consumer reviews as a reference for this workflow. [Government of India overview](https://www.pib.gov.in/PressReleasePage.aspx?PRID=1882828&lang=2&reg=3)

| Public provenance | Meaning |
| --- | --- |
| Consumer-reported experience | The author submitted a review from an email-confirmed account. |
| Platform exchange confirmed | TruePack recorded a reply to the author’s inquiry with that provider. |
| Experience evidence reviewed | Staff reviewed private supporting evidence consistent with a real experience, such as a redacted receipt or completed appointment record. |

A conversation alone does not establish that a service or purchase took place. Each review describes the consumer’s experience. Medical quality or animal welfare conclusions require an independent assessment. Providers can submit or revise a separately moderated response. Review text and ratings are read-only to the provider.

## Ratings and organic order

The displayed average is the arithmetic mean of published, non-incentivized overall scores. The distribution counts ratings from one to five. Each criterion’s denominator includes only published reviews that answered it. Criteria are category-specific and optional, and a review retains the category it used at submission. If a provider changes category, its overall review history remains and the criterion averages on the profile reflect the current category. The displayed recency comes from the latest submission among published reviews.

**Top rated** uses the weighted score `(sum_of_ratings + 10 × 3.5) / (published_count + 10)`. Treat 3.5 as a fixed baseline with the weight of ten reviews. These are explicit starting assumptions, since TruePack lacks historical ratings to estimate a prior. The prior moves a small sample toward 3.5. Its influence falls as the number of reviews grows. One five-star review scores about 3.64 for ranking, while 100 reviews with a 4.5 average score about 4.41. The profile still displays the actual 5.0 and 4.5, with their review counts. Unrated providers sort last. Review count and provider ID resolve ties. Other sort choices cover relevance, recency of provider registration, name, and published review count. Minimum-rating filters use the unrounded published average.

Scoring uses PostgreSQL annotations and the same published-review source as the displayed summaries. The module calculates counts, distributions, and confidence scores when queried, keeping hide and restore decisions immediately consistent. A short-lived cache may help heavily read public summaries when invalidated by moderation. If measured load warrants persisted rollups, use a transactional update and a rebuild command that reconciles them against published reviews. Organic order and ratings contain no payment field. Any later paid visibility belongs to a separately labelled placement system.

## Verification and audit

Identity requests are personal. Business information, supporting documents, and breeder compliance requests belong to a specific provider and are available to organization members. Staff with the matching Django change permission inspect the evidence and record an approval, rejection, or revocation reason. Approval requires a future expiry within one year and no later than the underlying evidence or certificate. Approving a renewal supersedes the earlier approval. Expiry removes the badge from public queries. A material change in business name, category, address, or locality invalidates prior verification and records the change in the audit history.

The private store accepts redacted JPEG, PNG, or WebP scans, validates and re-encodes them, and uses generated filenames. It is outside public gallery storage. The uploader and authorized staff can download the file via a session-checked action. The public API exposes applicable badge types only. Identity checks remain in the account dashboard. Verification concerns the scope of the submitted information. It is independent of consumer ratings, provenance, publication approval, and promotional status.

Each staff decision appends a timestamped action recording the actor, target, field, previous value, new value, and reason. PostgreSQL enforces one target per audit record, one score per criterion per review, and one open/approved verification slot per subject and kind. Submission and decision paths lock the applicable account, provider, or case as needed. Admin cases, audits, and proof records have no delete permission in the moderation UI.

## Local workflow and exercises

1. Run the migrations and servers from the README. Use a fictional or test provider. Sign into a separate consumer account and open **Dashboard → Trust and reviews**. Request email verification, open the console link in the same browser, and confirm.
2. Open a provider and choose **Write a review**. Submit an overall score and optional criteria. From **Trust and reviews**, check the pending state or attach redacted experience evidence. A two-way inquiry can be linked from the review form.
3. Sign into Django Admin with a different account that has reputation change permissions. Open **Reputation → Reviews**, inspect the case, and save a publication decision with a reason. Check the provider’s distribution and criterion averages. Open **Most reviewed** or **Top rated** in Discover.
4. Sign into the provider’s account. Open **Reviews and verification** from the business profile and submit a reply. Publish it from **Review responses** in Admin. From a consumer account, report the review and resolve the case separately from the review’s visibility.
5. Submit a redacted sample verification image from a consumer or business trust screen, then open the request from **Verification requests** in Admin. Check the file, enter an approval reason and expiry, and verify the badge or identity state. Open the document link from an unrelated signed-in browser and compare the response. Keep genuine personal documents out of development and browser test data.

The distribution query is a straightforward aggregation you can run in DBeaver after publishing a sample review.

```sql
SELECT provider_id, rating, COUNT(*) AS total
FROM reputation_review
WHERE status = 'published'
GROUP BY provider_id, rating
ORDER BY provider_id, rating DESC;
```

Compare it with a Django ORM query. This example groups by provider and returns a count and arithmetic mean in one SQL query.

```python
from django.db.models import Avg, Count
from reputation.models import Review

ratings = Review.objects.filter(status="published").order_by().values("provider_id").annotate(
    published_count=Count("pk"), average=Avg("rating"),
)
print(ratings.query.sql_with_params())
print(ratings.explain())
```

Try publishing a four-star and a five-star review for the same provider, then hide the five-star review in Admin and repeat the queries. Inspect the new denominator, distribution, and corresponding audit action. In Swagger, compare the public reviews endpoint with the business review endpoint while signed in as a consumer.
