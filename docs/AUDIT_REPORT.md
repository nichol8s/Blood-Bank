# Local audit and change record

## Baseline

The supplied folder contained .gitignore, LICENSE, manage.py, README.md and requirements.txt. Git status and remote discovery reported a missing repository. The README referenced screenshots hosted upstream. No local server pages were available to capture.

The launcher's settings package, app directories, models, database, migrations, templates, assets, form handling and tests were absent. The bare python command was unavailable on PATH. The Windows launcher found Python 3.13. The first baseline check failed importing Django. A second check after installing Django into .venv failed importing the missing project settings package.

The previous requirements selected Django 3.0.5, old support packages, widget tweaks and an unpinned Gunicorn. Django 5.2 LTS supports the installed Python version. The dependency set now uses pinned framework and runtime packages. Framework templates and native form widgets cover the UI.

## Implementation history

| Finding | Work completed |
| --- | --- |
| Local starter missing the business implementation | Rebuilt the Django project and all three role flows using the README. Preserved the launcher, MIT attribution and documented outcomes. |
| README described deleting people and directly changing balances | Added reversible sign-in controls, protected references and a ledger with signed changes, reasons and actors. |
| Source lacked unit, retry and decision rules | Defined a whole-unit count, a single terminal decision per record, guarded stock writes and form replay detection. |
| No authentication settings to reuse | Implemented role constraints, signup, session authentication, recovery, profile management, validation, throttling, object scoping and POST protections. |
| No public pages or local screenshot assets | Built responsive server-rendered pages and captured Chrome baselines with simulated records. |
| First verification failures | Fixed pending record validation, profile field updates and cancellation form binding. Corrected live-test fixture seeding after database flush and moved synchronous ORM calls outside Playwright's running event loop. |
| Development dependency advisory | Removed Pillow from browser testing. Chrome now compares screenshots directly. Repeated the dependency scan against the revised requirements. |

## Scope of changes

The supplied README and requirements were rewritten. Ignore rules now cover databases, caches, the virtual environment, secrets and demo files. The existing launcher received formatting. LICENSE retains its supplied text. New files include the settings and routing package, bank app and migrations, local launcher, environment example, development dependencies, templates, static assets, tests, reports and screenshot baselines.

The application code and database represent a reconstruction from documented behavior. The missing runtime prevented a code-level comparison, a before screenshot, a timing baseline or historical data conversion. The local project was used throughout. No upstream checkout, repository initialization, commit, push or deployment was performed.

For the support window, see the [Django release schedule](https://www.djangoproject.com/download/). The [Python compatibility matrix](https://docs.djangoproject.com/en/5.2/faq/install/) covers Python 3.13. The [Django security archive](https://docs.djangoproject.com/en/5.2/releases/security/) tracks framework security patches.

