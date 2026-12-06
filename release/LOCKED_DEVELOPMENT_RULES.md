# FPL VORTEX — locked development rules

Only `mukundacity-glitch/fpl-site` may be modified. All original sources are read-only. These user-approved rules apply to every phase.

1. Do not modify original source repositories.
2. Copy required historical data into FPL-SITE.
3. Preserve original VORTEX advanced mathematics.
4. Preserve approved FDR mathematics and color bands.
5. Preserve approved branding and visual identity.
6. Do not fabricate missing historical predictions.
7. Do not overwrite authentic historical snapshots.
8. Do not introduce unnecessary paid services.
9. Do not expose API keys or credentials.
10. Do not remove working features.
11. Do not introduce duplicate scoring or FDR engines.
12. Do not leave pages with infinite loading.
13. Do not silently display outdated data as current.
14. Make historical storage independent.
15. Automate data validation and refresh.
16. Complete tests before marking tasks finished.
17. Fix failures before proceeding to dependent phases.
18. Combine related changes into controlled PRs.
19. Maintain rollback capability.
20. Do not declare the website final without evidence.
21. Do not promote production without authorization.

# Phase 1 gate

NO-GO. The manifest records observations, not a final release. Main is the data branch; vercel-python-preview is the website branch. Stable preview is 22 commits behind the candidate. No READY production or verified production rollback target was found. Preserve existing protection and aliases. Do not advance dependent phases until baseline/rollback and exact candidate preview are verified. Do not confuse Git blob/tree identifiers with validated data provenance. Existing FPL ep_next files lack generation timestamps and cannot fill past VORTEX xPts. Full archive recovery and independent storage remain future gated work.

Evidence: [PR 34](https://github.com/mukundacity-glitch/fpl-site/pull/34), [candidate](https://github.com/mukundacity-glitch/fpl-site/commit/a3e7b7ccd75beb0575301bc427d471252d45a370), [stable-to-candidate comparison](https://github.com/mukundacity-glitch/fpl-site/compare/544819d9df8f6a5d7853a91bfcebb1479475b9ac...a3e7b7ccd75beb0575301bc427d471252d45a370), [security run](https://github.com/mukundacity-glitch/fpl-site/actions/runs/47710621542), [Vercel stable preview deployment](https://vercel.com/ermuku-1848/fpl-site/GDUkgRNmV8RTX1E3f7kunyzJVkae), [Vercel feature preview deployment](https://vercel.com/ermuku-1848/fpl-site/HJRvtqJ8tyZ3qVmpTw3S3aNZNAqq).
