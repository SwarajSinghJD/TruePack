# TruePack architecture

```mermaid
flowchart LR
    Browser["Consumer and provider browsers"] -->|HTTPS| Edge["Caddy"]
    Staff["Authorized staff network"] -->|HTTPS| Edge
    Edge -->|Static assets and SPA fallback| UI["Vite build"]
    Edge -->|JSON API, crawlable HTML, Admin| Django["Gunicorn · Django REST Framework"]
    Django -->|Private connection| PG[("PostgreSQL · data, sessions and reports")]
    Django --> Gallery["Gallery volume"]
    Django --> Evidence["Private evidence volume"]
    Django -->|TLS| SMTP["Transactional email relay"]
    PG -. Backup .-> Store["Private encrypted object storage"]
    Gallery -. Backup .-> Store
    Evidence -. Backup .-> Store
```

| Path | Responsibility |
| --- | --- |
| `frontend/src/` | React Router routes, forms, browser session state, and the API client. |
| `frontend/vite.config.ts` | Vite and Tailwind integration and the local proxy to Django. |
| `backend/config/` | Django settings, middleware, URL routing, and OpenAPI configuration. |
| `backend/accounts/` | User model, account validation, sessions, profile ownership, group permissions, and Admin. |
| `backend/core/` | Shared request handling and database health. |
| `backend/discovery/` | Organization membership, discovery, listings, moderation, galleries, saves, and inquiry histories. |
| `backend/reputation/` | Email eligibility, reviews, rating aggregation, manual moderation, verification requests, and private evidence. |
| `backend/monetization/` | Simulated campaigns, subscription plans, event collection, attribution, and PostgreSQL reporting. |
| `frontend/src/discovery/` | Public discovery, comparison, and consumer and business dashboards. |
| `frontend/src/reputation/` | Ratings, published reviews, reports, account trust, and verification workflows. |
| `frontend/src/monetization/` | Sponsored sections, browser telemetry, and organization-scoped analytics. |
| `backend/templates/registration/` | Password-reset email and browser confirmation screens. |
| `backend/tests/` | Pytest integration tests using PostgreSQL. |
| `deploy/` | Non-root Gunicorn image, Caddy edge, and optional private PostgreSQL container. |

## From React to PostgreSQL

1. React makes a relative request to `/api/v1/`. Vite forwards local requests to Django while preserving the browser-facing host. The browser sees a single origin. A production web server can route the frontend and API on the same HTTPS origin.
2. Django middleware processes security settings, sessions, CSRF, and authentication around the view. Django’s URL resolver maps the path and method to the appropriate view. DRF adds request parsing, response rendering, and view-level permission checks.
3. DRF serializers validate request data into Python values and turn model objects into API responses. The Django ORM turns model queries into parameterized SQL and sends that SQL to PostgreSQL.
4. Django’s MVT model separates models, views, and templates. The models describe persisted data. Django views handle requests and responses. Django templates render HTML for Admin and for password-reset confirmation. React renders the main application using JSON responses.
5. Django migrations describe changes to schema state and apply them in dependency order. The custom user model is in the accounts app’s first migration. Django Admin and the session framework use the same database in each environment.

Focused DRF API views handle login, registration, and other single-purpose endpoints. The profile endpoint uses a generic retrieve/update view. Provider, listing, and inquiry viewsets group collection, detail, and workflow actions under a DRF router.

## Browser authentication and permissions

The session cookie identifies a server-side session. The browser sends it automatically to the same origin. Django marks the cookie `HttpOnly` and `SameSite=Lax`. Secure cookies are the base default and are disabled for local HTTP development. Logging in rotates the session and CSRF state, and logging out invalidates the session.

React fetches a masked CSRF token from `GET /api/v1/auth/csrf/` before every write and sends it in `X-CSRFToken`. The underlying CSRF cookie is also `HttpOnly`. Django explicitly protects anonymous registration, login, and reset requests using `csrf_protect`. DRF’s session authentication enforces CSRF for signed-in writes. CORS governs whether browser code from one origin can read responses from another. Using the proxy during development and one origin in production keeps this API independent of cross-origin browser access.

The reset confirmation uses a same-origin referrer policy so the browser sends its origin on the CSRF-protected form submission and withholds referrer details from other origins.

Authentication establishes who made the request. Authorization checks what that person may do. The profile endpoint derives the target from the authenticated user and calls an object permission. Moderators receive the moderation permission through a group. The Administrators group grants account viewing, and Django’s `is_staff` flag additionally governs Admin entry. Authorized superusers can grant further Django permissions and manage group membership.

## Database boundaries

Development settings read `.env`, use `petstop_dev` by default, and connect as `petstop_app`. Test settings read `.env.test` and fix the login and disposable database name to `petstop_test`. Pytest checks those settings before running. The test user creates and drops its own database. Test email remains in memory and the fast test password hasher applies only to test settings.

## Discovery and business workflows

The [Module 2 ER diagram](MODULE_2_DATA_MODEL.md) documents the shared tables, foreign keys, and indexes. Public views query approved profiles and listings. The business views scope their queries to organizations where the account has a membership, and lock records during submission and editing. Django Admin provides the initial publication queue. Inquiry history uses participant-scoped endpoints and append-only messages and status events.

Photos are decoded, resized and re-encoded as WebP before storage. A Django endpoint checks publication status or an authorized relationship before serving each file. Store development files in the ignored `media/` directory or set `PETSTOP_MEDIA_ROOT` locally.

## Reputation and verification

Reviews and criterion scores are normalized against the shared provider and category tables. PostgreSQL derives public aggregates from published reviews. Case services apply validation, transactions and row locks, while Django Admin records moderation and verification decisions. Private evidence is outside gallery storage and has a scope-checked download endpoint. The [Module 3 design](MODULE_3_REPUTATION.md) covers provenance, the ranking formula, and the decision workflows.

## Monetization and analytics

Monetization uses the same public discovery gate and provider card serializer. The React client loads sponsored inventory through a separate endpoint and renders each offer in a labelled section. Organization analytics use discovery’s membership scope. Existing inquiry and reputation services record business events inside their transactions, and browser observation endpoints accept narrowly scoped, CSRF-protected POSTs. Module 4 uses PostgreSQL views and permissioned Django Admin reports. [Campaign and analytics design](MODULE_4_MONETIZATION_ANALYTICS.md)

## Production boundaries

Caddy terminates HTTPS, forwards requests to internal Django and serves the Vite build. Django renders initial crawlable HTML for approved providers, populated categories and the homepage, then loads the same React app. The production settings require explicit secrets, keep Django debug off and lock breeder discovery and simulated inventory off. Backups, monitoring and a private staff network are operational requirements. [Deployment guide](DEPLOYMENT.md)

The [application ER diagram](DATA_MODEL.md) summarizes transactional and analytical relationships across the five modules.
