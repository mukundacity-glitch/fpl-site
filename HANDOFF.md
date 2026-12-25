# Handoff: read first, keep current

## Current task
Allow the active Vercel preview project so the `vercel-python-preview` deployment is not blocked by the app-level 503.

## Status (2026-12-25)
- `vortex_web.py` Preview runtime access now accepts `prj_4a5EcSLCLs7rttuB4hZ3zZMCLOmw` and still accepts `prj_TnVh4fWpTcoLHSsa3JdVspTMscbU`.
- `VERCEL == "1"` and `VERCEL_ENV == "preview"` remain required. Unknown project IDs and non-preview environments still fail closed without `VORTEX_PREVIEW_PASSWORD`.
- `DEPLOYMENT_PREVIEW.md` names `https://fpl-site-git-vercel-python-preview-mukundacity-3793s-projects.vercel.app/` as the active stable preview branch URL.
- Local unit tests: 196 passed, 22 skipped.

## Open items
1. Open a PR targeting `vercel-python-preview` and wait for CI.
2. Live protected preview still needs a matching READY deployment check after merge. Unauthenticated requests currently hit Vercel Authentication first. The previous `ermuku-1848` alias returned HTTP 402 `DEPLOYMENT_DISABLED`.
3. Forecast accuracy is not backtested on the owner's real team.
4. The live GW17 export may still omit `scenarios.json`; the site loads that file when published and otherwise keeps the condensed distribution.
5. The Vortex Math engine pin stays `8f41a940` so candidate-parity fixtures remain valid.

## Next step
Commit, push, open the PR, and watch CI until all checks pass.

## Decisions and notes
- Work on `vercel-python-preview`; follow AGENTS.md.
- Keep both Vercel project IDs so existing tests stay compatible.
- Do not weaken Vercel Authentication or the password fail-closed path.
- User-facing math hub name is FPL Data.
- Canonical FDR colours are unchanged.

## Auto log
<!-- AUTO -->
Updated: 2026-12-25 14:48 UTC on `cursor/allow-vercel-preview-project-bf4e`

Files in this commit:
- DEPLOYMENT_PREVIEW.md
- VORTEX_DESIGN.md
- tests/test_vortex_web.py
- vortex_web.py

Previous commits:
- a40d7ac Keep FPL Data forecasts live with stale fallback and official overlays (#86)
- 72ebc0c Finalize FPL optimizer, FPL Data integrity, and rival-aware plans (#85)
- 1c7c247 Merge tested VORTEX optimizer research and decision safeguards
- f86096b Guard keeper moves and stress-test transfer policy against FT opportunity costs
- c3e448f Freeze first prospective GW17 decision-policy shadow receipt
- 1c21e62 Build research-only counted-squad transfer and chip decision policy
- b4c3ecc Merge verified website mathematical integrity fixes (backend only)
- e370e84 Validate canonical forecast inputs and correct website decision math
<!-- /AUTO -->
