# Blood Bank

A server-rendered Django 5.2 LTS web application for tracking blood donations, blood requests, and administrative inventory decisions. Members follow only their own records. Administrators review pending submissions, manage member access, and reconcile stock against an immutable movement ledger.

> **Disclaimer:** This project is an administrative demonstration built with synthetic data only. It does **not** perform clinical screening, blood typing, compatibility determination, crossmatching, transport, or emergency dispatch. It holds **no** clinical, formal accessibility, or production security certifications.

![Blood Bank hero with sculptural droplet artwork and donor/request actions](docs/screenshots/home.png)

## Highlights

- **Cinematic ECG-to-droplet introduction** — A 4.2-second CSS/SVG heartbeat intro plays on direct visits to the public homepage with live `Skip intro`, `Escape`, and `Log in` controls. Same-site navigation, history traversals, URL fragments, and `prefers-reduced-motion` bypass it automatically.
- **Sculptural artwork & purposeful motion** — Local WebP imagery (`static/ruby.webp`, `static/flow.webp`) responds subtly to pointer and touch movement when in view and when motion, data-saver, and hardware preferences permit. No heavy frontend framework, WebGL, or external font CDN.
- **Interactive ABO / RhD explorer** — Eight-group educational explorer informed by [NHS blood-group marker guidance](https://www.nhs.uk/tests-and-treatments/blood-groups/), supporting keyboard navigation and server-rendered `?group=` fallback with JavaScript disabled. Educational descriptions remain strictly separate from inventory and clinical decisions.
- **Role-specific portals** — Dedicated **Administrator**, **Donor**, and **Patient** workspaces featuring grouped sidebar navigation, a collapsible rail, accessible mobile drawer, breadcrumbs, activity/alert popover, guided multi-step signup and submission review, inline status timelines, and server-confirmed feedback.
- **Inventory & request management** — Transactional guarded stock updates prevent negative inventory and duplicate effects under concurrent requests. Administrators review pending entries with required rejection reasons, inspect signed UTC movement logs, filter by blood group/date/reason, and record explained manual adjustments.
- **Responsive design** — Verified across 9 viewport widths from `320px` to `1920px` with responsive record cards, accessible filter bars, keyboard-navigable 7/14/30-day UTC ledger charts, and a touch-friendly daily totals list.

## Screenshots

![Administrator overview showing simulated inventory and ledger activity chart](docs/screenshots/admin.png)

| Donor portal | Patient portal |
| --- | --- |
| ![Donor overview with request metrics and profile progress](docs/screenshots/donor.png) | ![Patient overview with request history and timeline](docs/screenshots/patient.png) |

| Sign-in screen | Blood group explorer (desktop) |
| --- | --- |
| ![Sign-in card over blood-cell macro backdrop](docs/screenshots/sign-in.png) | ![Interactive eight-group ABO and RhD explorer](docs/screenshots/intro-desktop-explorer.png) |

| Mobile homepage (390px) | Mobile donor dashboard (390px) | Mobile navigation drawer |
| --- | --- | --- |
| ![Mobile homepage hero](docs/screenshots/home-mobile.png) | ![Mobile donor dashboard](docs/screenshots/donor-mobile.png) | ![Mobile drawer navigation](docs/screenshots/mobile-menu.png) |

### Browser recordings (WebM)

- [Desktop intro sequence](docs/recordings/intro-desktop.webm)
- [Mobile intro sequence](docs/recordings/intro-mobile.webm)
- [Role portals & timelines](docs/recordings/role-portals.webm)
- [Guided forms & review flow](docs/recordings/forms-and-review.webm)
- [Inventory selection & chart drill-down](docs/recordings/inventory.webm)
- [Mobile navigation drawer](docs/recordings/mobile-navigation.webm)

## Security architecture

- **Canonical identity & auth:** Email is trimmed, lowercased, and uniquely constrained. Public signup allows only `donor` and `patient` roles. Django password validators, hashing, session rotation, account password changes, and single-use 30-minute reset tokens handle credentials.
- **Strict authorization & scoping:** Admin routes require an active superuser; staff status alone grants no inventory access. Member querysets are owner-scoped (including search filters). Privilege checks are repeated inside service functions.
- **Session revocation:** Disabling or re-enabling a member increments `session_epoch`, preventing pre-suspension sessions from being revived.
- **Integrity & concurrency:** Conditional atomic stock updates (`units >= max(0, -delta)`), unique submission UUID tokens, unique movement references, protected foreign keys, and database `CheckConstraint`s prevent double-processing and negative balances.
- **Web protections:** CSRF enforcement, `POST`-only logout and access mutations, `private, no-store` HTML caching, `SameSite=Lax` sessions, restrictive `Content-Security-Policy`, `X-Frame-Options: DENY`, `Referrer-Policy: same-origin`, `Permissions-Policy`, and per-IP POST throttling on auth endpoints.
- **No public admin or raw API:** No exposed Django admin route, file uploads, cross-origin APIs, or external analytics.

See [docs/SECURITY_REVIEW.md](docs/SECURITY_REVIEW.md) for deployment gates and residual risks.

## Technology stack

- **Backend:** Python 3.13, Django 5.2 LTS, SQLite (local demo with `IMMEDIATE` transactions)
- **Frontend:** Django templates, semantic HTML, modern CSS (variables, grid, native `<dialog>`, view transitions with graceful fallback), vanilla JavaScript, local variable font (`dm.woff2`), SVG icons, local WebP artwork
- **Quality & verification:** `ruff`, `pip-audit`, Django `TestCase`/`TransactionTestCase`, Playwright (Chrome), and `axe-core`

## Windows quick start

Use PowerShell in the repository directory. No JavaScript build step is required.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\local.ps1
```

Open `http://127.0.0.1:8000/`. To display the three generated synthetic demo credentials privately under the same Windows account:

```powershell
.\local.ps1 accounts
```

`local.ps1` generates a random local key under ignored `.local/key`, applies migrations to `.local/demo.sqlite3`, seeds the empty demo once, protects initial credentials with Windows DPAPI, and runs Django on loopback (`127.0.0.1:8000`).

### Independent development database

Copy the variables from `.env.example` into your PowerShell session:

```powershell
$env:BANK_DEBUG = '1'
$env:BANK_DEMO = '0'
$env:BANK_DB = 'db.sqlite3'
$env:BANK_HOSTS = '127.0.0.1,localhost'
$env:BANK_SECRET = & .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(64))"
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8001
```

Password recovery links are printed to the foreground development server console when `BANK_DEBUG=1`. Treat them as secrets.

## Verified test results

| Suite / check | Result |
| --- | --- |
| Backend unit, auth, scoping & race tests (`bank.tests`) | **22 passed** |
| Portal interaction & JS-free tests (`bank.test_interaction`) | **6 passed** |
| Chrome Playwright E2E, motion & responsive suite (`bank.browser`) | **14 passed** |
| Responsive layout & overflow sweep (19 page/role routes × 9 viewports) | **171 checks passed** |
| Automated accessibility (`axe-core` WCAG 2.0/2.1/2.2 A/AA tags) | **0 violations reported** |
| Visual regression baselines (`home`, `home-mobile`, `donor`, `donor-mobile`, `patient`, `admin`) | **6 passed** |
| Django system check & migration drift checks | **Passed** |
| Production deploy check (`manage.py check --deploy`) | **2 expected opt-in HSTS warnings** (0 issues with HSTS flags enabled) |
| Ruff lint & formatting (22 Python files) | **Passed** |
| Dependency audit (`pip-audit -r requirements-dev.txt`) | **No known vulnerabilities found** |

Run the verification commands locally:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\local.ps1 check
.\local.ps1 makemigrations --check --dry-run
.\local.ps1 migrate --check
.\local.ps1 test bank.tests bank.test_interaction
$env:CHECK_AXE = '1'
.\local.ps1 test bank.browser
Remove-Item Env:CHECK_AXE
.\.venv\Scripts\ruff.exe check bank bloodbankmanagement manage.py --select E4,E7,E9,F,I
.\.venv\Scripts\ruff.exe format --check bank bloodbankmanagement manage.py
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pip_audit -r requirements-dev.txt
```

See [docs/TEST_REPORT.md](docs/TEST_REPORT.md) for details, Playwright Chromium instructions, and `axe-core` setup.

## Healthcare & deployment limitations

- **Administrative demo only:** All seeded accounts and inventory counts are simulated. The portal tracks whole-unit integer counts per blood group without volume, component type, batch/bag ID, expiry, quarantine, temperature, or facility fields.
- **Not for clinical use:** There is no medical screening, typing, crossmatching, compatibility engine, reservation system, hospital sync, or emergency dispatch.
- **Not certified:** Automated `axe-core` scans and local security controls do not constitute formal WCAG conformance certification or a production security audit.
- **Before any real deployment:** Disable `DEBUG` and `DEMO`, supply a secret manager key (50+ chars), configure exact `ALLOWED_HOSTS`, TLS, HSTS (opt in to subdomains/preload deliberately), SMTP, PostgreSQL (and re-run concurrency tests), shared rate-limit caching, backups, monitoring, email verification, admin MFA, and legal/privacy review.

## Documentation

| Topic | Document |
| --- | --- |
| Current project state & handover record | [PROJECT_STATE.md](PROJECT_STATE.md) |
| Models, state transitions & concurrency | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| Visual system & interaction patterns | [docs/DESIGN_SYSTEM.md](docs/DESIGN_SYSTEM.md) |
| Security review & deployment gates | [docs/SECURITY_REVIEW.md](docs/SECURITY_REVIEW.md) |
| Full test report & repeat commands | [docs/TEST_REPORT.md](docs/TEST_REPORT.md) |
| Reconstruction & audit history | [docs/AUDIT_REPORT.md](docs/AUDIT_REPORT.md) |
| Operational & technical boundaries | [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) |

## Provenance & license

Based on the original upstream repository credited to [Sumit Kumar's bloodbankmanagement](https://github.com/sumitkumar1503/bloodbankmanagement). The original [MIT License](LICENSE) is preserved. Local DM Sans font files include the SIL Open Font License under `static/DM-LICENSE.txt`. Blood-drop and red-cell artwork were generated for this project and optimized as local WebP assets.
