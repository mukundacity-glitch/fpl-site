# Shared MY-FPL-DATA mathematics — first website integration candidate

This is a code-distribution change of the unchanged V5 website incumbent,
not a predictive model upgrade or a selection of V5 for all consumers.

The locally bundled module in shared_math/v5.py is the exact upstream
MY-FPL-DATA mathematical release identified by shared_math/release.json.
The application imports it directly. No forecast artifact, central prediction
service, runtime cross-repository download, extra Python dependency or new API
is introduced. The bundled release is immutable: change formulas only in
MY-FPL-DATA, then update the release pin and reproduce parity tests.

The existing site FDR context, optional V3 reader, local/manual xMins modes,
website graphics, optimization, scheduling, Vercel configuration and data
branch are unchanged. The standalone local site still uses only stdlib;
deploy or copy the existing repository files including shared_math/.

The new PR-only verification job independently reads the exact pinned
old site source and exact hub source, checks that the rest of the app is
unchanged, then runs both real build_pool implementations on the same fresh
official inputs and canonical FDR context, with no network calls inside the
two compared calculations. Manual/detailed cases use explicitly synthetic
history for coverage. Existing preview and security checks remain required.
No active model or stable protected deployment changes until validation.
