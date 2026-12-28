# TruePack product specification

TruePack helps people discover, evaluate, and connect with businesses and organizations in the Indian pet ecosystem. The concept began with breeders connecting with prospective pet owners and now covers breeders, shelters, adoption centres, veterinarians, pet stores, accessory sellers, groomers, trainers, boarding facilities, pet sitters, and animal welfare organizations.

Pune is the initial launch market. Discovery and provider data should accommodate further cities as the platform expands. The product is a potential startup and a backend engineering portfolio project with room for future analytics, data engineering, and ML work. Development should remain practical on a 16 GB laptop.

## People and capabilities

| Person | Capabilities |
| --- | --- |
| Consumer | Register, discover and compare providers, save providers, inquire, and submit an eligible experience review or a report. |
| Business or organization owner | Manage their organization and listings, reply to reviews, and submit evidence for verification. |
| Moderator | Review publication, resolve reports, and record decisions within assigned permissions. |
| Administrator | Access Django Admin as authorized staff. Django permissions determine which management actions are available. |

## Reputation and revenue

Genuine consumer reviews, ratings, verification, and reputation are core product infrastructure. Listings and discovery should leave room for verified provider information and for reporting or moderating suspect content. Monetization may include clearly labelled sponsored listings, promoted visibility, subscriptions, provider analytics, and later service commissions. Payments must never manipulate genuine reviews or organic ratings.

## Module 1 acceptance

React and Django run locally, the API checks PostgreSQL connectivity, registration and session authentication work, profiles are private and editable by their owners, and role permissions are enforced. Django Admin, Swagger, separate PostgreSQL tests, and project documentation complete the foundation.

## Module 2 acceptance

Consumers can discover all 11 categories, filter by location or breed, view providers and adoption animals, save and compare profiles, and send inquiries. Business users can maintain their organizations and listings, upload photographs, submit for approval, and respond to inquiries. Staff approve, reject, suspend, or restore content in Django Admin. Breeder practices and documentation are self-reported. Adoption uses a contact and inquiry workflow.

## Module 3 acceptance

Email-confirmed consumers can submit experience reviews and report suspicious content. Published reviews support category-specific scores, distribution, an arithmetic mean, and confidence-adjusted organic sorting. Businesses can respond through staff moderation, while reviewers and verification applicants can share supporting documents privately. Staff actions and expiry affect the relevant public signals. Consumer ratings, verified information, and any future paid placement are independent.

## Module 4 acceptance

Sponsors can promote an eligible profile through clearly disclosed simulated inventory. Organic ordering, public ratings and verification follow the same rules for every provider. TruePack measures campaign engagement and qualified inquiry attribution, presents organization-scoped provider metrics, and gives permissioned staff platform reports and aggregate exports. Basic, Growth and Community plans establish subscription terms for future development. Campaign allocations and subscription prices are simulated.

## Module 5 acceptance

Production settings, a same-origin HTTPS deployment configuration, CI, security regressions, PostgreSQL checks and an isolated browser journey prepare a private deployment rehearsal. The public build can index approved providers and categories after rollout approval. Production keeps breeder discovery and simulated promotions disabled. Readiness for public launch requires the pilot checklist and an approved deployment.
