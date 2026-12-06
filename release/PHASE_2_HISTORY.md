# Phase 2 — independent history

Original immutable bytes live in data/historical_archive. Source-index entries
record the repository, exact original commit and Git blob hash. The imported
Phase 12 seed was committed before the official GW13 deadline; its 43 unavailable
xPts are retained. Its release flags remain research-only. TypeScript snapshots
are a different model family and never contribute to Phase 12 averages.

The independent SQLite database is rebuilt deterministically from verified local
files (no persistent Vercel filesystem or paid database required). Use:

    python3 historical_archive.py --database /tmp/vortex-history.sqlite --report /tmp/vortex-history-validation.json

The validation report records SHA256 for every source file and separately lists
any quarantined alternate-model records. Database tables preserve original
model/season/GW/snapshot and fixture identities. Actual observations are separate
from forecasts. Source-specific FDR values are archived, never used to override
approved active FDR. Latest valid whole snapshot per settled week and exact model
version determines the historical average; coverage includes missing weeks and
null values. Player id AND official player code must match before display.

Incremental intake: scripts/refresh_historical_archive.py pins the public source
tree, validates blob bytes, rejects all replacements and rolls back a failed
intake. The scheduled workflow opens a separate draft PR for new data, never
auto-merges, never promotes production and never writes to source repositories.
GitHub schedules require the workflow on the default branch; this preview-branch
change does NOT activate the schedule. Default-branch installation must be
reviewed against the Phase 1 deployment gate. Private Phase 12 automation remains
blocked on a proven pre-deadline producer/export receipt; do not use public
TypeScript estimates as a substitute. No credentials were added.

Data sources: official FPL API, FPL-Core-Insights (https://github.com/olbauday/FPL-Core-Insights),
Vaastav (https://github.com/vaastav/Fantasy-Premier-League), and the user's original
VORTEX repositories. Preserve provider attribution and original source manifests.

Scope of validation: real seed, copied forecast/outcome files, match history and
official observation archive. Search inventory included original repository
main branches, selected archive/backup branches, release listings, and workflow
artifact listings; artifact contents and all historical branches are not yet
exhaustively inspected. A missing snapshot is not inferred or regenerated.

Phase 1 release gate remains NO-GO pending production/rollback verification.
No production changes, no protected branch deletion. Phase 2 is pending CI,
authenticated preview verification, remaining source/artifact review and
activation of scheduled/Phase 12 ingestion.

The real-data CI found 92 COVID-resumption match records in 2019/20 carrying original provider round labels 39–47. The normalized database preserves all matches and the original labels, but leaves the official FPL GW mapping null until verified; these records are excluded from gameweek-based averages. The source CSV is unchanged.

CI uncovered four legitimate same-date/model snapshot names shared by adjacent gameweeks. The database now includes the gameweek in the archived snapshot identity. Original names, model values and source checksums are unchanged. A regression requires all 41 alternate-model snapshots to validate without quarantine.
