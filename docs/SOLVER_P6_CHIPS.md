# Solver Phase 6 — intelligent chip planning

## Scope and prerequisites

Only explicit Optimize → Solver planning modes receive the new policy. The forecast producer, canonical points/minutes, legacy planner, Chip Lab, layout, branding, footer, and other pages are unchanged. No new service, dependency, secrets, telemetry, or workflow schedule. MY-FPL-DATA remained read-only in Phase 6. The separate forecast repair was completed before this phase; canonical contract main at audit was `6c9966252402a52228e55a748c3bb9ae44f881f0`. Website baseline `36533f6292eefd4207ddeda081ad2bf56ff49f9d`, retained checkpoint `rollback/solver-upgrade-p6-20261231`.

Rules reference: [Premier League official 2026/27 Fantasy chip guidance](https://www.premierleague.com/en/news/4362085/how-and-when-to-use-your-chips) (one chip per week, two half-season pools, GW19 expiry / GW20 reset, no consecutive Free Hits, Wildcard/Free Hit preserve saved free transfers, four points per paid transfer). Calendar GW is taken from the canonical horizon; no invented blank or double fixtures.

## Decision procedure

* The existing mode-specific canonical lineup and multi-week transfer optimizer first returns a no-chip route, including realistic FT, prices, constraints and net hits. The best returned literal net points is the comparison reference; identical settings are used when reoptimizing chip schedules.
* Screen legal schedules against that actual evolved squad, not a fixed opening squad. Scoring chips use the existing counted lineup (no double counting). Free Hit drafts use only that week's forecasts, then restore the permanent squad/bank; Wildcard drafts persist into later weeks. The liquidation budget values retained owned players at their sale price, not the cost of repurchasing them. Future required permanent transfers and locked players are protected; a Free Hit cannot fulfill a permanent transfer.
* The first pool expires after GW19, the second after GW38. A selected slider ending is not itself expiry. Reserve non-expiring BB/TC for actual verified doubled participants; consider FH for observed blanks or doubles (including potential incoming players). A non-expiring Wildcard must have a structural rebuild of at least three players and at least eight net expected points beyond the optimized ordinary route after direct other-chip gains. These are conservative policy thresholds, not fitted model estimates.
* Reoptimize up to four screened legal schedules plus no-chip, exploring joint and deferred alternatives as the candidate beam allows. Require at least 0.5 literal net points beyond the returned no-chip comparator, and meaningful direct contribution from scoring chips and FH. Discard dominated chip supersets. Existing mode objectives and hit/roll gates remain in force. A proposed schedule is not a guaranteed global optimum, and no probability or hypothetical fixture is manufactured.
* Manual chip selection validates the exact pool, one chip/gameweek, reverse-order FH adjacency, completed transfers and forced permanent moves. Confirmed active BB/TC is included rather than counted as a second usage. Active WC/FH without a verified post-chip squad remains blocked. Missing history or retained/missing strategy data withholds AUTO and labels the reason. Manual history not verified is labelled as a scenario, not as confirmation of availability. The simple existing UI remains intact; the AUTO label explicitly says comparison.

## Evidence

`SOLVER_P6_BASELINE.json` records all 30 no-chip mode/horizon runs using the existing synthetic official-adapter replay. Full normalized responses match 26/30 at normal wall-clock limits. Four Normal/Aggressive long-horizon cases differed in bounded search; on the controlled 120-second test-only budget all four completed without timing out and full normalized response hashes matched. This proves no mathematical change in those controlled cases, not deterministic wall-clock scheduling. Production per-search budget is unchanged. Local timing is recorded, not a claim of speedup; several paired searches can increase total AUTO time. There is no verified live-host timing.

Run:
```sh
python scripts/solver_p4_baseline.py
python -m unittest discover -s tests -p test_solver_p6_chips.py -v
node --check ui_upgrade/optimize_tab.js
node tests/test_solver_p6_ui.js
python -m unittest discover -s tests -v
python -m unittest discover -s fpl_fdr/tests -v
```

For the controlled rerun use the existing replay, restrict horizons to 9/10 and modes Normal/Aggressive, and wrap `vortex_agent.plan_multi_gw_transfers` to pass `max_time_s=120` in the test process only; compare normalized hashes at the pinned old and candidate revisions. The focused test covers 30 AUTO mode/horizon combinations, real transfer/lineup engine, expiry, reserve, verified doubles/blanks, restoration, permanent rebuild, sold-price budget, active/history handling, manual two-pool schedules and order-independent UI payload. Existing release workflow is the authoritative full regression gate.

## Limits

The bounded chip schedule beam and short canonical horizon cannot prove season-wide optimal timing. No assumed future DGW/BGW, absent rival data or calibrated chip win probability. AUTO may miss a better sequence not in the screened shortlist (including chip preparation beyond the selected horizon); the UI must not imply an exhaustive answer. Private pending transfers/active WC/FH require verification. Hosting is a separate gate, and a GitHub merge is not evidence that Vercel production serves the update.
