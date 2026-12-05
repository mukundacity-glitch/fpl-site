# Vercel protected hosted beta

One native Python web app handles all routes; no service bindings are needed. The original Node server and offline FDR calculation pipeline are not production web services. The local app, model formulae and scheduled data workflow remain unchanged.

Configure VORTEX_PREVIEW_PASSWORD as a Preview-only sensitive environment variable in Vercel (at least 24 random characters). Username: vortex. Never commit the password. Keep Vercel Deployment Protection enabled. Without the password the application fails closed.

Player Stats, Manual Plan and Team Planner use synchronous calls rather than in-memory job polling; Optimize, chip and transfer requests also execute in the request. They require live integration and latency testing within the Hobby 300-second limit. There is no cross-invocation job recovery. The existing live-rank sampling worker and global cache refresh are disabled explicitly, not simulated. Large results are compressed for transport when accepted. Do not assign a public production domain before end-to-end checks, durable worker/storage, distributed rate limits, and access control are addressed.

Run: python -m unittest discover -s tests -v
