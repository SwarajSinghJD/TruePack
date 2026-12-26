# PetStop working instructions

- Read [the product specification](docs/PROJECT_SPEC.md), [the architecture](docs/ARCHITECTURE.md), [the roadmap](docs/ROADMAP.md), and [the decisions](docs/DECISIONS.md) before changing a module.
- Preserve useful existing code and report the repository audit before a major architectural change. Work incrementally and record decisions with their rationale.
- Keep the backend modular within one Django project. Add business concepts in their owning Django apps as each roadmap module is approved.
- Keep secrets in environment variables or ignored local environment files. Use separate PostgreSQL logins for development and testing. Keep the pytest database explicitly disposable and independent of development configuration.
- Preserve Django session authentication and enforce CSRF on all state-changing browser requests, including anonymous authentication endpoints. Apply both capability and object-level checks wherever a user can act on someone else’s resources.
- For each milestone, summarize the implementation and limits, include verification commands and a short practical exercise, and suggest a Git commit message. Update the project documentation with progress and findings.
- Obtain approval after Module 1 before beginning Module 2.
