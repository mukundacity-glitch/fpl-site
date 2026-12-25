# Handoff: read first, keep current

## Current task
Make the site take all its maths from MY-FPL-DATA.

## Status (2026-12-25)
- Checked by reading code: main xPts, xMins, xG, FDR and clean sheets come from MY-FPL-DATA.
- MY-FPL-DATA edition (GW17, calculated 2026-12-24 23:00 UTC): checksum and row counts match, player rows complete.
- Not yet done: live site test.

## Open items (nothing below changed yet)
1. `fallbackPlayerDb()` in FPL_VORTEX_9_1_0.py invents xPts/xMins when `/api/players` fails.
2. `ownershipEoEstimate()` and ownership trend are local formulas.
3. `site_market.py` tries this repo's `fpl_fdr` feed before the MY-FPL-DATA model.
4. Price pressure is a local estimate.

## Optimiser work (2026-12-25)
- Fixed in decision_optimizer.py: player shortlist now keeps two per GBP 0.5m price step; Wildcard/Free Hit draft now improved by single swaps.
- Tests: 140 passed, 19 skipped. Test squads were generated, not the owner's. Forecast accuracy not backtested.
- Open: chips are never the headline unless the plan reaches GW19/38 (deliberate rule, owner to decide). Target/recommendation lists not audited.

## Next step
Run the optimiser on the owner's real team. Also waiting on approval to remove item 1.

## Decisions and notes
- Work on `vercel-python-preview`; follow AGENTS.md.

## Auto log
<!-- AUTO -->
Updated: 2026-12-25 13:08 UTC on `cursor/fpl-optimizer-premium-a722`

Files in this commit:
- .githooks/pre-commit
- AGENTS.md
- CLAUDE.md
- GEMINI.md
- decision_optimizer.py
- scripts/handoff.py
- tests/test_optimizer_search_gaps.py

Previous commits:
- 1c7c247 Merge tested VORTEX optimizer research and decision safeguards
- f86096b Guard keeper moves and stress-test transfer policy against FT opportunity costs
- c3e448f Freeze first prospective GW17 decision-policy shadow receipt
- 1c21e62 Build research-only counted-squad transfer and chip decision policy
- b4c3ecc Merge verified website mathematical integrity fixes (backend only)
- e370e84 Validate canonical forecast inputs and correct website decision math
- c4eba7e UI/UX v7: desktop side rail, chip fixes, skip link
- 7001587 Merge pull request #77 from mukundacity-glitch/fix/home-market-header-pitch-dec20
<!-- /AUTO -->
