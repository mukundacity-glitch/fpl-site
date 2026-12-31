# FPL VORTEX web release — December 31, 2026
The current Google AI Studio application was synchronized at fa83299d942f52cbcee4ec547c537bc28f66908f. This isolated candidate starts from that current app rather than rolling back to historical UI versions. The main data branch and protected older deployment branches are not overwritten.

## One shared implementation
- Persistent AI Studio and the authenticated Vercel serverless adapter use vortex_continuity.py for official fixtures, readiness discovery, bounded browser recovery and the conservative Optimize baseline.
- Vercel uses its existing synchronous analytical request support; no process-local background job polling is introduced. Expensive requests are separately bounded per process.
- premium-readability.css is the final presentation layer, enlarging ordinary text, headings, statistics, controls and secondary labels without recolouring canonical fixture cells, pitch assets, badges or actions. Both existing themes remain supported.
- Service worker v18 stops caching private or stale API/HTML data and clears obsolete VORTEX caches only. Local saved user drafts remain untouched.

## Test evidence
- Python: 193 collected; 179 passed, 14 skipped, 0 failures.
- Node: continuity recovery regression passed; all 26 inline JS scripts parse for each hosting adapter.
- Actual MY-FPL-DATA latest scheduled job 52916374944 completed successfully. Receipt and planning snapshot agree on digest, gameweek and engine commit. Independent checks of published planning.json: 695 unique players, all decision-ready and complete; 200 distinct fixture records, no detected probability, minute-bin, variance, quantile, FDR or lambda-bound violations; 20 scenarios, probability sum 1. GW17 holdout MAE: 1.0771 vs baseline 1.1844 (9.06% smaller). Calibration remains diagnostic-only because there are three settled weeks vs six required; no market odds API key or validated live snapshot. These checks validate the published snapshot, not every underlying forecast artifact or future prediction accuracy. No math-source write occurred.

## Release gates
Deploy the exact reviewed branch commit to the existing fpl-site Vercel project as an authenticated preview. Preserve free-tier billing, existing access protections and production domains. Check health, root shell, CSS, official fixtures and fresh forecast receipt; verify strict candidate import, official squad synchronization and actual Plan/Optimize behavior in a browser. Inspect desktop and mobile layouts and both themes before production promotion. If access, quotas, memory, or verification fail, keep the previous live deployment.
