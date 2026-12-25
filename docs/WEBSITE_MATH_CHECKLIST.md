# Website mathematical integration checklist

Scope: application continuation branch `vercel-python-preview` only. Preserve the exact website HTML, CSS, JavaScript, layout, graphics, branding, deployment settings, workflows and published data. MY-FPL-DATA and all other repositories remain read-only.

## Verified interface and completed corrections

- [x] Pin the canonical Vortex Math package by exact commit and independently verify the full package inventory and individual SHA-256 digests in `vortex_math_bridge.py`. Existing preview pin is `8f41a94074d2eefc5ba7ccd84d2ee0dfaa0ea62a`; not the latest research challenger and not a production release.
- [x] Fetch one immutable MY-FPL-DATA main ref for the draft forecast, receipt, and required archive. Require matching source, run, checksums, season, deadline, official IDs, and eight-hour forecast freshness. Team forecasts validate the club snapshot as well as official kickoff and fixture IDs.
- [x] Player distributions: xPts/xMins, xG/xA, xGI, scoring components, CS and DEFCON are passed through from the shared canonical engine, including manual minutes scenarios. Never add DEFCON or deductions again. No local V3/V5 fallback in the preview runtime.
- [x] Team goals, CS, FDR, and W/D/L: preserve exact canonical values on Home, forecast matrices and fixture insights. Market quotes are a separately labeled observational source; when unavailable, use canonical model projections (not fake odds).
- [x] Blank versus pending semantics: known blank is numeric zero; unknown, out-of-window, negative invalid minutes, duplicate player IDs and ambiguous coverage cannot enter decisions. Duplicate team-fixture sides are rejected.
- [x] Captaincy: choose the maximum unconditional canonical xPts among starters. Do not apply a second minutes multiplier. Use selected-GW xMins only to break xPts ties; choose a distinct vice-captain.
- [x] Starting XI, bench, squad uniqueness, club/position and budget rules: choose legal XI + captain contribution; protect against duplicate players. Keep bench order and legal formations.
- [x] Transfers: prefer retained free transfers and fewer transfers when counted points tie; compare the final search result against a legal no-transfer baseline; refuse an unnecessary points hit. Preserve the original selling price until the player is sold, then use the fixed future price scenario. Full atomic multi-transfer replay validates combined budget and final club caps rather than silently skipping part of a move.
- [x] Transfer and chip search: underlying xPts are canonical; algorithms remain local decision logic. Reproducible local search and explicitly non-calibrated sensitivity analysis; no invented score distribution.
- [x] Minutes-event coherence: detect infeasible xMins / appearance / 60+ combinations; retain canonical xPts for research decision comparisons, withhold unusable probability for eligibility, never misrepresent appearance as start probability. Add diagnostic counts to the existing model-status response.
- [x] Price and availability: distinguish official observations and transfer-flow heuristic from forecasts; no fabricated calibrated price-change probability.
- [x] Exact graphics/layout preservation: no edits to presentation assets or embedded HTML/JS/CSS. Same embedded frontend SHA-256 as pre-change basis.

## Current source verification (immutable capture)

MY-FPL-DATA main `9135f6f6ffd7742e3453c86ae990a7c0987cbb3f`; provider `327743f461394c424ea025b48261361435ffebbe`; calculated 2026-12-24 23:00:04 UTC; GW17 deadline 2026-12-26 11:00 UTC. Verified offline against the exact producer artifacts and current archived official identifiers, not a live website request:

- 686 players x 5 GWs = 3,430 complete player-weeks, exact xPts/xMins/xG/xA agreement with the pinned V6 library.
- 100 team-fixture sides, exact FDR/goal/CS/WDL agreement.
- 265 infeasible fixture-minute/event combinations identified across the five-gameweek data. These are upstream research issues, not permission to change or repair canonical mathematics locally.
- The source forecast receipt names incumbent V3 player and V1/V2 team selections; the preview replays pinned V6 candidate player mathematics. Neither the incumbent draft receipt nor an isolated V6 candidate constitutes production approval.

## Remaining gates (not marked complete)

- [ ] Release the canonical V6 production engine only after the hub's explicit promotion criteria, prospective shadow validation, checked receipt and approved pin. Do not import archived V1-V5 formulas, switch to unpublished Phase 3 probabilities or edit MY-FPL-DATA here.
- [ ] Use coherent joint player/fixture event distributions for appearance/start/60+, haul, autosub and vice-captain fallback probabilities, P(win vs roll), chip/rank risk, and calibrated EV intervals. Withhold unsupported probabilities; do not create local approximations. Current expected-point decisions exclude unvalidated autosub/vice-captain expected contributions.
- [ ] Broader multi-period decision accuracy: opportunity cost learned from verified historical manager states; multi-transfer alternatives and chips over confirmed blanks/doubles; rank cohorts and paired counterfactual backtests. Current bounded deterministic solver is not a proof of global optimality. Bench weighting/discount controls are preference parameters, not probability models. Chip roadmap independent gain estimates do not establish global joint optimum; no calibrated rank claim. Actual FPL data and rule enforcement remain distinct from projections.
- [ ] Latest default-branch production application differs from the approved preview branch, and includes an older published-table fallback and newer local optimizer. Do not overwrite main or a newer design with the preview implementation. A separately reviewed port of validated backend fixes onto the current production tree is required.
- [ ] Live hosting: on 2026-12-25 00:15 UTC, the current production alias and forecast API returned HTTP 402 DEPLOYMENT_DISABLED. Verify Vercel access, exact deployed commit, actual endpoint/runtime and rendered browser parity when hosting is restored. No paid plan or billing change without approval.

The ongoing MY-FPL-DATA research task owns upstream mathematics and prospective validation. Website changes are backend-only; frontend work can proceed independently.
