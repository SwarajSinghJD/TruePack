# Module 2 data model

```mermaid
erDiagram
    USER ||--o{ ORGANIZATION_MEMBERSHIP : joins
    ORGANIZATION ||--o{ ORGANIZATION_MEMBERSHIP : grants
    ORGANIZATION ||--o| PROVIDER_PROFILE : publishes
    PROVIDER_CATEGORY ||--o{ PROVIDER_PROFILE : classifies
    CITY ||--o{ LOCALITY : contains
    LOCALITY ||--o{ PROVIDER_PROFILE : locates
    PROVIDER_PROFILE ||--o{ PROVIDER_BREED : specializes
    BREED ||--o{ PROVIDER_BREED : identifies
    PROVIDER_PROFILE ||--o{ LISTING : offers
    LISTING ||--o| ADOPTION_LISTING : describes
    LISTING ||--o| SERVICE_OFFERING : describes
    BREED o|--o{ ADOPTION_LISTING : describes
    PROVIDER_PROFILE o|--o{ GALLERY_IMAGE : displays
    LISTING o|--o{ GALLERY_IMAGE : displays
    USER ||--o{ SAVED_PROVIDER : saves
    PROVIDER_PROFILE ||--o{ SAVED_PROVIDER : appears_in
    USER ||--o{ INQUIRY : sends
    PROVIDER_PROFILE ||--o{ INQUIRY : receives
    LISTING o|--o{ INQUIRY : concerns
    INQUIRY ||--o{ INQUIRY_EVENT : records
    USER ||--o{ INQUIRY_EVENT : acts
```

## Relationships and constraints

- An organization can have several members and one public profile. The organization and user pair is unique. Ownership and management come from membership on the specific organization, while staff approval comes from Django permissions. Creating a business creates the organization, the profile, and its owner membership in one transaction.
- A provider has one primary category, one locality, and optional breed specializations. A locality belongs to one city. Provider rows derive their city from the locality, which keeps city and locality consistent. Breed specializations and saved providers use unique pairs.
- A listing is a shared publication and inquiry target. Adoption and service details have one-to-one rows and share lifecycle, titles, descriptions, photos, and governance. The API creates the matching detail record in the listing transaction. Adoption records track the individual animal and availability.
- An image has exactly one database parent, enforced by a check constraint. Its access follows the parent publication status or organization membership. Public contact details live on the profile. Breeding practices, experience, screening and documentation are explicitly provider-reported.
- Provider profiles and listings move through draft, pending, approved, rejected, and suspended. A published listing requires an approved provider and an approved listing. Edits to approved content send it back to draft for another review. Django Admin controls approval and suspension.
- An inquiry belongs to its consumer and receiving provider and can optionally refer to one of that provider’s listings. The API validates that relationship at creation. Replies and status changes append timestamped events. Inquiry histories remain available to authorized participants if a listing is withdrawn.

## Indexes and query shape

- Public provider search uses a PostgreSQL full-text GIN index on a search vector built from the profile name and description. Category, locality, and breed filters use normalized keys.
- Composite indexes support publication status with category or locality, provider listing queues, and consumer/provider inquiry inboxes. Django indexes foreign keys. Unique joins support membership checks and avoid duplicate saved profiles and specializations.
- Result collections are paginated with a stable ordering. Detail and comparison queries select single-valued joins and batch collections such as images and breeds.
