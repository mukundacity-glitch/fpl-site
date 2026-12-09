# Optimizer Studio — development acceptance contract

Status: isolated design prototype, not an application release. The approved application branch and data branch are unchanged. The HTML in this directory is independently viewable, contains no forecasts, uses no API, and cannot make FPL transfers. Its initial GW and budget are illustrative settings, not runtime defaults for the eventual application.

## Implementation boundary

Use the owner's canonical math and optimization service only. Do not port or recalculate projection formulas in browser JavaScript, copy private inputs into this public repository, add third-party projections, or silently fall back to a legacy site model. Use server-side, read-only authorized access; select one explicitly dated and verified forecast edition per solve. The existing application remains unchanged until the owner approves integration and the release gates below pass.

## Required results

- A legal 15-player squad (2 GK, 5 DEF, 5 MID, 3 FWD; no more than three per club); valid weekly XI, ordered bench and distinct starting captain/vice; dynamic budget in integer tenths, including more than 102m.
- Up to ten consecutive actual gameweeks, clipped only at season end. Require independently validated fixture coverage, including blank and double weeks; missing player forecasts must not be zero-filled. Display the exact forecast timestamp, model identity and coverage.
- Separate Wildcard acquisition, one-week Free Hit and existing-squad transfer-sequence problems. The latter needs actual selling prices, bank, ownership, free transfers and chip eligibility; never infer unknown manager state.
- Same-snapshot no-transfer baseline; per-week raw and net xPts, hit cost, captaincy, transfers, free-transfer state, bank, bench, chip status and cumulative comparison. Report weighted solver evaluation separately from literal expected points.
- Ranked alternative paths, explicit solver depth/time budget, candidate pool, status, optimality gap, shortlist and any assumptions. Do not label a shortlist result globally optimal. Show sensitivity only when the canonical engine provides valid inputs/outputs; no fabricated probabilities.
- Responsive pitch and full-horizon matrix; accessible keyboard focus, internal table scrolling and visible missing states. Keep original website identity and canonical fixture colors.

## Integration and release gates

1. Validate source version, target season, dates, complete requested player-fixture coverage, identities, and permission to use the specific edition. An archived research edition must remain visibly dated and distinct from any live release.
2. Verify actual canonical solver interface for each mode; no claim that a Wildcard fixed-squad solver is a multi-period transfer solver.
3. Validate all weekly constraints independently, compare identical input baseline, test high budget, locks/exclusions, blank/double weeks, chip state, failed/stale/incomplete input, solver timeout and candidate shortlist. Prove no model substitutions.
4. Test all existing application functions, security, mobile layouts, build and deployment checks on the temporary branch. No production merge or stable alias change before review.
5. No secrets, private forecast archives, personal team data or unapproved external material in the public source tree.

Prototype QA: HTML parser and Node syntax check passed; 9 isolated JS scenarios passed; Chromium at 320, 375, 768, 1024, 1440 and 1920 pixels checked no document overflow, dynamic week count, disabled solve, invalid gameweek and season-end behavior, with no JS page errors. This is not validation of the live optimizer, existing application regression suite, or deployment.
