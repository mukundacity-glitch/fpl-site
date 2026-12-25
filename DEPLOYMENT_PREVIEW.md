# Vercel protected hosted beta

One native Python web app handles all routes; no service bindings are needed. The original Node server and offline FDR calculation pipeline are not production web services. The local app, model formulae and scheduled data workflow remain unchanged.

Configure VORTEX_PREVIEW_PASSWORD as a Preview-only sensitive environment variable in Vercel (at least 24 random characters). Username: vortex. Never commit the password. Keep Vercel Deployment Protection enabled. Without the password the application fails closed.

Player Stats, Manual Plan and Team Planner use synchronous calls rather than in-memory job polling; Optimize, chip and transfer requests also execute in the request. They require live integration and latency testing within the Hobby 300-second limit. There is no cross-invocation job recovery. The existing live-rank sampling worker and global cache refresh are disabled explicitly, not simulated. Large results are compressed for transport when accepted. Do not assign a public production domain before end-to-end checks, durable worker/storage, distributed rate limits, and access control are addressed.

Run: python -m unittest discover -s tests -v

## Preview login

The named Vercel projects use Standard Protection / Vercel Authentication. The adapter omits its duplicate Basic password prompt only for an allowlisted project's Vercel runtime (`VERCEL=1`, `VERCEL_ENV` of `preview` or `production`, `VERCEL_PROJECT_ID` in `{prj_TnVh4fWpTcoLHSsa3JdVspTMscbU, prj_4a5EcSLCLs7rttuB4hZ3zZMCLOmw}`). The active project is `prj_4a5EcSLCLs7rttuB4hZ3zZMCLOmw`. Keep Vercel Authentication enabled, never exempt preview or production domains, and never disable protection while this adapter is deployed. Unknown projects, local hosts, and other environments still require the separate app password and fail closed without it. Production URL: https://fpl-site-zeta.vercel.app/. Use the stable preview branch URL to retain the browser session between deployments.

## Remembered Manager ID
Use the stable preview branch URL https://fpl-site-git-vercel-python-preview-ermuku-1848.vercel.app/ rather than a per-deployment URL. Browser storage is origin-specific, so changing hostname, browser profile, device, or clearing site data requires re-entering the ID once. On the stable URL the saved ID is restored immediately and synced on startup independently of catalogue/draft loading, with retry after transient failures. No Manager ID is hardcoded or stored on the shared server.
