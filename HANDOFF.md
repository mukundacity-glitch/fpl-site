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

## Open items
1. Live protected preview still needs a matching READY deployment check after merge.
2. Forecast accuracy is not backtested on the owner's real team.
3. FPL Data engine pin remains the previously verified commit; new hub distribution/EO fields are consumed when present.

## Next step
Review the pull request against `vercel-python-preview`, then verify the protected preview after deploy.

## Decisions and notes
- Work on `vercel-python-preview`; follow AGENTS.md.
- User-facing math hub name is FPL Data.
- Canonical FDR colours are unchanged.
- scipy/HiGHS is optional and not added to the Vercel bundle.

## Auto log
<!-- AUTO -->
Updated: 2026-12-25 13:30 UTC on `cursor/fpl-optimizer-premium-a722`

Files in this commit:
- pending

Previous commits:
- 789770c chore: incorporate owner handoff and transfer-search shortlist
<!-- /AUTO -->
