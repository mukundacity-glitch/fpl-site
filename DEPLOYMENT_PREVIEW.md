# Vercel preview (not production-ready)

The single Python service `vortex` handles all paths. The old Express server is not used and fpl_fdr is an offline GitHub Actions data-generation package, not a web backend. No service bindings are required. The original Python application and forecasting pipeline are unchanged.

Configure VORTEX_PREVIEW_PASSWORD as a Preview-only sensitive environment variable in Vercel (at least 24 random characters). Username: vortex. Never commit the password. Keep Vercel Deployment Protection enabled. Without the password the application fails closed. This branch is a read-only preview, not a replacement for the local application.

The preview explicitly rejects POST, planner and player-stat background jobs, live-rank sampling, and cache refresh. These features rely on process-local threads and state, which cannot reliably persist between serverless invocations. Full production needs persistent job storage, workers, authentication, request validation, distributed rate limits, and load/integration tests. An alternative is a secure long-running Python host. Do not merge or assign a public production domain until these issues are resolved.

Run: python -m unittest discover -s tests -v

Verify the preview build, password gate, HTML, assets, FDR feed, and synchronous read endpoints on the actual deployment before considering this preview usable.
