# Solver upgrade — Phase 4 automated mathematics

## Protection and scope

Base main before changes: `b85adebffea3ae3c710daea36247819dc60b543c`.
Preserve the three rollback checkpoint branches: `rollback/solver-upgrade-p1-p2-20261231`,
`rollback/solver-upgrade-p3-20261231`, `rollback/solver-upgrade-p4-20261231`.
These are backup branches, rather than Git tags (connector limitation).
Only explicit Optimize → SOLVER planning modes receive the new policy.
No other repository, shared forecast model, page layout, secrets, billing, dependencies,
workflow schedule or public access settings are changed.

## Source and numerical contract

Read-only MY-FPL-DATA revision `58efd7663949f8b17ed535c940290242f1d5a465`.
The current published metrics-only edition, receipt and scenario files matched their
upstream Git blobs. Official consumer `read_metrics` verified run `52974241182`,
receipt forecast SHA256 `b072d7c0881d235896b7d5530b593b33827757526c6f02b5584fb01bd0474e1f`,
fresh status at the Dec 31, 2026 audit. Exact points/minutes parity for 13,900 player-GW
rows, 13,900 fixture rows, 695 eligible players and 6,950 supported first-ten-GW
appearance rows. Current export contains metrics rather than generic squad decision tables;
full decision-export validation does not apply. Upstream calibration plan not ready;
published distributions model-implied, not calibrated.

- Preserve unconditional analytical xPts and xMins and the canonical fixture context.
  Check unique identities, fixture/week totals, finite numeric inputs, coverage and
  verified edition identity. Do not multiply xPts by minutes, rotation or FDR a second time.
  Manual/live availability overlays are marked scenarios; exclude incompatible distribution
  and joint outcome evidence. Retained data is conservative points-only with a data note.
- Appearance semantics: use coherent event probabilities; independently model marginal
  availability for expected legal bench substitutions and vice-captaincy. Missing marginals
  mean omit unsupported autosub/vice benefit rather than assume a return. A verified
  blank/zero minutes implies no appearance; a 90-minute single fixture implies appearance
  with certainty. DGW union requires coherent supplied probability, not a fabricated union.
- Player values: separate mode preference utility from literal points. Verified distribution
  and ownership where available; otherwise labelled conservative preferences (no invented
  variance/ceiling). Rank and mini-league strategy cannot guarantee a result.
- Opportunity-derived bounded FT value, horizon-dependent decay, search-depth and recourse
  weight selected behind UI. The recourse weight is a policy parameter, not measured injury
  frequency. Actual transfer cost exactly four points; FT option value accounted in
  search, not charged again in same-state points diagnostic. Existing sale-price, bank,
  legal squad, max club, chip and FT transition rules retained; unknown prices lock sales,
  manual constraints preserved. Compare against optimized roll and best found no-hit route.
- Starting XI: legal formation shortlist (two best positional candidates evaluated with
  the expected autosub model), legal bench permutations and captain/vice evaluation.
  TC doubles extra captain points, BB includes bench exactly once, FH reverts.
  Bounded candidate search and finalist replay use the same canonical scorer; not a
  proof of globally optimal football decisions.
- Joint outcome comparisons use only aligned published world IDs and weights, same actual
  scoring including hits, only gameweeks with complete evidence. No cross-GW joint
  distribution is fabricated. Independent-marginal lineup EV is not a calibrated joint
  win probability. Sensitivity stresses returned legal fixed paths under six FT/decay
  combinations, not six globally optimized models; no full-horizon probability reported.
  The API separately labels model-implied shares and null calibrated probability.

## Baseline and change attribution

`SOLVER_P4_BASELINE.json` captured *before* changing solver code: 30 real-engine
synthetic Phase 3 data-adapter cases (three modes, horizons 1–10). Raw score, moves,
lineups, FT/hits/bank, timing and normalized output hash recorded.
`SOLVER_P4_COMPARISON.json` records final same-fixture post results and for every
case separates the old transfer route under the new lineup scorer from changes caused
by new route selection. These are synthetic regression results, not actual manager
forecasts. Bounded search can return other valid routes on different hardware.
The old 90-minute test fixture gained phantom generic DNP/autosub/vice benefits; removing
them changes projected FPL scores without changing the underlying forecast. Rankings
also respond to canonical mode preferences and dynamic FT/discount policy.

## Loading evidence

Normal verified league observation cache: 120s, bounded in-memory entry count,
manager/league/deadline/roster scope; no failures cached. Unit test: six cold adapter
calls, zero immediate warm calls; not a network HTTP request benchmark. Concurrent
rival picks/transfers, existing transport dedup. Solver no longer requests shared
FDR matrix or season history for the canonical decision path (tested zero calls).
The same archived verified 695-player forecast pool on a synthetic valid roster
completed local search/replay at H1 0.078s, H5 4.428s, H10 6.772s; H10 bounded.
This excludes official data retrieval, hosting/network and browser render. The
30-case local timing comparison is in the JSON and is a single pass, not production
latency or a repeatable speed guarantee. Vercel project remains externally restricted;
no billing changes, no claim of live production verification.

## Final local fixture replay

All 30 cases completed. 26 preserved the same transfer route; four Template routes
changed (horizons 2, 5, 6, 7), each gaining 0.10 raw xPts over the old route scored
with the new lineup model. All 30 literal points totals changed because of the removal
of unsupported minutes/appearance/bench/captain bonuses; exact per-case attribution
is in the comparison artifact. Aggregate elapsed sample 73.3974s before, 59.7297s after;
one time-bounded case remained after vs two before. Not a controlled repeated
benchmark; no production speed claim. Additional 12 two-GW manual-chip replays (all
three modes × WC, FH, BB, TC) matched the actual phase-4 search score and FT rules.
