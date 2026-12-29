# Known limitations

## Operational assumptions

This portal is a local administrative demonstration. All inventory figures and account names seeded for demonstration are simulated. Registration does not verify identity, email ownership, blood typing or medical suitability. Users supply their groups. There is no screening engine, compatibility logic, lab confirmation, crossmatching, transport, emergency dispatch, third-party hospital synchronization or stock reservation.

Stock tracks whole counts per group. There is no component, millilitre, product batch, unique bag, expiry, temperature, quarantine or facility dimension. The threshold below five units and submission size limits are demo choices. Approval is a final administrative decision. A ledger correction can change inventory after a mistake. Historical decisions remain attributable.

## Technical boundaries

- SQLite serializes writes. Busy transactions can fail under load. The three-worker test checks that stock and history stay consistent under contention. Validate real throughput, multi-worker locks and recovery with a server database before shared operation.
- The starting folder had no database, migrations or app source. Historical data mapping requires its actual schema, units, decision definitions and a tested reconciliation. Preserve any recovered source and restore copies to isolated storage first.
- Windows DPAPI binds the generated sign-ins to the original user. A password change makes the original password for that role obsolete. A lost credential file requires a local password change through manage.py.
- Local password-reset messages go to the Django console. Live mail delivery, domain ownership, TLS termination, DNS, HSTS enrollment and real identity checks remain outside this preview.
- Administrators can see members’ contact details and shared notes. A deployment handling sensitive records needs documented data minimization, retention, legal review, backups, deletion policy, incident response and independent access review.
- Tests use Chrome on Windows with synthetic data and simulated viewport sizes. Native Safari, Firefox, assistive technology sessions, real mobile hardware, load testing and a formal accessibility review remain open.
- The server runs in a development process bound to the local machine. It can stop on sign-out or restart. Run local.ps1 again to resume.
- Git metadata was absent. Compare with a trusted history and confirm .local/, .venv/, environment secrets and SQLite files are excluded before any future version-control operation.
