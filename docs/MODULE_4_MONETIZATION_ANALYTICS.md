# Module 4 · Monetization and analytics

## Run the simulation

1. From the repository root, apply migrations and run the development seed. Replace `YOUR_LOCAL_USERNAME` with a registered local account. The command creates fictional providers and assigns the selected account membership in the two demo organizations. It leaves existing demo campaigns and plan assignments in place on rerun. The development catalogue preview uses the existing `PETSTOP_LOCAL_BREEDER_PREVIEW` setting, which defaults to `1` locally.
2. Run Django and Vite as described in the README. In a separate signed-out browser, open the homepage, search, or the **Veterinary care** category. Scroll the sponsored card into view, then click it. The **Cedar Veterinary Clinic** profile is an example where another provider may be promoted.
3. Sign in as a separate consumer in that same browser and send the promoted provider an inquiry within seven days. Sign in as the demo provider account in another browser and open **Business → Analytics and promotions**. Check the campaign’s allocation, CTR and attributed inquiries. Reply to the inquiry and check the response rate.
4. In Django Admin, open **Monetization and analytics → Platform analytics** using a superuser or staff with `monetization.view_platform_analytics`. Compare the overview with the provider’s metrics and export a reporting dataset as CSV.

```powershell
.\.venv\Scripts\python.exe backend/manage.py migrate
.\.venv\Scripts\python.exe backend/manage.py seed_monetization --account YOUR_LOCAL_USERNAME
```

## Campaign and subscription rules

- Campaigns have one provider profile, a status, an inclusive start, an exclusive end and an impression allocation. An active campaign needs an enabled placement, remaining allocation and a profile that passes the ordinary public visibility gate. A promotion cannot bypass publication, demo or breeder visibility rules.
- The homepage can host any eligible campaign. Search uses the same matching filters as organic discovery. Category placement matches the selected category. If the user selects a city and locality, the locality placement takes precedence and matches both. Sponsored search, category and locality results appear on the first results page. Profile placements advertise a different provider in the same city and category as the viewed profile.
- Each section displays at most two different providers. Campaigns with fewer counted impressions receive priority. Start time and placement ID resolve ties. The disclosed offers appear in a separate section with the ordinary profile name and current published rating. Genuine reviews remain available through the profile link.
- Staff manage campaigns and placements in Django Admin with the corresponding model permissions. The page shows **Sponsored · Simulation**. One accepted impression consumes one allocation credit. Credits carry no monetary value.
- Basic is the free fallback. The example Growth plan models paid benefits. Community is free for staff-confirmed eligible shelters, adoption centres and welfare organizations. Expired, disabled or ineligible assignments fall back to Basic. Plan terms describe future enhancements, listing allowances, inquiry tools, credits and advanced analytics. Assigning a plan records the terms for the organization. Examples and credits have no checkout, invoicing, renewal or entitlement enforcement.

## Event collection and privacy

| Event | When it is recorded |
| --- | --- |
| Search performed | The browser renders a successful first provider or adoption results page, including empty results. Identical catalog dimensions and source count once per actor per five-minute UTC bucket. |
| Breed searched | A catalog breed is selected or its full name matches the directory query. The event stores the catalog reference. |
| Category selected | A valid category is applied to a rendered search. It counts once per actor, search source and category per five-minute bucket. |
| Location selected | A known city, with an optional matching locality, is used in rendered search. It counts once per actor, source and location per five-minute bucket. |
| Organic profile impression | A provider card appears in the rendered directory result set. Each actor and provider count once per 30-minute bucket across results pages. |
| Provider viewed | The browser renders an approved provider detail. Counts include arrivals from sponsored and organic links. Each actor and provider count once per 30-minute bucket. |
| Provider saved or compared | A save counts on a new save record. A completed comparison of at least two public profiles counts once for the actor and selection per 30-minute bucket. |
| Inquiry submitted or answered | Captured on the successful write. The first provider message counts as the answer. Status changes and consumer follow-ups do not count as answers. |
| Review submitted | A successful submission counts at write time. The separate review growth reports count currently published reviews by publication week. |
| Provider registered or listing approved | A provider registration counts when its draft is created. A listing approval counts when staff successfully move it from pending to approved. |
| Sponsored impression | At least half of a card enters the viewport in a visible tab, or a user activates its link. The server checks the single-use signed offer, public profile eligibility, and campaign allocation. One impression is allowed per placement per UTC day for either the same account or browser session. |
| Sponsored click | A link activation matches a counted impression for the same placement and UTC day. One click counts per impression. |
| Attributed inquiry | One accepted inquiry for the same provider receives credit from the most recent eligible click in the preceding seven days. This is last-click attribution. An attributed click can credit one inquiry. An anonymous click can carry through sign-in in the same Django session. A signed-in click matches that same account. |

A **unique visitor** is a distinct keyed pseudonym in the measurement window. Signed-in visitors use an account pseudonym. Anonymous visitors use a first-party Django session pseudonym, so one person can generate separate anonymous and signed-in observations. Clearing cookies produces a new anonymous visitor. The platform reports these groups separately. **Total users** counts registered accounts. **Active accounts** count distinct signed-in visitors with a search, profile view, save, comparison, inquiry or review in the last 30 days. **Active providers** are currently approved profiles with a profile view, inquiry, first reply, listing approval or submitted review in that period.

Browser event payloads contain event types, public provider IDs and known catalog filters. Free-text queries, messages, email addresses, full URLs and raw IP addresses are excluded from analytics storage. The browser respects Do Not Track and Global Privacy Control through the server. Transactional events reflecting successful business actions still support operational reporting. Django session authentication and CSRF protect browser writes, including anonymous tracking. The campaign path rejects staff and the promoted provider’s members, validates time-limited signed offers and checks impression ownership. A campaign row lock and database constraints enforce the credit cap across concurrent requests. The local process also rate-limits public telemetry by a keyed network identifier. These measures limit repeats and obvious self-traffic. Treat the figures as estimates. A determined operator can create multiple sessions or accounts, and browser interruptions or privacy settings can reduce counts.

Use `manage.py prune_analytics` regularly to remove browser and operational event rows older than 90 days and clear campaign actor keys older than 90 days. Campaign counters and attribution relationships remain available as aggregate history. The command is manual in this module. Cohorts at the oldest retained boundary can include accounts whose earlier activity has expired. Demo data appears in local reports where applicable.

## Metric definitions and report views

| View | Definition |
| --- | --- |
| `truepack_platform_overview` | Total accounts, 30-day active signed-in accounts, active anonymous sessions and approved providers, plus all-time simulated campaign outcomes and currently active plan assignments. |
| `truepack_campaign_performance` | Dates, configured status, allocated and counted impressions, clicks, CTR and attributed inquiries per simulated campaign. |
| `truepack_breed_demand` and `truepack_category_demand` | Counts and distinct visitors for catalog selections in the last 30 days. |
| `truepack_geographic_demand` | 30-day location selections grouped by the chosen city and optional locality. A blank locality means city-level demand. |
| `truepack_funnels` | The start window spans 37 to 7 days ago, giving each entry a complete seven-day conversion window. Search-to-profile uses the first search per actor. Profile-to-inquiry uses the first profile view per signed-in actor and provider and requires an inquiry to that provider. |
| `truepack_weekly_retention` | The first observed active week defines each signed-in cohort. The share active in each later completed UTC week is reported through week eight. A one-week return rate is the share active in week one. The retained event history limits the cohorts. |
| `truepack_review_growth` and `truepack_rating_distribution` | Publication by UTC week and the distribution across ratings one through five for currently published reviews. |
| `truepack_provider_response_rates` | All-time inquiries with an identifiable provider message divided by all inquiries for that provider. |
| `truepack_rating_patterns` | Last 30 days of provider-day groups containing five or more submissions, a review flagged for a burst, a disclosed incentive, or at least three identical extreme ratings. Staff investigate these signals with moderation context. |

The provider dashboard shows 30-day organic impressions and profile views, current saves, all-time inquiry counts and response rate, actual average rating and weekly publication totals for the last 90 days. Campaign reports show all-time credit use, clicks and credited inquiries per campaign. **CTR** is clicks divided by counted sponsored impressions. A missing denominator produces a dash. **Attributed inquiries** measure an association with a prior sponsored click. They do not measure incremental demand or revenue.

## PostgreSQL, BI, and the learning exercise

Transactional tables store the current state and history of individual workflows. For instance, creating an inquiry also records its first message, and staff can subsequently answer it. They are designed for accurate writes, constraints and ownership checks. Analytical queries combine many rows to answer questions about groups and periods. The reporting views in PostgreSQL act as reusable analytical queries for Django Admin, Power BI or Python. A BI reader can use aggregate CSVs today and, when access is provisioned, a read-only role granted SELECT just on the intended views. The migration defines the SQL in [reporting_views.sql](../backend/monetization/migrations/reporting_views.sql).

Open the funnels and retention views in a PostgreSQL client. Then compare a provider category’s total inquiries with its weighted response rate. The join attaches the response measure to the correct provider, and grouping by category combines providers. Dividing total answered inquiries by total inquiries gives each inquiry equal weight.

```sql
SELECT stage, started, converted, conversion_rate
FROM truepack_funnels;

SELECT cohort_week, weeks_since_first, cohort_size, active_accounts, retention_rate
FROM truepack_weekly_retention
WHERE weeks_since_first IN (0, 1)
ORDER BY cohort_week DESC, weeks_since_first;

SELECT c.name AS category,
       sum(r.inquiries) AS inquiries,
       round(sum(r.answered)::numeric / nullif(sum(r.inquiries), 0), 4) AS response_rate
FROM truepack_provider_response_rates r
JOIN discovery_providerprofile p ON p.id = r.provider_id
JOIN discovery_providercategory c ON c.id = p.category_id
GROUP BY c.name
ORDER BY inquiries DESC;
```

In the retention SQL, `min(week) OVER (PARTITION BY actor)` finds each account’s cohort while keeping all subsequent active weeks available for counting. Funnels use ordered events and a fixed follow-up window. Campaign attribution connects a validated click to a successful inquiry in backend business logic. View calculations depend on the time filters and data cardinality. Use `EXPLAIN (ANALYZE, BUFFERS)` on a representative read-only query to check whether kind/time, provider/kind/time and actor/kind/time indexes help. If rolling joins become expensive, refresh daily aggregates for frequent reporting. When export volume or freshness justifies a pipeline, extract events incrementally with an overlapping cursor, deduplicate by event ID, track freshness and load fact and dimension tables for repeatable reporting.

At this stage, prioritize geographic and category demand, search-to-profile and profile-to-inquiry conversion, inquiry response rate, and week-one retention. These measures help decide which providers to recruit in Pune, where discovery loses users, whether providers reply and whether consumers return. For a sponsorship pilot, compare attributed inquiries alongside CTR and a consistent organic baseline. Volume and ratings help interpret these measures, especially when samples are small. Keep simulated counts out of commercial decisions.

## Verification

```powershell
.\.venv\Scripts\python.exe backend/manage.py check
.\.venv\Scripts\python.exe backend/manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe backend/manage.py spectacular --validate --fail-on-warn
.\.venv\Scripts\python.exe -m pytest -q
npm.cmd --prefix frontend run build
```

Module 4 verification passed with 36 PostgreSQL integration tests. A headless Edge run against the built frontend and disposable test database also exercised the sponsored impression, click, sign-in, inquiry and provider dashboard.

Suggested commit `feat: rebrand to TruePack and add simulated monetization analytics`.
