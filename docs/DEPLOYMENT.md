# Deployment guide

This runbook prepares a private rehearsal and an approved public deployment. The configured production profile disables simulated placements and commercial breeder discovery. It uses dedicated credentials and volumes. Build images and run the private checks first. Public DNS, firewall changes, and spending require owner approval.

## Pune pilot hosting and costs

| Option | Initial footprint | Estimated monthly infrastructure |
| --- | --- | --- |
| AWS Lightsail Mumbai with eligible credits | One Linux IPv4 instance with 2 vCPUs, 4 GB RAM and 80 GB local SSD. Run Caddy, Gunicorn and PostgreSQL 17 on the instance. Store encrypted backups in a private Mumbai S3 bucket. | The published instance rate is US$24 per month. Budget US$25–35 before tax and domain fees for a small pilot with modest backup volume, email and monitoring. Usage and regional transfer limits affect actual spend. [Lightsail bundles](https://docs.aws.amazon.com/lightsail/latest/userguide/amazon-lightsail-bundles.html) · [S3 pricing](https://aws.amazon.com/s3/pricing/) |
| DigitalOcean Bangalore | One Basic Droplet or the same stack with a separate managed PostgreSQL service where available. This uses the same images and Compose procedure. | Budget roughly US$24–35 for a 4 GB single-node setup before tax and domain fees. A managed database starts around US$15 per month and raises the total. Verify plan and region availability before ordering. [Droplet pricing](https://docs.digitalocean.com/products/droplets/details/pricing/) · [PostgreSQL pricing](https://docs.digitalocean.com/products/databases/postgresql/details/pricing/) |

Start with Lightsail only if the available credit applies to the instance and expected services. Check the credit’s remaining balance, expiration and eligible products in AWS Billing. Domain registration and transfers generally fall outside promotional credits. Use an AWS Budget alert for actual spend and a second alert for forecasted spend. The single-node option accepts planned deployment downtime and a host-level point of failure. Evaluate managed PostgreSQL first if restore targets or operations coverage make that trade-off unacceptable. [AWS promotional credit terms](https://aws.amazon.com/awscredits/) · [AWS Budgets](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-managing-costs.html)

Reserve at least 4 GB RAM, 2 vCPUs and 80 GB SSD initially. Build images on CI or a build host when possible. Plan for 10–30 GB free disk for rebuilds, WAL and temporary backup files and adjust from actual usage. Any managed database must be reachable through a private or restricted network and validate server TLS with `verify-full`.

## Private rehearsal

Use Linux with Docker Engine and Compose v2. Keep this environment on a loopback or private network. Use `truepack.localhost` for a rehearsal from the Docker host, with the Caddy local CA trusted in that test browser. Use a separate project name, database, user and media volumes for each environment. Use a separate mail sandbox or a verified relay sender and test-only recipients.

1. Copy `.env.production.example` to an ignored `.env.production`, restrict it to the deployment operator with `chmod 600`, and fill the required values. Generate a unique secret with `python -c 'import secrets; print(secrets.token_urlsafe(64))'`. Store secrets in a password manager or host secret store. Compose receives values from the invoking environment before its env file, so clear stale variables from other environments. Quote literal secret values containing dollar signs. Use `docker compose config --quiet` to avoid printing resolved credentials.
2. With self-hosted PostgreSQL, use both Compose files. The database bootstrap creates a dedicated application/DDL role with no superuser, role creation or database creation privilege. This bootstrap runs on a fresh data volume. A managed instance uses just `deploy/compose.yml`. Create the equivalent role/database and ensure the role owns the application database and can create objects in its schema. Set `TRUEPACK_DB_SSLMODE=verify-full`. For a provider-specific CA, mount the CA read-only into the application container and set `TRUEPACK_DB_SSLROOTCERT` to its in-container path.
3. From the repository root on the rehearsal host, run the following with synthetic accounts. The compose services listen only on loopback using the template defaults.

```bash
dc() { docker compose --project-name truepack-rehearsal --env-file .env.production -f deploy/compose.yml -f deploy/compose.postgres.yml "$@"; }
dc config --quiet
dc build
dc up -d --wait postgres
dc run --rm api python manage.py check --deploy --fail-level WARNING
dc run --rm api python manage.py migrate --plan
dc run --rm api python manage.py migrate --noinput
dc run --rm api python manage.py collectstatic --noinput
dc run --rm api python manage.py createsuperuser
dc up -d --wait
```

4. Check HTTPS, security headers, the readiness response, sign-in, email verification/password recovery, approved public profile HTML, Admin from an authorized IP, evidence access and disabled production sponsorship. Use a browser that trusts the rehearsal CA. Check that pages from another host or staff network are rejected, and confirm that private evidence paths and internal probes are unavailable at the public edge.
5. Confirm the database and Gunicorn ports are internal. Caddy is the only service that accepts browser traffic. Keep direct Internet access to Django and PostgreSQL blocked, so Caddy is the only source of trusted client IP and scheme headers. Only the API receives its SMTP and application DB credentials. The edge sees public static files; evidence and provider galleries are separate application-only volumes. [Django deployment checklist](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/) · [Caddy reverse proxy headers](https://caddyserver.com/docs/caddyfile/directives/reverse_proxy)

## Release and rollback

Use an immutable Git commit and retain the built image IDs for the previous and candidate releases. Keep site availability private until the Pune launch checklist and a restore drill have been signed off. For approved public operation, point DNS to the selected instance, open TCP 80 and 443, and restrict SSH and Admin to approved source networks. Put the actual host in `TRUEPACK_HOST`, set `TRUEPACK_ADMIN_NETWORKS` to explicit trusted operator CIDRs and confirm a real certificate before enabling indexing. Automatic TLS terminates at Caddy. Use a separate VPN or private access path for staff where appropriate. Test mail delivery and configure SPF, DKIM and DMARC for the sender domain.

Each release requires a pre-migration backup, review of `migrate --plan`, a single migration runner, `collectstatic`, service health and a browser smoke test. For incompatible schema changes, use a maintenance window or an expand/contract migration that supports both application images. Revert to the previous images only when the resulting schema is compatible. If a schema or data change needs a restore, test recovery in a fresh, isolated database first. Keep the immediately previous frontend build available during a rollout if it becomes necessary to support long-lived browser tabs. The current single-instance edge image switches all hashed assets together. The application offers a reload after a failed JS chunk.

## Backup and restore

Set an initial daily recovery point of 24 hours and rehearsal recovery-time target of four hours. These targets need a timed restore drill. On the single-node setup, take a brief quiet window for mutually consistent DB and media snapshots. Keep the encrypted private object-store copy off the instance. Enable bucket public-access blocking, encryption and versioning. Grant the backup identity access to a narrow backup prefix and restrict restore rights to authorized operators. Avoid exposing the evidence archive through a public CDN.

On the **correct** host, verify the Compose project and production volumes, then take a maintenance snapshot. The shell function is the deployment alias for that environment, with its actual project name and env file.

```bash
(
  set -e
  umask 077
  mkdir -p backups
  stamp="$(date -u +%Y%m%dT%H%M%SZ)"
  trap 'dc up -d --wait' EXIT
  dc stop edge api
  dc exec -T postgres sh -ec 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc --no-owner --no-privileges' > "backups/$stamp.pgdump"
  dc run -T --rm --no-deps --user 0 --entrypoint tar api -C /srv/truepack -czf - media evidence > "backups/$stamp.media.tgz"
  dc up -d --wait
  trap - EXIT
)
```

Stop on backup errors, explicitly restart the services, and alert the operator. Encrypt the dump and tar with the approved backup recipient before copying to storage. Confirm the remote objects, sizes and checksums and remove temporary unencrypted staging copies after verification. Define expiration and deletion for backups in the pilot retention policy. On a managed database, use the provider’s protected point-in-time recovery and a compatible PostgreSQL client for logical exports. Capture media with the same maintenance cutoff. Never copy production user or evidence data into developer or CI instances.

For a restore drill, prepare a new isolated project and empty database with the app role. Decrypt and verify checksums. Use `pg_restore --exit-on-error --no-owner --no-privileges` into the empty database as the application role, then extract the corresponding media archive into its isolated API volumes preserving ownership and modes. Use compatible PostgreSQL client and server versions. Start the same app image, rerun system and migration checks, and sample account access, provider records, evidence authorization and analytics totals. Record restore time and oldest recovered timestamp. Maintain separate protection and rotation for database, mail, Django signing and backup keys.

## Monitoring and recurring operations

- Probe `/api/v1/health/` from outside the host. Compose checks `/internal/readyz/` on the private application network. The liveness route only tests the process. Alert on persistent non-200 responses, growing 5xx rates, repeated worker restarts, stale backups, disk above 75% and memory pressure.
- Use Docker’s bounded local log driver and the application’s structured request IDs and route templates. Give log access to operators. Avoid logging URLs, bodies, credentials or private evidence at the edge and in monitoring integrations. Review usage and set retention before forwarding logs.
- Run `manage.py clearsessions`, `manage.py prune_request_budgets`, and `manage.py prune_analytics` daily at low traffic from a host scheduler. Schedule the backups separately and verify failures reach the named on-call contact.
- Review dependency advisories regularly. Rebuild images after relevant system updates. Re-evaluate VPS sizing after measuring peak traffic, PostgreSQL queries, media growth and backup recovery. Continue storing live gallery and evidence files on the dedicated encrypted volumes until a measured need justifies private object-backed live media.
