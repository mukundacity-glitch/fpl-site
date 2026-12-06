# FPL VORTEX 9.1.0 — Unified Intelligence Engine

**Current website:** protected Python preview on `vercel-python-preview`.
[Open stable website](https://fpl-site-git-vercel-python-preview-ermuku-1848.vercel.app/) · [Final design and agent continuation record](VORTEX_DESIGN.md) · [Agent rules](AGENTS.md).

Start future website work from this branch. The `main` branch maintains the scheduled canonical forecast and historical data feed. Design PRs #3–#28 are merged; do not revive the obsolete legacy dashboard or older feature branches.

The single application is `FPL_VORTEX_9_1_0.py`. Run it locally with
`python FPL_VORTEX_9_1_0.py` and open the printed loopback URL. The original
9.0.6 is preserved in commit b094b91744aa5523b67360997f53279760983fc5.

## Canonical FDR
The complete FDR package was imported from FPL-VORTEX-YOUTUBE-POST commit
cadfa87600bff1cf1292d19e14a3b10415c0e39e. The source mathematics are unchanged;
a forecast-only mode omits video/image/Drive delivery. The website adapter uses
the shared fixture index for Home, player data and planner. The existing displayed
FDR is the attack band; defence and overall bands are also available in the
fixture payload. The player projection retains its original formulas with the
canonical attack band and clean-sheet probability when available.

The hosted adapter rejects stale data, saved replays, wrong club identities and changed
fixtures. The canonical-only website contract supersedes the old fallback design; do not reintroduce legacy fixture ratings. The incumbent
remains protected by the source model's replay and paired-forward promotion gates.
No new accuracy claim is made.

## Data
The update-data workflow runs at 02:17, 08:17, 14:17 and 20:17 UTC, and on
relevant code pushes. It retains the former site's collection and official ep_next
accuracy history; the new FDR engine also performs its own fixture evaluation.
See DATA_SOURCES.md for source attribution. A successful job commits a validated
public fixture feed to data/fdr/forecasts.json. Data-only pushes do not retrigger
the job. ODDS_API_KEY is optional and stays in Actions secrets. No social or Drive
publishing is enabled. Historical-data usage remains subject to upstream terms.

The hosted application uses the protected Python adapter in `vortex_web.py`.
The old Node server is not the website host. Follow DEPLOYMENT_PREVIEW.md;
keep Vercel Authentication enabled and do not promote this preview to public
production without the required security and integration checks. GitHub merge
and live deployment are separate verification gates.
