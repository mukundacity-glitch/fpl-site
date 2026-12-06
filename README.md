# FPL VORTEX 9.1.0 — Unified Intelligence Engine

**Current website:** protected Python preview on `vercel-python-preview`.
[Open stable website](https://fpl-site-git-vercel-python-preview-ermuku-1848.vercel.app/) · [Final design and agent continuation record](VORTEX_DESIGN.md) · [Agent rules](AGENTS.md).

Start future website work from this branch. The `main` branch maintains the scheduled canonical forecast and historical data feed. Design PRs #3–#31 are merged; do not revive the obsolete legacy dashboard or older feature branches.

## Latest release — December 6, 2026
Release verification: 2026-12-06T16:38:46-05:00 (December 6, 2026, America/New_York). Application baseline: `00b3e5ba90de1b47dfecad85255f8f8c03739ad9` (PR #31; PRs #3–#31 merged). Stable protected preview: https://fpl-site-git-vercel-python-preview-ermuku-1848.vercel.app/ — verified HTTP 200 on PR #29 commit `544819d9df8f6a5d7853a91bfcebb1479475b9ac`, deployment `dpl_GDUkgRNmV8RTX1E3f7kunyzJVkae`. PRs #30–#31 are merged and tested but not live: Vercel returned 402 `api-deployments-free-per-day` (100 deployments/day). Do not describe the stable preview as serving PR #31 until a matching READY deployment and HTTP/content checks pass.

- #29: readable Team ID and accessible sun/moon controls; dedicated Rival Tracker preserved.
- #30: Home next-five xPts forecast using existing model values and canonical FDR chips; existing historical statistics retained. Past VORTEX xPts remains unavailable because the saved official FPL ep_next archive is not the VORTEX model archive. Never fabricate or relabel this data.
- #31: clearer Plan toolbar, red Cancel / white text, green OK / black text; functional undo/redo, save, refresh, reset and chip actions retained. Removed superseded reset color overrides and unused Plan-only rival-ID hook.
- All three PRs passed regression and security checks before merging. Existing formulas, feed, data histories, schedules and auth unchanged. No data or rollback deployment removed without proof it is obsolete.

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
