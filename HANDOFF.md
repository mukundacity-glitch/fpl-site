# Handoff: read first, keep current

## Current task
Finalize the FPL optimizer and web app on `vercel-python-preview`, backed by FPL Data.

## Status (2026-12-25)
- Autosubs, joint chips, marginal pools, selling prices, scenario hits, FPL Data integrity, and semantic light/dark UI are in place.
- Bench GK EV uses starter P(M==0) × bench xPts and collapses when starter P(M≥60) > 0.85.
- Nailed premium keepers do not trigger £4.0m → £4.5m+ bench-GK upgrades.
- Optional HiGHS MIP rerank runs only when scipy/highspy is already installed; Vercel keeps the pure-Python path.
- Plans use CVaR, continuity/hysteresis, rank posture, and mini-league rival modeling with rank-tier EO fallback.
- Compare Plans shows rival swing, gain/hold probability, CVaR, captain coverage, and differential coverage when rivals are loaded.
- Unit tests: 178 passed, 19 skipped.
- Solver reads FPL Data 4-bin minutes when present and falls back to appearance / 60+ probabilities on older snapshots.
- Price outlook uses FPL Data `price_change_signal` when present. Congestion and set-piece fields are passed through without a local xPts rewrite.
- An edition older than 8 hours stays available with an explicit stale diagnostic.
- Unit tests: 185 passed, 19 skipped. Candidate parity, Rival Tracker, and share browser checks passed locally.

## Open items
1. Candidate-parity failed because the engine refuses a bank 12 hours after capture. The bridge now reopens that verified edition until the deadline and marks it stale.
2. Live protected preview still needs a matching READY deployment check after merge.
3. Forecast accuracy is not backtested on the owner's real team.
4. MY-FPL-DATA PR #50 is merged at `69f2444`. The live GW17 export does not yet include `scenarios.json`; the site loads that file when the next forecast run publishes it and otherwise keeps the condensed distribution.
5. The Vortex Math engine pin stays `8f41a940` so candidate-parity fixtures remain valid.

## Next step
Push the scenarios bridge, then confirm PR #85 checks.

## Decisions and notes
- Work on `vercel-python-preview`; follow AGENTS.md.
- User-facing math hub name is FPL Data.
- Canonical FDR colours are unchanged.
- scipy/HiGHS is optional and not added to the Vercel bundle.

## Auto log
<!-- AUTO -->
Updated: 2026-12-25 13:29 UTC on `cursor/fpl-optimizer-premium-a722`

Files in this commit:
- FPL_VORTEX_9_1_0.py
- VORTEX_DESIGN.md
- decision_optimizer.py
- home_premium.py
- tests/rival_browser.cjs
- tests/test_optimizer_premium.py
- tests/test_owner_decision_requirements.py
- tests/test_vortex_math_candidate.py
- ui_upgrade/design-system.css
- vortex_math_site.py
- vortex_web.py

Previous commits:
- a9dd577 feat: finish FPL optimizer, FPL Data integrity, and rival-aware plans
- 789770c chore: incorporate owner handoff and transfer-search shortlist
- 1c7c247 Merge tested VORTEX optimizer research and decision safeguards
- f86096b Guard keeper moves and stress-test transfer policy against FT opportunity costs
- c3e448f Freeze first prospective GW17 decision-policy shadow receipt
- 1c21e62 Build research-only counted-squad transfer and chip decision policy
- b4c3ecc Merge verified website mathematical integrity fixes (backend only)
- e370e84 Validate canonical forecast inputs and correct website decision math
<!-- /AUTO -->
