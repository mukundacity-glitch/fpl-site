# Public deployment readiness (free-tier assessment)
Base: reviewed web release eb7e621450a03cbee84e73016c6e4e342b596604.

## Memory correction
The existing WSGI response cache capped count, not bytes (up to 97 responses)
and did not actively prune expired or superseded entries. It retained both raw
and gzip JSON. The response cache now budgets 24 MiB across both representations,
96 entries, TTL and live-feed stamp invalidation; least-recently-used entries
are evicted and oversized responses are served without retention. No forecast,
optimizer, player or fixture mathematics are changed.

In a synthetic 100-response stress test (2 MiB raw + 256 KiB compressed each),
the previous policy retained 218.25 MiB / 97 entries and increased process RSS
by 218.6 MiB. The new policy retained 22.50 MiB / 10 entries and increased RSS by
24.5 MiB. This test isolates the response cache; it is NOT a real live solver
memory benchmark or proof of fit in a 512 MiB service.

## Public release gates
The current app remains protected. Do not remove preview authentication or
expose existing personal manager state, stored credentials, or internal job
controls without reviewing public access boundaries. An anonymous public app
needs bounded requests and worker concurrency, isolated user state, safe
request origin checks and route-level protection for expensive or administrative
operations. Verify a real canonical forecast import and representative Plan and
Optimize requests under the target memory/CPU limit, including concurrency and
edition changes. Preserve private drafts and canonical data; do not change
production hosting or introduce billing before the owner chooses a host.

GitHub Pages is suitable for a static public data dashboard but cannot execute
the Python optimizer. Render Free supports Python, but its 512 MB memory and
idle sleep require real-load verification. A separately run local backend can
retain the complete feature set, but public access from a personal computer
requires a specifically approved and hardened public-access setup.
