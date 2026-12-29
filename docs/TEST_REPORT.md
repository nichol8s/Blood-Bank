# Test report

**42 passed, 0 failed** on the final handover verification run in the Windows project virtual environment (`.venv`). Django ran against a temporary test database. Playwright launched Chrome against an isolated `StaticLiveServerTestCase` instance.

## Coverage and results

| Check | Result | Evidence |
| --- | --- | --- |
| Backend (`bank.tests`) | 22 passed | Signup and hashing, duplicate email, sign-in, POST logout, reset token consumption, password change, throttling, profile edits, disabled sessions (`session_epoch`), CSRF, private responses, permissions, object scope, filters, paging, validation, replay, ownership spoofing, approval/rejection/cancellation, insufficient-stock rollback, manual adjustments, DB constraints, 8-query admin dashboard budget, and 3-worker racing review test |
| Interaction (`bank.test_interaction`) | 6 passed | Signed ledger aggregation across 7/14/30 UTC days, period boundaries and invalid query handling, member-scoped history search and alerts, JS-free blood-group explorer for all 8 groups, final decision enforcement, and JS-free submission/replay workflow |
| Chrome via Playwright (`bank.browser`) | 14 passed | Layout/overflow sweep, visual baselines, keyboard and reduced motion, member tasks, full multi-role workflow, desktop and mobile intro playback, skip/history/reduced-motion bypass, portal motion (collapsible rail, popovers, stock selection, chart hover, drill-down, filters), mobile drawer, guided validation and double-submit guard, role tour, JS-free completion, no intro during ops, and ledger keyboard nav + 320px daily totals list |
| Layout & overflow | 19 page/role combinations × 9 viewports | Horizontal document width and bounding-box checks for controls, headings, tables, sidebars, and dialogs across 320px to 1920px |
| Visual regression | 6 baselines passed | `home.png`, `home-mobile.png`, `donor.png`, `donor-mobile.png`, `patient.png`, and refreshed `admin.png` (after fixing chart baseline dots). RGB delta threshold `< 1.2%` per frame |
| Automated accessibility (`CHECK_AXE=1`) | 0 violations | `axe-core` scanned every route in the layout sweep against `wcag2a`, `wcag2aa`, `wcag21aa`, and `wcag22aa` tags |
| Django checks | Passed | `check` (0 issues), `makemigrations --check --dry-run` (no drift), `migrate --check` (all 4 `bank` migrations applied) |
| Production deploy settings | Passed (2 expected warnings) | Default production settings report only opt-in `security.W005` and `security.W021`. With `BANK_HSTS_SUBDOMAINS=1` and `BANK_HSTS_PRELOAD=1`, `check --deploy --fail-level WARNING` passed with 0 issues |
| Python quality | Passed | `ruff check --select E4,E7,E9,F,I`, `ruff format --check` (22 files), and `pip check` |
| Dependency audit (`pip-audit`) | Passed | `pip-audit -r requirements-dev.txt` ran online and reported: **No known vulnerabilities found** |

The race test starts three workers against two pending requests for the last two units. Two workers attempt the same review. One approval commits, one ledger movement exists, zero units remain, and the other request stays pending.

## Handover fixes verified in this run

- Fixed a CSS specificity collision in `static/portal.css` where `a:not(...)` overrode `.plot a` (`display: grid; align-items: end`), causing zero-activity baseline dots to float in the vertical middle of the activity chart. Added a computed-style regression assertion to `test_ledger_keyboard_and_filter`.
- Updated `templates/fields.html` to omit Django's default trailing colons on form labels (improving login floating labels and guided forms).
- Updated `templates/error.html` to return authenticated users to `/dashboard/` instead of the public homepage.
- Removed duplicate `dialog.closing` and reduced-motion blocks from `static/motion.css`, and skipped constructing `alerts` in `shell()` on `/dashboard/`.
- Refreshed `docs/screenshots/admin.png` plus the six WebM recordings and demo stills under `docs/recordings/` and `docs/screenshots/`.

## Viewports and visual evidence

320 × 568, 375 × 812, 390 × 844, 430 × 932, 768 × 1024, 1024 × 768, 1366 × 768, 1440 × 900, and 1920 × 1080.

| Page | Desktop | Mobile |
| --- | --- | --- |
| Public | [1440 × 900](screenshots/home.png) | [390 × 844](screenshots/home-mobile.png) |
| Donor | [1440 × 900](screenshots/donor.png) | [390 × 844](screenshots/donor-mobile.png) |
| Patient | [1440 × 900](screenshots/patient.png) | Layout sweep |
| Administrator | [1440 × 900](screenshots/admin.png) | Layout sweep |

Recordings: `docs/recordings/intro-desktop.webm`, `intro-mobile.webm`, `inventory.webm`, `mobile-navigation.webm`, `role-portals.webm`, and `forms-and-review.webm`.

## Repeat

```powershell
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

Chrome is the default browser channel. To use Playwright Chromium instead, run `.\.venv\Scripts\python.exe -m playwright install chromium` and set `BROWSER_CHANNEL` to an empty string before running `bank.browser`. For intentional visual baseline updates, set `UPDATE_SHOTS=1` for `test_layout`, inspect the updated PNGs, and unset the variable before rerunning without it.

Production hosting, real SMTP delivery, clinical decisions, non-Chrome engines, real mobile hardware, formal assistive-technology conformance, and a production database remain outside this local test run.
