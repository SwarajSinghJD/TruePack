# TruePack roadmap

| Module | Scope |
| --- | --- |
| 1. Foundation and authentication | Local application scaffold, PostgreSQL, accounts, sessions, authorization, Admin, OpenAPI, tests, and engineering documentation. |
| 2. Complete pet ecosystem and discovery | Provider and organization models, membership and ownership, categories, provider listings, and location-based discovery beginning with Pune. |
| 3. Reviews, ratings, reputation and verification | Consumer reviews, ratings, reputation, moderation, and provider verification workflows. |
| 4. Monetization and analytics | Labelled paid visibility, subscriptions, provider analytics, and groundwork for future service commissions. |
| 5. Production hardening and deployment | Production configuration, deployment, monitoring, operational security, and reliability. |

## Module 1 milestones

| Milestone | Delivered | Verify locally | Suggested commit |
| --- | --- | --- | --- |
| Engineering scaffold | Environment settings, an initial migration, PostgreSQL-backed health, React/Vite proxy, and OpenAPI. | Run Django and Vite, then open the proxied health endpoint. | `chore: establish engineering foundation` |
| Authentication and authorization | Registration, login, logout, password recovery, self-profile, and group permissions. | Run Pytest, then exercise the forms and Django Admin. | `feat: add session accounts and role permissions` |
| Verification and learning | Build and test commands, setup documentation, and exercises. | Run the checks in the README and follow the exercises. | `docs: document Module 1 setup and verification` |

Module 1 was verified on local PostgreSQL and committed before Module 2 began.

## Module 2 milestones

| Milestone | Delivered | Suggested commit |
| --- | --- | --- |
| Shared catalogue | ER diagram, organization membership, Pune locations, categories, breeds, publication models and PostgreSQL search indexes. | `feat: add the shared discovery catalogue` |
| Business and consumer workflows | Provider search and comparison, saves, listings, photo uploads, Admin review, and two-party inquiries. | `feat: build TruePack discovery and business workflows` |
| Verification | Development seed command, PostgreSQL integration tests, local setup and debugging exercises. | `test: verify the Module 2 discovery workflows` |

Module 2 was approved and committed before Module 3 began.

## Module 3 milestones

| Milestone | Delivered | Suggested commit |
| --- | --- | --- |
| Review foundation | Category criteria, email eligibility, review provenance, reporting, moderated responses and audit records. | `feat: implement moderated consumer reputation` |
| Trust and discovery | Private proof and verification, transparent rating distribution, search filters, and confidence-adjusted organic ordering. | `feat: add verification and rating-based discovery` |
| Verification | PostgreSQL tests, browser workflows, statistical explanation, and breeder launch requirements. | `test: verify TruePack trust workflows` |

Module 3 was approved and committed before Module 4 began.

## Module 4 milestones

| Milestone | Delivered | Verify locally |
| --- | --- | --- |
| Brand and simulated inventory | TruePack branding, campaign scheduling and five sponsored placements, hard credit allowances, and a test catalogue. | Seed the demo, then compare sponsored and organic results on a category page. |
| Subscription and analytics | Basic, Growth and Community plans, privacy-conscious event tracking, and organization-scoped dashboards. | Open each demo organization’s dashboard as its owner. Click a sponsored card as a separate consumer, then submit an inquiry. |
| Reporting and verification | PostgreSQL reporting views, permissioned Django Admin reports, CSV exports, and integration coverage. | Run the verification commands and the SQL exercise in the Module 4 guide. |

Suggested commit `feat: rebrand to TruePack and add simulated monetization analytics`. Module 5 requires explicit approval.

## Module 5 milestones

| Milestone | Delivered | Verify locally |
| --- | --- | --- |
| Audit and security | Production gates, scoped evidence auditing, account throttles, privacy-safe logs, dependency patches and removal of unverified photos. | Run Django and PostgreSQL checks. Verify that another organization cannot download evidence and that the actor labels omit login usernames. |
| Performance and verification | Page-first search where possible, filtered ratings, report-by-report analytics, lazy frontend routes and a Playwright workflow. | Build the frontend, run the browser journey and compare the synthetic PostgreSQL benchmark. |
| Release engineering | Private Compose deployment candidate, CI, SEO metadata and sitemap, monitoring and backup runbook, and the Pune checklist. | Rehearse the deployment and restore a database and media backup into a separate private environment. |

Suggested commit `feat: harden TruePack and prepare private production rehearsal`. Public launch and any additional product work require explicit approval.
