# TruePack

TruePack is a location-based discovery, connection, and reputation platform for the Indian pet ecosystem. Pune is the initial market. TruePack covers accounts, discovery across 11 categories, reviews, verification, and simulated promotion and analytics.

- [Product specification](docs/PROJECT_SPEC.md)
- [Architecture and request flow](docs/ARCHITECTURE.md)
- [Roadmap and milestones](docs/ROADMAP.md)
- [Architecture decisions](docs/DECISIONS.md)
- [Hands-on exercises](docs/MODULE_1_EXERCISES.md)
- [Module 2 data model](docs/MODULE_2_DATA_MODEL.md)
- [Module 2 walkthrough and debugging exercises](docs/MODULE_2_WORKFLOWS.md)
- [Module 3 reputation design and exercises](docs/MODULE_3_REPUTATION.md)
- [Module 4 campaign rules, analytics and reporting SQL](docs/MODULE_4_MONETIZATION_ANALYTICS.md)
- [Commercial breeder launch requirements](docs/BREEDER_LAUNCH_REQUIREMENTS.md)
- [Production audit, verification and known limits](docs/MODULE_5_PRODUCTION.md)
- [Deployment and recovery guide](docs/DEPLOYMENT.md)
- [Application ER diagram](docs/DATA_MODEL.md)
- [API reference and schema commands](docs/API.md)
- [Frontend asset inventory](docs/ASSET_LICENSES.md)
- [Pune pilot launch checklist](docs/PUNE_PILOT_CHECKLIST.md)

The repository includes production settings, Docker Compose and a private release rehearsal. Public deployment and indexing require approval. The production configuration disables commercial breeder discovery and simulated promotions. Use the fixtures below only in local development and private test environments.

## Local setup on Windows

Use Python 3.12, Node.js 22.12+ within its major version, or Node.js 24 or 26, and PostgreSQL. The local PostgreSQL configuration uses `localhost:5432`, `petstop_dev` owned by the non-superuser `petstop_app`, and a separate `petstop_test` login.

From the repository root, create a virtual environment if the existing `.venv` is absent and install the pinned dependencies.

```powershell
if (-not (Test-Path .venv)) { py -3.12 -m venv .venv }
.\.venv\Scripts\python.exe -m pip install -r backend/requirements-dev.txt
npm.cmd --prefix frontend ci
```

Create the local configuration files if they are missing.

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
if (-not (Test-Path .env.test)) { Copy-Item .env.test.example .env.test }
notepad .env
notepad .env.test
```

Set `PETSTOP_DB_PASSWORD` in `.env` and `PETSTOP_TEST_DB_PASSWORD` in `.env.test`. Use a unique development secret for `PETSTOP_SECRET_KEY`. If that field is still blank, this command fills it without printing it.

```powershell
@'
from pathlib import Path
from django.core.management.utils import get_random_secret_key

path = Path(".env")
lines = path.read_text(encoding="utf-8").splitlines()
lines = [
    f'PETSTOP_SECRET_KEY="{get_random_secret_key()}"'
    if line.strip() == "PETSTOP_SECRET_KEY=" else line
    for line in lines
]
path.write_text("\n".join(lines) + "\n", encoding="utf-8")
'@ | .\.venv\Scripts\python.exe -
```

Verify that `petstop_test` has `LOGIN` and `CREATEDB`. As a local PostgreSQL administrator, run this query in DBeaver or `psql`.

```sql
SELECT rolname, rolcanlogin, rolcreatedb, rolsuper
FROM pg_roles
WHERE rolname IN ('petstop_app', 'petstop_test');
```

If `petstop_test` lacks `CREATEDB`, run `ALTER ROLE petstop_test CREATEDB;` as the PostgreSQL administrator. The test runner creates and drops `petstop_test`, and connects to the maintenance database `postgres` to do so. Keep the name `petstop_test` reserved for this disposable database. The development login requires access to create objects in the application database’s `public` schema.

## Run the application

Run the backend in a PowerShell window from the repository root.

```powershell
.\.venv\Scripts\python.exe backend/manage.py migrate
.\.venv\Scripts\python.exe backend/manage.py createsuperuser
.\.venv\Scripts\python.exe backend/manage.py runserver 127.0.0.1:8000
```

The optional `createsuperuser` command prompts interactively and gives you a local Django Admin account. Run the frontend in a second PowerShell window.

```powershell
npm.cmd --prefix frontend run dev
```

| Entry point | Local address |
| --- | --- |
| React application | `http://127.0.0.1:5173/` |
| Proxied health endpoint | `http://127.0.0.1:5173/api/v1/health/` |
| Swagger UI through Vite | `http://127.0.0.1:5173/api/v1/docs/` |
| Django Admin | `http://127.0.0.1:8000/admin/` |

Run account flows through the React/Vite address and keep the hostname consistent. Password recovery prints the reset link in the Django server terminal. Open the link from the same browser where you requested it. The React API uses the Django session cookie, so the frontend can restore your session after a refresh.

### Discovery development data

Run the additive migrations first. The optional seed command adds fictional Pune providers, service listings and animals. Synthetic data is marked **Demo** in discovery and profiles, and the command can be rerun.

```powershell
.\.venv\Scripts\python.exe backend/manage.py migrate
.\.venv\Scripts\python.exe backend/manage.py seed_discovery
```

The migrations load categories, breeds, and Pune localities for onboarding. A registered account can create a business profile. Under **Discovery** in Django Admin, authorized staff review Providers and Listings through changelist actions. See the Module 2 walkthrough for the full flow.

### Reviews and verification

Migrations also seed rating criteria for each provider category. Request email confirmation from **Dashboard → Trust and reviews**. Development confirmation emails appear in the Django terminal. Businesses manage reviews and document requests in **Reviews and verification**. Staff moderate content and decide verification requests under **Reputation** in Django Admin. Development proof files live in the ignored `private-media/` directory, with downloads checked by Django.

Commercial breeder discovery is disabled in public settings. The development-only preview keeps local discovery exercises available. See the launch requirements for the checks that govern enabling public breeder discovery.

### Simulated monetization and reporting

Run the migrations, then seed explicitly fictional campaigns and subscriptions. Use the username of an existing local account to open the fictional organizations’ analytics. The account option is optional.

```powershell
.\.venv\Scripts\python.exe backend/manage.py migrate
.\.venv\Scripts\python.exe backend/manage.py seed_monetization --account YOUR_LOCAL_USERNAME
```

Use a separate consumer account or signed-out browser to visit a sponsored card. Providers open **Business → Analytics and promotions** on their profile. Staff create and manage simulated campaigns, placements and plan assignments in **Monetization and analytics** in Django Admin. Staff with **Can view and export platform analytics** can open the dashboard and download aggregate CSV reports. Superusers already have this permission.

## Run verification

```powershell
.\.venv\Scripts\python.exe backend/manage.py check
.\.venv\Scripts\python.exe backend/manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe backend/manage.py spectacular --validate --fail-on-warn
.\.venv\Scripts\python.exe -m pytest -q
npm.cmd --prefix frontend run build
```

Pytest loads `config.settings.test` and reads `.env.test`. It checks the configured PostgreSQL database and role before tests run. The test settings explicitly set both the connection name and Django’s disposable test database name to `petstop_test`.
