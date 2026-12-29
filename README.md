# FPL VORTEX 9.1.0 — Unified Intelligence Engine

**Website development baseline**: See [`VORTEX_DESIGN.md`](VORTEX_DESIGN.md), [`DESIGN.md`](DESIGN.md), [`DEPLOYMENT_PREVIEW.md`](DEPLOYMENT_PREVIEW.md), and [`AGENTS.md`](AGENTS.md). Historically website work lives on [`vercel-python-preview`](https://github.com/mukundacity-glitch/fpl-site/tree/vercel-python-preview) with stable preview URL https://fpl-site-git-vercel-python-preview-ermuku-1848.vercel.app/; as recorded on 2026-12-25 in `VORTEX_DESIGN.md`, the preview optimizer math, stale fallback, published FPL Data table support, and Vercel access config were also ported onto `main` (production URL documented in `DEPLOYMENT_PREVIEW.md`: https://fpl-site-zeta.vercel.app/). Do not overwrite canonical data feeds or deploy without explicit verification.

## Entry points & local run

- **Hosted preview runner (with `ui_upgrade/` layer)**: `npm run dev` (runs `python3 scripts/preview_runtime.py serve`, starting `run_vortex.py` on `0.0.0.0:3000` with an ephemeral local preview password if `VORTEX_PREVIEW_PASSWORD` is unset or shorter than 24 chars).
- **WSGI adapter**: `vortex_web.py` (used by `run_vortex.py` and Vercel Python runtime).
- **Standalone local app**: `python3 FPL_VORTEX_9_1_0.py` and open the printed loopback URL. The original 9.0.6 baseline is preserved in commit `b094b91744aa5523b67360997f53279760983fc5`.

Note: `scripts/preview_runtime.py` prefers a real Python environment with `numpy>=2.0,<3` and `pandas>=2.2,<3` (from `requirements.txt`). When those packages and `pip`/`ensurepip` are unavailable, `run_vortex.py` falls back to lightweight module stubs so published data feeds and live FPL endpoints remain viewable locally.

## Canonical FDR & published forecasts
The complete FDR package was imported from `FPL-VORTEX-YOUTUBE-POST` commit
`cadfa87600bff1cf1292d19e14a3b10415c0e39e`. Source mathematics are unchanged;
a forecast-only mode omits video/image/Drive delivery. The website adapter uses
the shared fixture index for Home, player data and planner. The existing displayed
FDR is the attack band; defence and overall bands are also available in the
fixture payload.

In addition, `vortex_math_bridge.py` supports SHA-256-verified published `MY-FPL-DATA`
editions (`current-predictions.json.gz`, `receipt.json`, `scenarios.json`) and
`shared_math/v5.py` bundles the pinned V5 incumbent release (`shared_math/release.json`).
Live official FPL injury/status overlays still apply. Aged verified editions and
the bundled `data/fdr/forecasts.json` export remain available with explicit stale
diagnostics; wrong club identities, invalid receipts, and mismatched fixtures are
rejected. Unmatched fixtures use labelled official FPL fallback. The incumbent
remains protected by replay and paired-forward promotion gates. No new accuracy
claim is made.

## Data & workflows
- `.github/workflows/update-data.yml`: runs at `02:17`, `08:17`, `14:17` and `20:17` UTC (`17 2,8,14,20 * * *`), on manual dispatch, and on relevant code pushes to `main`. It refreshes official FPL data and historical collections, validates tests, evaluates prediction history, and commits a validated public fixture feed to `data/fdr/forecasts.json`. Data-only pushes do not retrigger the job. `ODDS_API_KEY` is optional and stays in Actions secrets. No social or Drive publishing is enabled.
- `.github/workflows/planner-checks.yml`: runs on pull requests to `main`, installing `fpl_fdr/requirements.txt`, syntax-checking `ui_upgrade/optimize_tab.js`, and running `tests/` and `fpl_fdr/tests/`.
- `.github/workflows/security-scan.yml`: runs Trivy (`vuln,misconfig,secret`) on pushes, PRs, manual dispatch, and weekly on Mondays at `08:00` UTC.

See [`DATA_SOURCES.md`](DATA_SOURCES.md) for source attribution. Historical-data usage remains subject to upstream terms.

## Verification commands
- `npm run build` / `npm run lint`: runs `python3 scripts/preview_runtime.py check` (bytecode compile + core import check).
- `npm test`: runs `python3 scripts/preview_runtime.py test` (discovers `tests/`).
- `node --check ui_upgrade/optimize_tab.js`: validates optimizer UI script syntax.
- `python3 -m unittest discover -s fpl_fdr/tests -v`: runs canonical FDR tests (requires `fpl_fdr/requirements.txt`).

## Configuration & security
Non-secret environment variables are documented in [`.env.example`](.env.example), including `PORT`, `SEASON`, `VORTEX_PREVIEW_PASSWORD`, `VORTEX_FDR_FILE`, `VORTEX_FPL_DATA_CACHE`, `VORTEX_SELECTED_ARCHIVE`, `VORTEX_HOME_MARKET_EDITION`, and `VORTEX_SITE_MASTER_REQUIRED`.

The old Node `server.js` is not the app's production host; the app runs via Python (`vortex_web.py` / `run_vortex.py`). Keep `VORTEX_PREVIEW_PASSWORD` (>= 24 random characters) configured for non-allowlisted hosts, keep Vercel Authentication / Deployment Protection enabled, and do not expose the local server directly to the public internet. Do not deploy without completing the checks in [`DEPLOYMENT_PREVIEW.md`](DEPLOYMENT_PREVIEW.md) and [`VORTEX_DESIGN.md`](VORTEX_DESIGN.md).
