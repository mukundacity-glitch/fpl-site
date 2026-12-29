# FPL VORTEX 9.1.0 — Unified Intelligence Engine

**Website development starts on [`vercel-python-preview`](https://github.com/mukundacity-glitch/fpl-site/tree/vercel-python-preview)**. Read the [final design and continuation record](https://github.com/mukundacity-glitch/fpl-site/blob/vercel-python-preview/VORTEX_DESIGN.md) and AGENTS.md. This default branch is retained for canonical data refreshes; do not overwrite its data with an old application branch. The single stable website URL is https://fpl-site-git-vercel-python-preview-ermuku-1848.vercel.app/.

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

The adapter rejects stale data, saved replays, wrong club identities and changed
fixtures; unmatched fixtures use labelled official FPL fallback. The incumbent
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

Local HTTP server only; the old Node server is not the app's production host.
Before public deployment, configure a secure Python host with authentication,
rate limits, persistent data and job isolation. Do not expose the local server
directly to the public internet.
