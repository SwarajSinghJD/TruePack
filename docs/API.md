# API reference

The OpenAPI contract is generated from the Django REST Framework routes. In local development, open `/api/v1/docs/` or download `/api/v1/schema/`. In production, those routes require staff sign-in and access from an approved operator network. Production uses HTTPS and a single frontend/API origin.

| Area | Entry points | Access |
| --- | --- | --- |
| Accounts | `/api/v1/auth/csrf/`, `register/`, `login/`, `logout/`, `profile/`, `password-reset/` | Registration, login and reset are anonymous CSRF-protected writes. Profile and logout require a session. |
| Discovery | `/api/v1/discovery/catalog/`, `providers/`, `providers/compare/`, `adoptions/`, `listings/{id}/`, `images/{id}/` | Public reads apply publication and commercial breeder gates. Unpublished media is limited to the owning organization or authorized staff. |
| Favorites and messaging | `/api/v1/discovery/saved/`, `inquiries/`, `business/inquiries/` and inquiry `events/` actions | Scoped to the signed-in consumer or receiving organization. |
| Provider management | `/api/v1/discovery/business/providers/` and its nested listings, photos and submission actions | Organization membership is required for the target object. Staff moderation uses Django Admin. |
| Reputation | `/api/v1/reputation/providers/{id}/ratings/`, `reviews/`, `eligibility/`, `submit/` and `/api/v1/reputation/account/` workflows | Only published review content is public. Submission requires an eligible signed-in account. Public review labels do not identify the sign-in username. |
| Verification and review evidence | `/api/v1/reputation/account/verification/`, `business/{id}/verification/`, `reviews/{id}/evidence/`, `documents/{id}/` | Scope-checked. Evidence downloads require the submitter or appropriate staff permission and are audited. |
| Analytics | `/api/v1/monetization/observe/`, `providers/{id}/metrics/` | CSRF for browser observations. Organization membership for private metrics. Platform analytics and CSV exports require staff permission. |
| Simulated campaigns | `/api/v1/monetization/sponsored/` and `sponsored/engagement/` | Development and test simulation. Production returns empty inventory and records no sponsored engagement. |
| Health | `/api/v1/health/`; private `/internal/livez/`, `/internal/readyz/` | Public health returns status only; the production edge blocks internal probes. |

A browser gets the masked token from `auth/csrf/`, then sends it in `X-CSRFToken` on writes along with the Django session cookie when signed in. Protected resources return `403` for missing authentication or permissions and `404` when an object is outside the caller’s scope. Account throttles return `429` with `Retry-After`. The edge returns `413` for an oversized request body. JSON lists are paginated where indicated in OpenAPI. Use `X-Request-ID` in support reports.

Generate and validate the YAML from the repository root.

```powershell
.\.venv\Scripts\python.exe backend/manage.py spectacular --validate --fail-on-warn --file truepack-openapi.yml
```
