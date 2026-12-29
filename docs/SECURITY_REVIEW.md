# Security review

## Environment boundary

The demo binds to 127.0.0.1 and uses three synthetic accounts. The launcher sets BANK_DEBUG and BANK_DEMO to 1, stores a random signing secret under .local/key and chooses .local/demo.sqlite3. The seed command checks debug mode, the demo flag and the resolved connection path. It refuses an unrelated populated database. Generated passwords use a cryptographic random source. Django stores salted hashes in the database. Windows DPAPI protects a separate, recoverable copy of the initial sign-ins for the current Windows user. Run `.\local.ps1 accounts` privately. Anyone with access to that Windows account can recover them.

Restrict access to the project directory. Protect the local secret, database, server output and credential file. The gitignore excludes those local artifacts. The development console can display reset links. The development preview uses HTTP over loopback with debug enabled. Enter synthetic values only.

## Application controls

| Area | Implemented behavior |
| --- | --- |
| Identity | Email is trimmed, lowercased and uniquely constrained. Signup restricts roles to donor and patient. Password validators, hashing, session rotation, account password changes and single-use reset tokens use Django authentication. |
| Permissions | Administrator routes require an active superuser. Members see owner-scoped querysets. Decisions and adjustments repeat privilege checks inside the service. Staff status alone grants no inventory access. |
| Data integrity | Conditional pending updates, unique submission tokens, movement references, stock guards, protected relationships and atomic writes prevent repeat effects. Manual changes require a reason. |
| Session protection | One-hour session age, session generation on access changes, POST logout, CSRF middleware and secure production cookies. HTML responses request private, no-store handling. |
| Input and output | The server validates quantities, group choices, profile fields, role choices and decisions. ORM expressions bind values. Django escapes record text. Trusted form help markup comes from application and framework definitions. There are no file uploads, public inventory feeds, cross-origin APIs or public Django admin routes. |
| Browser policy | Same-origin assets, a restrictive content security policy, frame restrictions, referrer policy and camera, microphone and location restrictions. Local assets avoid external font or analytics requests. |
| Abuse controls | Per-process, per-client-address POST counters run in five-minute windows. Sign-in allows 15 attempts, signup 10 and reset initiation 5. Password recovery gives the same completion page for known and unknown emails. Recovery links expire after 30 minutes. |
| Data minimization | Display name, login email, role, blood group and operational quantities support the workflow. Decision reasons can be viewed by the submitting member. Keep identifiers, diagnoses and treatment information out of reasons. |

## Deployment gates

1. Supply BANK_SECRET from a secret manager with at least 50 random characters. Set BANK_DEBUG and BANK_DEMO to 0. Supply BANK_HOSTS as a comma-separated list of exact controlled names. Keep .local/ outside the web root.
2. Serve HTTPS end to end. Restrict the WSGI process to trusted infrastructure. If a proxy terminates TLS, configure the actual trusted proxy scheme forwarding in settings and strip caller-controlled forwarding headers at the edge. Verify real redirects, host validation and CSRF before public access. Restrict the reverse proxy to serving collected public static assets and forwarding application requests.
3. Configure BANK_SMTP_HOST, BANK_SMTP_USER, BANK_SMTP_PASSWORD and BANK_FROM. The backend uses STARTTLS on port 587. Verify sender delivery and avoid logging reset links, cookies, POST bodies, personal searches and reset paths. Configure an appropriate operating system account and encrypted backups. Test recovery with a separate staging key and synthetic accounts.
4. Use a shared atomic rate-limit cache and an ingress policy that identifies the real client through trusted proxies. Configure a transactional database appropriate to the deployment, restrict credentials, test restore and repeat concurrency testing. Establish independent audit retention, administrator MFA, email verification and monitoring.
5. Run the production-mode check below with environment variables already set. The current default policy sends one year of HSTS for the current host in secure mode. Only opt into subdomain coverage after confirming every subdomain supports HTTPS. Preload requires a separate deliberate domain-owner decision. The optional BANK_HSTS_SUBDOMAINS and BANK_HSTS_PRELOAD flags accept 1. Enabling the header flag alone does not register a domain for preload.

```powershell
.\.venv\Scripts\python.exe manage.py check --deploy
.\.venv\Scripts\python.exe manage.py migrate --plan
.\.venv\Scripts\python.exe manage.py collectstatic --noinput
```

The production-default check reported security.W005 and security.W021. A separate configuration-only run enabling both HSTS options passed with warnings treated as errors. No domain was configured or submitted. Review the [Django deployment checklist](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/) and [release information](https://www.djangoproject.com/download/) during maintenance.

## Residual risks

Email ownership is self-declared at signup. Duplicate registration can reveal email availability. The reset endpoint uses a generic response but synchronous mail can leak timing. In-memory limits reset on process restart. Access and profile edits do not have a full independent audit log. Django sessions, the SQLite database and console recovery messages require host-level protection. Direct database administrators could modify history. Production use would require independent review of privacy, threat modeling, retention, resiliency, operational policy and relevant legal obligations. No compliance certification is claimed.
