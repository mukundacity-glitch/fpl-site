# Vortex FPL Data — active website cutover preview (not a production release)

Stage 1: MY-FPL-DATA PR #36 merged and the post-merge archive refresh run
50397339589 published a verified matching provider edition. The subsequently
refreshed edition is also provider-consistent. Stage 2: fpl-site PR #69 merged
to vercel-python-preview at a27b2b03f818b9b762330931412202c4cda70fb3.
The exact protected deployment returned HTTP 200 for its research endpoint,
with all 683 player records and 20 next-gameweek team sides.

This **draft** stage 3 replaces active backend forecast-selection and local
projection paths in the website prototype with the pinned Vortex Math package.
Player horizons, manual expected-minutes scenarios, team fixture ratings,
goals and clean sheets, deterministic squad/chip decisions, and the model
status now consume canonical records. Observation-only FPL inputs remain
independent. Pending values remain null; incomplete decision inputs are
filtered or blocked. The existing supplemental competition schedule is used
only for observational dates and not ratings. The previous code remains in
Git history; no archive or publishing schedule has been changed.

## Known release gates
- The package is still a research candidate, not an approved canonical
  production release. A verified per-consumer release receipt and matching
  machine-readable central policy are mandatory before activation.
- The canonical contract has no validated start probability, haul/score
  distribution or covariance model. The draft displays unavailable results
  rather than inventing those metrics; primary expected-points decisions
  remain deterministic. Risk-sensitive optimizer behavior and prior
  simulation features are not fully equivalent; this is an explicit
  remaining product and model-integrity gate.
- Audit the actual browser across player profiles, optimizer, chip strategy,
  manual edits, blank/double/pending weeks and a genuinely unavailable
  edition. In particular, review every remaining client-side numeric
  default (null must never become 0), risk control, and state transition.
- Audit any remaining local or historical computation and separate genuine
  official actual scoring from canonical forecasts. Confirm all runtime
  paths, data notes, and exact installed source identity.
- Verify all current exact-head CI, the actual protected Vercel preview
  endpoints and responsive interaction tests. Do not change the established
  website alias or merge this draft before passing the release gate.
- Stage 5 premium UI upgrade must preserve the existing brand and actual
  features. Do not present this draft as the completed redesign.
