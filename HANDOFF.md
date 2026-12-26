# Local forecast compatibility review · 2026-12-26

This local branch is based on vercel-python-preview at 917070c. No push or deployment was requested. Keep the separate main-based EV solver changes on their own branch.

The reader accepts bounded forecasts up to 180 MB decoded and uses the published reconciled tables for the verified DEFCON edition. It checks captured history, fixture identity, team probabilities and player point and minute totals. Older editions and manual scenarios continue to use the pinned engine. The minutes feasibility check allows floating-point error up to 1e-12 for the probability ordering.

All 204 tests passed with the pinned engine and archived GW16 inputs. Hosted JavaScript parsed successfully. An offline GW17 replay of source 7a9e8cf agreed with the main reader for 686 players over ten weeks. This verifies compatibility only. Before release, recheck the serving branch, current receipt, response time and memory on a staging deployment.

# Previous handoff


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
Updated: 2026-12-26 11:03 UTC on `codex/preview-forecast-compatibility`

Files in this commit:
- tests/test_reconciled_edition.py
- vortex_math_bridge.py
- vortex_math_site.py

Previous commits:
- 917070c Fix Insights loading and dashboard performance (#92)
<!-- /AUTO -->
