# Blood Bank · Pulse of Life

## Inherited from Codex
- Public home uses a 4.2-second ECG-to-droplet intro (`templates/pulse.html`, `static/introduction.css`, `static/introduction.js`). `Skip intro`, `Escape`, and `Log in` remain available during playback. Same-site navigation, history traversals, URL fragments, and `prefers-reduced-motion` bypass it.
- Sculptural WebP hero artwork (`static/ruby.webp`, 103 KB) and blood-cell backdrop (`static/flow.webp`, 146 KB) respond gently to pointer/touch movement when visible and when motion/data/CPU preferences permit.
- Interactive eight-group ABO/RhD explorer (`templates/home.html`, `static/landing.js`) uses NHS marker descriptions, keeps education separate from stock and clinical decisions, and falls back to server-rendered `?group=` navigation without JavaScript.
- Role portals provide grouped sidebar navigation, a collapsible rail, mobile drawer, breadcrumbs, activity/alert popover, guided multi-step signup and submission review, inline row timelines, profile progress tracking, and server-confirmed feedback.
- Administrator charts aggregate signed ledger movements across 7, 14, or 30 UTC days with keyboard navigation (`ArrowLeft`/`ArrowRight`/`Escape`), stock-group selection, day drill-down, and a touch-friendly daily totals list.
- Backend preserves server-rendered Django 5.2 LTS architecture, owner scoping, transactional guarded stock transitions, `session_epoch` revocation, idempotency UUID tokens, CSRF protection, CSP/Permissions-Policy headers, and rate limiting.

## Independently Verified (Handover Audit & QA)
- **Django checks & migrations:** `check` passed (0 issues), `makemigrations --check --dry-run` clean, `migrate --check` clean.
- **Deploy checks:** `manage.py check --deploy` produced only the 2 expected HSTS opt-in warnings (`security.W005`, `security.W021`) by default, and 0 issues with `BANK_HSTS_SUBDOMAINS=1` and `BANK_HSTS_PRELOAD=1`.
- **Code quality:** `ruff check --select E4,E7,E9,F,I`, `ruff format --check`, and `pip check` all passed (22 Python files formatted).
- **Full regression suite:** **42 passed, 0 failed** (`bank.tests` 22, `bank.test_interaction` 6, `bank.browser` 14) with `CHECK_AXE=1` (zero reported `axe-core` violations across WCAG 2.0/2.1/2.2 A/AA tags on all 19 page/role routes) and 9-viewport layout/overflow sweep (320px to 1920px).
- **Live browser & visual audit:** Verified desktop/mobile intro, hero, explorer, auth flows, role dashboards, inventory hover/filter, mobile drawer, JS-disabled completion, and reduced motion. Confirmed zero stray secrets or databases outside `.local/`.
- **Healthcare accuracy:** Verified ABO and RhD marker descriptions against NHS guidance; confirmed clear separation between educational content and operational stock/approval workflows.

## Fixed During Handover
1. **Chart baseline dot alignment (`static/portal.css`):** Excluded `.plot a` from the generic `a:not(...)` rule whose specificity `(0,1,2)` overrode `.plot a` `(0,1,1)`, restoring `display: grid; align-items: end` so zero-activity day dots sit directly on the chart axis instead of floating at 50% height.
2. **Chart layout regression guard (`bank/browser.py`):** Added a computed-style assertion in `test_ledger_keyboard_and_filter` verifying `.plot a` stays `display: grid` and `align-items: end`.
3. **Clean form labels (`templates/fields.html`):** Rendered `<label for="...">` with `field.label` instead of `field.label_tag` to remove trailing colons across floating login labels, guided signup, password forms, and portal forms.
4. **Authenticated error return link (`templates/error.html`):** Directed signed-in users hitting 403/404 pages to `/dashboard/` (`Back to overview`) instead of the public homepage.
5. **Minor cleanup (`static/motion.css`, `bank/views.py`):** Removed duplicate `dialog.closing` and `@media (prefers-reduced-motion: reduce)` blocks from `static/motion.css`, and skipped building the `alerts` queryset inside `shell()` on `/dashboard/` (where the view provides it directly).
6. **Refreshed visual baselines & captures:** Updated `docs/screenshots/admin.png` plus the six synthetic demo recordings and tour screenshots with `CAPTURE_DEMO=1` to reflect the fixed chart dots and colon-free form labels.

## Files Modified in Handover
- `static/portal.css`
- `static/motion.css`
- `templates/fields.html`
- `templates/error.html`
- `bank/views.py`
- `bank/browser.py`
- `docs/TEST_REPORT.md`
- `PROJECT_STATE.md`
- Refreshed captures under `docs/screenshots/` and `docs/recordings/`

## Screenshots & Recordings
- Screenshots: `docs/screenshots/` (31 PNGs including `home.png`, `home-mobile.png`, `admin.png`, `donor.png`, `donor-mobile.png`, `patient.png`, `portal-admin.png`, `inventory-hover.png`, `sign-in.png`, `signup-password.png`, `signup-review.png`, `donation-review.png`, `alerts-*.png`, `tracking-*.png`, `intro-*.png`, `mobile-menu.png`).
- Recordings: `docs/recordings/` (`intro-desktop.webm`, `intro-mobile.webm`, `inventory.webm`, `mobile-navigation.webm`, `role-portals.webm`, `forms-and-review.webm`).

## Local Preview & Startup
- **Preview URL:** `http://127.0.0.1:8000/`
- **Start server:** `.\local.ps1` (creates/reuses `.local/key` and `.local/demo.sqlite3`, applies migrations, seeds empty demo once, starts loopback server).
- **View synthetic credentials:** `.\local.ps1 accounts` (run under the same Windows account that generated `.local/demo-accounts.dpapi`).
- **Run full tests:** `.\local.ps1 test bank.tests bank.test_interaction bank.browser` (set `$env:CHECK_AXE = '1'` to include `axe-core` WCAG checks).

## Remaining Limitations & Git Status
- `pip-audit -r requirements-dev.txt` ran online during GitHub publication and reported **No known vulnerabilities found**.
- Live SMTP, TLS termination, PostgreSQL multi-worker concurrency validation, non-Chrome browsers, real mobile hardware, and formal assistive-technology audits remain outside local verification (see `docs/KNOWN_LIMITATIONS.md`).
- **Git status:** No `.git` metadata is present in `c:\collegeproject\Blood-Bank-main`. All changes remain local; nothing was committed or pushed.
