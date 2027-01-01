# Solver Recommendations — Phase 7 (implementation validated; awaiting review)

- Target: `mukundacity-glitch/fpl-site`, temporary branch `solver-recommendations-p7`, based on application branch `vercel-python-preview` at `8c3d96133513ff18839d5aebd4282c0aee86a1ff`.
- Scope: Optimize/Team Planner recommendation payload only. Preserve page structure, graphics, layout, assets, forecast producer, MY-FPL-DATA, and the separate main/data branch.
- Existing preview research engine already supplies roll/transfer/hit decisions, whole-squad counted-XI scoring, captain/vice, chip-history handling, sensitivity, and mini-league rival overlays.
- Phase 7 work: expose legal, affordable marginal buy/sell rankings from the existing bounded whole-squad candidate search; add structured action/captaincy/chip rationale; keep expert/elite benchmark explicitly unavailable unless a verified source exists. Do not label mini-league rivals or official ownership as expert picks.
- Evidence constraints: no fabricated risk probabilities, no claim of calibrated expert consensus, no change to canonical forecasts or underlying scoring equations. Preserve the existing research/shadow-only validation status.
- Baseline preview app file SHA: `3db2aed7aca3d8a0794ecf4e73ea57a0a65deedc`; decision engine SHA: `b8d81a90ef041512b2c473eb8cf311ce8cfd66a1`.
- Status: `solver_recommendations.py` and `tests/test_solver_recommendations.py` are committed (`195a2220`, `d42ba800`). `FPL_VORTEX_9_1_0.py` now attaches the structured Phase 7 payload to `planner_paths` and ranks the existing candidate list by legal whole-squad marginal gain for the selected outgoing player (`1b4ef69e`). A follow-up aligns the captain/vice payload to the exact displayed route scorer (`9a83ed25`, `60b0fef1`) and adds a regression test (`99e521c0`). The existing UI structure and styling are unchanged. Initial preview CI run `53084575263` executed 210 tests and exposed two defects: the captaincy test incorrectly required the captain to remain in the opening squad after a legal transfer, and the Home presentation patch used an exact `tpCandidateRows` anchor. The test now checks the selected route squad; `home_pitch_matrix.json` was synchronized to the new renderer while preserving its existing visual replacement. Fix commits: `1791b324` and `cde1e148`. Latest preview run `53084891092` passed on PR head `216062d9f1c4418db9ec0cd53ff44a1c3b0ad88b`: 211 tests, 22 skipped; hosted JavaScript parse; Chrome PNG export; Rival Tracker browser interactions; Player Insights browser interactions. Security scan `53084891138` passed on the same head. Vercel preview check passed and deployment was reported Ready. Shared mathematical release check was skipped as expected (no MY-FPL-DATA changes).
- Next step: obtain a code review against the current PR head and owner approval. Re-run all required checks after any review fix. Merge only after no blocking findings; production promotion/deployment remains a separate release decision.

---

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
