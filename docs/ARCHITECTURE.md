# Architecture

## Request path

Django renders HTML using a single app, bank. The project package holds settings, WSGI and route definitions. The application uses Django sessions and CSRF-protected POST forms. There is no separate JSON API or frontend build. Login, password change and recovery extend Django's authentication views. Forms whitelist editable fields. Views scope querysets, select pages and coordinate redirects. Services perform inventory mutations.

| Record | Responsibility |
| --- | --- |
| User | Canonical email, display name, password hash, role, optional group for patients, access flag and session generation |
| Stock | One row per ABO and Rh group. An integer balance starts at zero. |
| Submission | Owner, kind, group snapshot, positive units, submission token, timestamps, terminal decision, reviewer and reason |
| Movement | Signed change, resulting balance, timestamp, actor and reason. An approval references one unique submission. A manual change has a unique token. |

The application protects referenced records with foreign keys. Disabling a member changes access and advances a session generation so enabling the account later cannot reactivate previous browser sessions. Profile edits affect future submissions. Existing entries retain their recorded group. Administrators can inspect account details, activity, decision metadata and movements. Members see entries scoped to their user ID and the reasons shared with them.

## State transitions

Both workflows begin in Pending. The donor submits donations using the group recorded on the account. Donors and patients can request a specific group. No owner or reviewer comes from an editable field.

| Starting state | Action | Actor | Result | Stock |
| --- | --- | --- | --- | --- |
| Pending | Approve donation | Active administrator | Approved | Add units |
| Pending | Approve request with enough stock | Active administrator | Approved | Subtract units |
| Pending | Approve request with too little stock or approve for disabled account | Administrator | Roll back to Pending | Unchanged |
| Pending | Reject with reason | Administrator | Rejected | Unchanged |
| Pending | Cancel | Owner | Cancelled | Unchanged |
| Approved, Rejected or Cancelled | Any further decision | Any | Denied | Unchanged |

A decision updates only a pending row. Approval checks active account access, updates stock with a database expression guarded by sufficient units, then inserts a movement inside the same atomic transaction. A failed condition, ledger insert or validation rolls back the entire transaction. A unique source prevents a second ledger entry for the same submission. A manual adjustment takes a signed change and reason, then uses the same stock write. The application offers no movement editing or deletion. Reconcile each balance against the sum of its movement deltas from zero. Record any correction as a new explained adjustment.

A hidden per-form UUID protects retries. Intentionally opening another form produces a distinct identifier. Two legitimate submissions can have identical field values. The operator can reject duplicates with an explanation. Quantities in a pending entry are never reserved.

## Storage and migrations

The four bank migrations establish the schema, seed the eight empty groups, allow an undecided reviewer and date in model validation, and add session revocation. The group seed uses get-or-create. Its reverse preserves existing group rows. The remaining auth, session and content type migrations ship with Django. No legacy database or application migration chain was present in the original folder.

SQLite uses immediate write transactions and a ten-second timeout. Only one writer can hold the lock. The condition on the stock update and unique references preserve invariants even when locking fails. The view asks users to check history before retrying a storage error. SQLite ignores row-level SELECT FOR UPDATE. For concurrent deployment, add and test a PostgreSQL backend, driver, constraints, row-lock behavior and backup plan. Validate racing reviews again on that engine.

## Inventory assumptions

- One unit is an abstract integer count in a blood group. The supplied README used units without specifying volume or component. Submissions accept 1 through 100 units. Manual adjustments allow signed changes from 1 through 10,000 in magnitude.
- Balances apply only to the exact recorded group. Empty means zero. Low stock means 1–4 units. The display threshold illustrates operations and carries no clinical meaning.
- Administrative approval updates local inventory. It confers no eligibility, compatibility determination or delivery arrangement.
- History uses UTC, ten rows per page, latest first by default. The overview retrieves five latest submissions, aggregates counts and uses related-object joins to avoid per-row queries.
- A user can review previously submitted entries after a profile update. Correcting a terminal stock mistake requires an explained adjustment. A formal decision reversal workflow would need additional state and approvals.
