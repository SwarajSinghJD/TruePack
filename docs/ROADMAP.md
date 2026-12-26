# PetStop roadmap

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
| Engineering scaffold | Environment settings, an initial migration, PostgreSQL-backed health, React/Vite proxy, and OpenAPI. | Run Django and Vite, then open the proxied health endpoint. | `chore: establish PetStop engineering foundation` |
| Authentication and authorization | Registration, login, logout, password recovery, self-profile, and group permissions. | Run Pytest, then exercise the forms and Django Admin. | `feat: add session accounts and role permissions` |
| Verification and learning | Build and test commands, setup documentation, and exercises. | Run the checks in the README and follow the exercises. | `docs: document Module 1 setup and verification` |

Module 1 was verified on local PostgreSQL and committed before Module 2 began.

## Module 2 milestones

| Milestone | Delivered | Suggested commit |
| --- | --- | --- |
| Shared catalogue | ER diagram, organization membership, Pune locations, categories, breeds, publication models and PostgreSQL search indexes. | `feat: add the shared discovery catalogue` |
| Business and consumer workflows | Provider search and comparison, saves, listings, photo uploads, Admin review, and two-party inquiries. | `feat: build PetStop discovery and business workflows` |
| Verification | Development seed command, PostgreSQL integration tests, local setup and debugging exercises. | `test: verify the Module 2 discovery workflows` |

Approval after Module 2 governs the start of Module 3.
