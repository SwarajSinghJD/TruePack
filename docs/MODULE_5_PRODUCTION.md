# Module 5 · Production engineering

## Repository audit and dispositions

| Area | Finding and implemented response | Remaining operational responsibility |
| --- | --- | --- |
| Authentication and sessions | The baseline used Django sessions and CSRF but lacked a multi-worker account throttle and production settings. Production requires explicit secrets and validated hosts, sets secure cookies and HTTPS, and uses short-lived PostgreSQL budgets for login, registration and recovery. Admin login shares the authentication budget. | Set strong operator credentials, restrict Admin to authorized source networks, and confirm operator MFA or private access. Test actual SMTP recovery and offboarding. |
| CSRF, CORS, XSS and SQL | Same-origin session writes are protected, including anonymous account flows. The edge applies CSP, request-size controls and clickjacking protections. React escapes text, Django autoescapes initial HTML, and raw SQL uses fixed report identifiers or parameter binding. | Rehearse the exact HTTPS routing and headers on the target host. Approve any new source before changing the CSP or proxy trust policy. |
| Discovery, adoption and galleries | Publication and object gates were already shared. Production hard-locks commercial breeder discovery, including in initial HTML, sponsored eligibility and the public category navigation. Lookup rechecks and no-store image responses preserve takedowns. The operator owns moderation of cross-category listings. | Confirm every pilot provider and photo, and review regulatory controls before any decision to enable breeder discovery. |
| Reviews, inquiries and verification | Public reviews and participant messages exposed account usernames in their labels. They now show neutral roles. Evidence downloads validate the submitter or staff capability and log authorized access. Uploaded JPEG/PNG/WebP images are bounded, still-image-only and re-encoded with metadata removed. Bulk publication emits staff audit entries. | Minimize the evidence collected, finalize retention and deletion, and rehearse moderation and urgent welfare escalation. |
| Simulated sponsorship | The baseline promotion path used a separate ranking surface and signed offers. Production offers and redemptions are disabled. Development/test keep the simulation, signed allocation and attribution. PostgreSQL tests cover ownership and confirm that promotion does not change ranking or ratings. | Keep initial production data free of demo accounts, reviews and traffic. Any public promotion or payments require separate approval. |
| Analytics and privacy | Organization metrics use membership scope and staff reports require their own capability. Admin opens summary reports first and computes other views on demand. Production HTTP logs contain request IDs, route templates, statuses and durations, with no logged request data or raw exception messages. | Set data and log retention, run scheduled prune jobs, review support access and monitor aggregate database cost. |
| Dependencies and assets | Audited runtime pins and removed three unverified bundled photos. DRF moved from 3.17.2 to 3.18.3 and Pillow from 12.3.0 to 13.0.0. The remaining Pillow advisory concerns the ImageMath operations, which the upload code never calls. CI narrowly excludes that one advisory until a compatible stable fix is available; other advisory findings still fail the check. | Refresh package and image versions periodically. Obtain and record rights for provider photographs or any future bundled visuals. [Pillow advisory CVE-2026-137940](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9) |
| Deployment | Added environment isolation, container builds, health probes, CI and an operator runbook. Caddy is the only public-facing service in the design. Production serves initial provider and category HTML and paginated sitemaps through the same visibility gate as the API. Public indexing is opt-in. | Validate images on Linux, verify certificates and SMTP, and complete the encrypted backup and recovery drill before approval. |

The application remains a modular Django monolith. Ownership checks use the existing organization relationships. Module 5 keeps live gallery and evidence files on separate private volumes with offsite backup planned. [Architecture](ARCHITECTURE.md) · [Deployment guide](DEPLOYMENT.md) · [Pune pilot checklist](PUNE_PILOT_CHECKLIST.md)

## Performance and verification

The local workload used roughly 300 fictional providers, 3,000 reviews, 40 simulated placements and nine warm API requests per route. It measures full Django test-client latency against local PostgreSQL. It excludes Internet and browser network timing. For rating-ranked search, PostgreSQL’s execution plan used the existing partial published-review index after the query was changed to join only published ratings. The small fixture used the publication-status index for search and then applied the text filter. The existing GIN index stays in place for selectivity at higher volumes.

Ordinary discovery pages first select matching IDs, then aggregate ratings and load related data for one page. Rating filters and rating ordering still evaluate rankings across matching profiles. Related rows are loaded in batches. Public review lists no longer join the author just to display a neutral label. Provider metrics resolve the selected or Basic plan in one query. Staff platform reports load the overview and campaign rollup first and fetch other reports on demand. The default reader evaluates two views where Module 4 evaluated eleven.

The initial frontend bundle fell from about 340 kB to 310 kB before compression, with 96 kB gzip for the main chunk after the change. Private route chunks load separately. The homepage no longer downloads the 238 kB unverified hero photo, and the public shell no longer calls the readiness API each time it loads. Uploaded images still use WebP, bounded sizes and lazy loading where appropriate.

| Read path | Module 4 median | Module 5 median | SQL queries |
| --- | ---: | ---: | ---: |
| Provider directory | 21.1 ms | 9.6 ms | 4 → 5 |
| Rating-ranked search | 21.0 ms | 17.5 ms | 4 → 4 |
| Published reviews | 7.3 ms | 5.8 ms | 4 → 4 |
| Simulated homepage offers | 13.8 ms | 11.1 ms | 4 → 4 |
| Provider metrics | 12.6 ms | 12.6 ms | 12 → 11 |

The extra directory query lets PostgreSQL hydrate ratings only for the page. In rating-ranked search, the sampled SQL execution fell from about 3.2 ms to 1.0 ms while touching more shared buffers because the optimizer changed the join order. These are small PostgreSQL 18.7 development samples. They establish a local baseline; pilot latency, cache behavior, concurrency and PostgreSQL 17 deployment performance still need measurement.

Run the disposable checks from the repository root.

```powershell
.\.venv\Scripts\python.exe backend/manage.py check
.\.venv\Scripts\python.exe backend/manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe backend/manage.py spectacular --validate --fail-on-warn --file .venv/truepack-openapi.yml
.\.venv\Scripts\python.exe -m pytest -q --ignore=backend/tests/test_browser.py
.\.venv\Scripts\python.exe -m pytest -q -s backend/tests/benchmark.py
npm.cmd --prefix frontend run build
```

For the browser exercise, install the optional dependency and select the local Edge browser. On a runner without Edge, install Chromium with `python -m playwright install chromium` and leave the browser channel unset. The browser test registers and verifies a consumer, creates a provider, publishes it in Admin, saves and compares providers, sends a clinic and adoption inquiry, records a provider response, tracks attribution, moderates a review, uploads private evidence and opens staff and provider analytics.

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend/requirements-browser.txt
$env:TRUEPACK_BROWSER_TESTS = "1"
$env:TRUEPACK_BROWSER_CHANNEL = "msedge"
.\.venv\Scripts\python.exe -m pytest -q backend/tests/test_browser.py
Remove-Item Env:TRUEPACK_BROWSER_TESTS, Env:TRUEPACK_BROWSER_CHANNEL
```

The local run passed 45 PostgreSQL tests, the benchmark, and the complete Edge browser journey. Django checks, production `check --deploy`, migration drift detection, OpenAPI validation and the frontend build passed. The official Caddy validator and portable Compose CLI both accepted the deployment configuration. npm reported zero advisories. The Python audit reported zero unexcepted advisories and the single documented Pillow exception. This Windows workspace has no Docker daemon. The Linux container build, Compose HTTPS rehearsal and GitHub Actions run still need execution.

## Security and release checklist

- [ ] Use separate production credentials and database roles. Treat a resolved Compose file and `.env.production` as secrets. Verify owner-only access and keep the Docker API and app/database ports private.
- [ ] Confirm HTTPS, browser cookie attributes, same-origin CSRF behavior, the staff network boundary, SMTP sender authentication and sanitized logs on the target host.
- [ ] Approve a backup retention policy, verify private backup object access, and time an isolated recovery of a matched database and evidence snapshot.
- [ ] Verify the production catalog contains real approved pilot data only. Check that breeder and campaign offer routes stay closed and that browser crawling follows the pilot’s indexing setting.
- [ ] Assign operator permissions, confirm an MFA-protected staff access path or private network, and exercise incident escalation with a realistic unavailable-database and private-file incident checklist.
- [ ] Record an approval for public deployment and spending. Keep payments disabled.

## Scalability and limitations

Account limits coordinate across database workers. The public telemetry throttle remains process-local and measurement remains approximate. A single host has planned downtime and a failure domain shared by web, database and media. Evidence is backed up with the database during a quiet window. Private evidence remains downloadable only through its authorized gateway. Django Admin uses password sessions behind the configured network boundary. Account erasure and verification evidence retention require a documented operator procedure. Launch still depends on provider/asset validation, privacy and animal welfare review, staff operating procedures, real email delivery, alerting and a restore drill.

Start by measuring catalog query time, disk growth, response errors, restore failures and actual pilot traffic. Prefer a managed database if backup and database operation outgrow the single host. Evaluate a private live-media object storage adapter and a controlled CDN for genuinely public content only if upload volume or egress warrants it. Revisit search pagination and long inquiry timelines if larger catalogs or inbox data make those views costly, and use daily reporting aggregates once measured reporting queries warrant them. Add an independent cache or async worker only after identifying a bottleneck these options would address.

Suggested commit `feat: harden TruePack and prepare private production rehearsal`.
