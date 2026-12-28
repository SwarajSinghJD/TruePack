# Architecture decisions

## Modular monolith

React/Vite and TypeScript drive the browser, Tailwind provides presentation, and one Django 5.2 LTS project exposes DRF APIs backed by PostgreSQL. One process and database keep development inexpensive and allow transactional changes across modules as the product grows. The existing local PostgreSQL installation is the development dependency.

## Django sessions and same-origin routing

Browser sessions allow Django to manage session expiry and invalidation using a database-backed cookie. Cookies require CSRF protection for writes. The Vite proxy keeps API requests same-origin locally. A same-origin HTTPS deployment can use the same session and CSRF flow. Bearer tokens can suit a future native client, but would require an explicit client storage, rotation, expiry, and revocation design. [DRF authentication](https://www.django-rest-framework.org/api-guide/authentication/)

## Custom user before the first migration

Subclass `AbstractUser` and set `AUTH_USER_MODEL` before creating any tables. Keep Django’s existing username login and retain flexibility for later account changes. Public registration requires an email address, with a case-insensitive uniqueness constraint on non-empty addresses to make password recovery unambiguous. Django Admin can still create accounts without a recovery email.

## Group-based capabilities

Regular registered users have consumer access. Migrations provision Moderators and Administrators groups with scoped permissions. Staff access to Django Admin additionally requires the staff flag. Provider ownership is represented by organization membership with checks against the target organization.

## PostgreSQL test isolation

Use PostgreSQL for tests so constraints, queries, and migrations are exercised against the production database engine. Reserve `petstop_test` for automated creation and teardown by the separate `petstop_test` role. Pytest refuses development settings or a different database or role configuration.

## Local password recovery

Django generates and validates reset tokens using its built-in password-reset flow. The local development email backend writes messages to the server console. Production delivery and operational controls belong to deployment hardening.

## Shared discovery and publishing

Use one public profile per organization and one primary category per profile. Use one listing table with adoption or service details. Approval governs whether each item is visible. Staff approval concerns publication. Reputation and verification remain separate concepts.

Use PostgreSQL full-text search and normalized geo and breed filters. Keep comparison selections in the browser and fetch current approved profile data when comparing. Store saved providers and inquiry histories against the authenticated account in PostgreSQL.

## Reputation and verification

Review eligibility uses verified email, organization membership checks, submission limits, and staff moderation. Attach a platform exchange only when the consumer’s inquiry received a reply. Stronger provenance requires private evidence and a staff decision. Use published reviews for actual averages and a fixed-prior weighted score for organic ranking.

Identity, business, supporting documents, and breeder compliance have distinct verification scopes and expiries. Keep evidence out of public media storage. The commercial breeder gate requires current business and compliance approvals and defaults to disabled in public settings.

## TruePack working brand

Use TruePack in public pages, account communications, API documentation and product docs. Keep the repository’s operational identifiers stable so the brand change needs no data migration or local setup changes.

## Simulated promotion and measurement

Use separate sponsorship inventory with staff-controlled scheduling and hard impression allocations. Match placement eligibility against public discovery and existing filters. Keep public reputation calculations in the reputation module so a campaign has no input into review moderation, rating aggregates, verification or organic sorting.

Use last-click, same-provider attribution with a seven-day window. Restrict campaign counts to corroborated session engagement, with a cap enforced under a PostgreSQL row lock. Record only controlled catalog dimensions and pseudonymous actor keys for browser activity. A 90-day retention command bounds raw activity while preserving aggregate campaign history.

Keep transactional writes and reporting in the same PostgreSQL database. Views give Admin, CSV and future read-only BI clients a shared reporting contract. Basic is the fallback plan. Staff can assign simulated Growth or a free Community plan following eligibility review. Plan entitlements are recorded for future enforcement.

## Single-host pilot and production gates

Serve the Vite build and Django from one Caddy HTTPS origin. Use private application and database ports, isolated gallery and evidence volumes, and a dimensional reporting layer in the same PostgreSQL database. The single-host option has a small operating footprint and requires an off-host backup and timed restore before launch. Staff tools are limited to approved network sources and Django permissions.

Store short-lived authentication counters in PostgreSQL to coordinate rate limits across Gunicorn workers without a cache service. Log route templates and request IDs instead of user inputs. Record authorized evidence downloads separately from decisions. Use a neutral participant label in review and inquiry responses.

Render crawlable HTML from the existing publication gate and load the same React build. Keep indexing opt-in and commercial breeder discovery and simulated offers disabled in production. Remove assets with missing commercial-use provenance from the shipped build.
