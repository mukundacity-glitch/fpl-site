# Render release candidate — FPL VORTEX current AI Studio app
Source baseline: `fa83299d942f52cbcee4ec547c537bc28f66908f` (the synchronized AI Studio application; not the older Vercel UI branch).
This release candidate is separate from the shared `main` data branch. Do not merge or replace that branch to deploy this website.

## Existing Render web service
Use its existing repository and service settings/access controls. Do not create another paid service or change the service tier without owner authorization. If the existing service does not use this repository, first confirm the target with the owner.
- Runtime: Python 3.12
- Build command: `python -m pip install -r requirements.txt`
- Start command: `python run_vortex.py`
- Health check: `/api/preview-health` (liveness, independent of FPL or forecasts)
- Set `VORTEX_HOST=render` and retain the existing configured `VORTEX_PREVIEW_PASSWORD` (minimum 24 characters). Do not put the password in code or logs.
- Render's `PORT` is read by the runner; the server binds to 0.0.0.0.
- Preserve all existing secrets and integrations. Store no manager/API payloads in service-worker caches.

## Verification gate
1. Build/check with real NumPy and pandas. Run `python -m unittest discover -s tests`, `node tests/test_preview_continuity.cjs` and existing numerical tests.
2. Verify liveness 200, unauthorized protected routes 401, authenticated Home and the static readability stylesheet return 200; check actual Render logs and memory.
3. Open all app pages at 1440/768/375 px in dark and light modes; inspect text contrast, table clipping, navigation and all existing controls. Verify a saved squad/draft is preserved. Validate official fixture opponents and venue; no fabricated forecasts on missing data.
4. Confirm the actual published MY-FPL-DATA receipt and strict player/fixture validation, then verify Plan baseline and Optimize and run one controlled solve. Do not mark the app live if this fails.
5. If memory, health, or functional checks fail, preserve the previous Render deployment and investigate. A compatible receipt is only a discovery hint; it is not evidence the strict importer accepts a forecast. Render tier memory must be verified; a 512 MB runtime cannot be assumed to support this workload.

The current producer run 52916374944 (scheduled run 80, completed successfully on December 31, 2026) published 695 players for GW19. The website checks its own fresh official roster and strict validation; the historical data files are not modified. No cron schedule or model formula was changed.
