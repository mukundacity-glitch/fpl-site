# FPL VORTEX — Canonical website design and continuation record

Last consolidated: 2026-12-06T16:38:46-05:00 (December 6, 2026).
Canonical application branch: `vercel-python-preview`.
Approved merged application baseline: `00b3e5ba90de1b47dfecad85255f8f8c03739ad9` (PR #31; deployment pending).
Stable protected preview: https://fpl-site-git-vercel-python-preview-ermuku-1848.vercel.app/

## Start here
For all website changes, start from the current head of **vercel-python-preview**, not an older dashboard, review, backup or feature branch. This is the single approved application implementation. The `main` branch is intentionally retained for the scheduled canonical data feed; do not replace or merge it indiscriminately. `site_fdr.py` reads the validated forecast feed from main. Do not change the hosting protection, deployment origin, data workflow, schedules or secrets without explicit approval.

## Final approved design
Premium sports analytics, not a generic dashboard. Preserve the FPL VORTEX logo and original identity. One central presentation layer: `PREMIUM_STYLE` and `apply_premium_theme` in `vortex_web.py`, appended after existing hosted component styles. The approved values below supersede older isolated design proposals.

| Token | Approved value |
|---|---|
| Main background / header | #091723 |
| Cards and panels | #102333 |
| Controls / secondary surface | #142B3E |
| Brand cyan | #5DDCE7 |
| Undo/redo blue | #205FB7 |
| Save / success green | #087D60 |
| Destructive action red / Plan Cancel | #BE2340 |
| Plan OK confirmation | #43DF8C |
| Main text | #F8FAFC |
| Muted text | #A7BACB |
| Border | #294357 |
| Control border | #35536A |

Inter with system-font fallback; tabular numerals for analytics. Clear page and section hierarchy; compact but readable data tables. Standard card radius 14px, shared control radius 8–10px, subtle borders and shadows, 8px shared gap. Target standalone actions 40–44px where practical; preserve density of pitch, table, fixture and chip controls. Restrained 160ms transitions; reduced-motion support; visible keyboard focus. Preserve existing light/dark toggle. Maintain readable layouts at 320, 375, 768, 1024, 1440 and 1920px. Wide data tables may use controlled internal scroll; no page-wide overflow. Never recolor canonical FDR, xG/CS scales, injury indicators, team badges, pitch art or player photos as generic UI surfaces. Plan Reset dialog uses red Cancel with white text and bright green OK with black text, exactly as requested December 6; preserve its working transaction.

## Completed feature and design releases
- #3–#9: canonical FDR only, saved manager ID, compact Home and DEFCON, unified player profile and fixture format, branded PNG sharing and community links.
- #10–#17: Rival Tracker, live and historical comparisons, rank intelligence, watchlist, 100-manager elite samples and public transfer market.
- #18–#21: Mini League Intelligence, compact standings, social/footer and chip icons, rival rank/transfer allowance/finance refresh.
- #22–#24: reversible Plan transfers and switches; row-click replacement, undo, replay FT, persisted manager/rival IDs, four upcoming pitch fixtures and numeric xPts, 20-club fixture matrix and selected GW range.
- #25: right player table shows max eight GWs, canonical FDR with inline xPts, sortable GW/AVG, price movement/IN/OUT and injury flags. Share button no longer blocks AVG.
- #26: single full-width fixture table, transfers immediately below pitch, FDR/Projected Goals/Clean Sheet modes, range selector and sortable headers.
- #27: Gameweek Planner heading, compact toolbar, blue undo/redo, working save/refresh/reset/clear-later/free-transfer controls and native in-app confirmation.
- #28: global premium palette, typography, panels, controls, navigation and CSS-only presentation layer across the website. No change to existing HTML/JS or analytical engine in this PR.

- #29: larger persisted Team ID and clean accessible sun/moon icons; removed redundant Plan rival input; dedicated Rival Tracker remains intact.
- #30: Home forecast view defaults to next five model xPts columns, with canonical FDR venue chips above xPts and tabular fonts. Original historical statistic modes remain. Past model xPts is explicitly missing: official ep_next snapshots cannot be substituted. Do not reconstruct historical predictions using current model inputs.
- #31: readable blue undo/redo toolbar, actual action handlers retained, Plan reset colors match latest user requirement. Removed duplicate reset rules and unused Plan-only rival handler.

## Implementation map
- `FPL_VORTEX_9_1_0.py`: original Python analytical engine and core frontend. Protect formulas and data contracts.
- `vortex_web.py`: protected hosted adapter, shared premium styling and composition of UI modules.
- `home_pitch_matrix.py`, `home_history.py`: Home layout, profiles/fixtures/history.
- `plan_pitch_controls.py`: Plan layout, interaction and canonical fixture matrix; reuse existing replay and forecast helpers.
- `rival_tracker.py`, `mini_league.py`, `graphic_share.py`: comparison, league and branded export modules.
- `site_fdr.py`, `fpl_fdr/`, `wc_fh/`, `scripts/`, `data/`: protected data/model sources. Do not introduce fallback fixture ratings or duplicate calculations.
- `tests/test_vortex_web.py`, `tests/rival_browser.cjs`, `tests/share_browser.cjs`, `.github/workflows/preview-checks.yml`: regression and browser verification.

## Required continuation workflow
1. Read this document and AGENTS.md. Fetch the actual branch head and live version. Identify the requested scope and inspect current source; do not restart from an old mockup or feature branch.
2. Reuse centralized tokens and shared components. Make the smallest safe change. Preserve all data, content, formulas, FDR/xPts/xMins, transfer/chip/optimizer logic, storage keys, IDs, branding and working actions unless explicitly asked to change them.
3. Use a temporary feature branch when changing app code. Add real interaction and regression tests. Run repository checks, inspect CI logs, test narrow and wide screens and compare screenshots where available. Confirm the CSS-only identity/palette tests remain green.
4. Merge verified work into vercel-python-preview only. Avoid force pushes or replacing main. Keep required data and security workflows intact. Clean up merged branches only when deletion is supported and unique work is not at risk; never remove a working deployment before its replacement is verified.
5. Verify Vercel READY, commit/tree match, HTTP 200 and new application markers on the stable URL. A GitHub merge does not prove deployment. Never call an old URL updated or claim visual verification without evidence. If quota blocks, preserve the last working URL and disclose the blocker. No automatic billing changes or weakened access controls.
6. Update this canonical record with significant approved changes, tests, deployment status and exact next action. Do not create competing design documents.

## Release status at consolidation
Release verification: 2026-12-06T16:38:46-05:00 (December 6, 2026, America/New_York). Application baseline: `00b3e5ba90de1b47dfecad85255f8f8c03739ad9` (PR #31; PRs #3–#31 merged). Stable protected preview: https://fpl-site-git-vercel-python-preview-ermuku-1848.vercel.app/ — verified HTTP 200 on PR #29 commit `544819d9df8f6a5d7853a91bfcebb1479475b9ac`, deployment `dpl_GDUkgRNmV8RTX1E3f7kunyzJVkae`. PRs #30–#31 are merged and tested but not live: Vercel returned 402 `api-deployments-free-per-day` (100 deployments/day). Do not describe the stable preview as serving PR #31 until a matching READY deployment and HTTP/content checks pass.

- PR #29 CI: 47703879387 and 47703879419 — passed.
- PR #30 CI: 47704847036 and 47704847027 — passed.
- PR #31 CI: 47705029030 and 47705028957 — passed.
- PR #30 and #31 diff changes presentation modules and browser tests only; original analytical engine, canonical feed and active data unchanged. Automated tests covered offline regression, JavaScript syntax, PNG export, browser interactions and security. Manual visual review of the latest live release is pending deployment.
- Safe cleanup: conflicting reset CSS and unused Plan-only rival-ID hook removed. Historical data, active fallback handling outside the requested section, active branches and rollback deployments preserved. Branch deletion is not available through the current repository connector. Do not delete unique history or data just because it is old.
- Next action: after Vercel quota allows, deploy the merged application commit (or the current docs-only successor with an identical app tree) to this existing protected preview project. Verify READY, commit/tree equivalence, HTTP 200, `vxRenderForecast`, `--vx-confirm:#43df8c`, and real browser functionality. Only then update the stable alias, recheck it, and record the new live commit and timestamp. Do not alter billing or protection.
- Historical data follow-up: locate a complete, identity-validated archive of actual pre-deadline VORTEX xPts before populating cumulative averages. Do not use actual points or official ep_next as a substitute.

PR #1 and #2 were closed as superseded proposals. The main data branch remains separate. Future agents must read this record and verify the real branch head and deployment before work.

## 2026-12-09 — Home-only responsive update
Original application branch retained at user request. Home presentation uses a compact GW heading, existing KPI summary, responsive pitch, player points badges, one selected fixture row, bench and pitch/list toggle. Existing team ID, chip controls, profile actions, export and forecast matrix remain. No prediction model or data workflow changes. Prior commit `a3e7b7ccd75beb0575301bc427d471252d45a370` is the rollback baseline. Browser acceptance: 11 starters + 4 bench; valid geometry at 320–1920px, functional list/pitch toggle, existing checks.

## Local player forecasts, December 12, 2026

The preview can read a verified local V3 research edition. Generate a fresh file in an empty staging directory with `python -m scripts.site_v3.master --target-gw GW_NUMBER --output STAGE/players.json --history-cache STAGE/history` using the scientific dependencies in `fpl_fdr/requirements.txt`. The reader accepts `VORTEX_SITE_PLAYER_EDITION` or `data/v3/players.json` and its sibling SHA-256 file. The default preview continues using existing estimates when no valid file is present. Complete projections retain fixture-level values through the planner and player pages. Manual overrides remain separate. The existing FDR formula matched the reference on 460 fixture sides. The local player pool matched 6,820 player-weeks. The scheduled feed has not changed. Hosting and automatic refresh remain unverified pending feed integration.

## December 13, 2026 • Selected gameweek on Plan

The supplied pitch reference supersedes the four-week stack on Plan. Each starter and substitute shows one gameweek, with side-by-side opponents for doubles. Purple #37003c xPts and white names sit above green #09fc7a (below 3), grey #e7e7e7 (3) or pink #ff1651 (above 3) fixture strips. The matrix and player table keep the canonical scale. The outlook uses replayed net xPts and the club filter follows the selected squad.

The core replay owns remaining transfers, ITB and GW-keyed scoring. Hosted controls use the same values. Refresh reconciles starting bank with Home. The FDR reader retries an expired CDN response via the same main file on GitHub Contents and revalidates cached data on every use. The 12-hour limit remains. Local checks covered Chrome at 320–1920px and a live GW16 sample. Check deployment separately.

## December 18, 2026 • Shared math and release verification

- PR #63 merged the pinned MY-FPL-DATA V5 implementation without changing forecast formulas. Its post-merge deployment was READY, but the stable application alias was still on the earlier commit at the time of inspection.
- PR #64 (`696e6de7ed763243d6de1c53b843b6124cc8cdf9`) corrected default forward forecast selection. The official feed marked finished GW15 `is_current` and upcoming GW16 `is_next`; player forecasts had selected GW15 while the model status and team matrix selected GW16. Explicit `start_gw` remains supported. All 101 Python tests and post-merge preview/security checks passed. The merged Vercel deployment `dpl_5SCYMtEbcanQ56xCJXgJQy3PFFeT` returned HTTP 200 and GW16 from all three endpoints.
- PR #65 (`62d52e1aaf0a108688746de3bf4cda68181cc368`) updated only `package-lock.json`: transitive `body-parser` 2.3.0 to patched 2.4.0 and `qs` 6.16.0 to 6.17.2. Express stayed at 5.2.1. Fresh `npm ci`, `npm audit --audit-level=low` (zero findings), 101 Python tests, a local Express JSON API probe, the post-merge security check, and Vercel build passed. Its deployment is `dpl_BgBGEEmRRt6pPvFPCZNJzYgKcmB6`.
- The stable application alias `fpl-site-git-vercel-python-preview-ermuku-1848.vercel.app` now resolves to the PR #65 deployment and returned HTTP 200 with GW16 player forecasts. The repository's separate `main` data branch still produces a Vercel production build error because it has no Python entrypoint; it is not the application branch. Do not merge the application into `main` to address that error.
- Remaining work: comprehensive mathematical/data audit in MY-FPL-DATA, original V4 source search, settled-outcome accuracy comparison, and sequential consumer integrations. The site import preserves V5 semantics; it is not a common-model promotion.

### Provisional metric integration

The authenticated GET /api/hub/metrics endpoint reads the shared planning edition and
checks the current roster, season, deadline and fixture identities. It returns HTTP 503
if verification fails. Existing V5 calculations and canonical FDR remain independent.
Verify the protected preview after deployment before recording live availability.

## 2026-12-20 — UI/UX upgrade v7 (CSS + one small JS addition)
Scope: presentation only. `ui_upgrade/design-system.css` gains a marked "UI/UX UPGRADE v7" block; `ui_upgrade/enhancements.js` gains `addSkipLink()`; asset query strings bumped `?v=6` → `?v=7` in `vortex_web.py`. No change to models, FDR, data, storage keys, IDs or handlers.
- Desktop (>=1100px): the bottom dock becomes a 232px left navigation rail using the same buttons and handlers; the More menu opens inline beneath it. Below 1100px the existing floating bottom dock is unchanged. Light theme supported via `--ds-*` tokens.
- Chip tiles: no label clipping; "Unknown" chips are dimmed with the state kept in `title`/`aria-label`.
- Added a keyboard "Skip to content" link; content max-width 1480px; pointer-only card hover.
- Deliberately NOT changed: Home heading colours (set by an existing `!important` rule from PR #77), pitch art, FDR/xG/CS scales, badges, photos.
- Verified locally with an offline data layer (FPL API unreachable from the build sandbox): no page-wide overflow at 320/390/768/1024/1100/1440/1920px, no JS errors, tab switching, dark/light, skip link. Filled-data states were not visually verified. Not deployed; Vercel quota status unchanged.

## 2026-12-25 — Optimizer, FPL Data integrity, and semantic themes
- Counted scores include expected autosubs from FPL Data scenarios or coherent minutes. Bench Boost is valued net of those autosubs.
- Transfer, hit, captaincy, and chip decisions share `select_counted_lineup`. Chip Lab uses joint transfer + chip evaluation across both chip pools.
- Candidate shortlists use marginal squad value and keep mid-price upgrades. Selling prices follow the half-the-rise rule.
- Incoherent minute rows are blocked. A late FPL Data refresh keeps the last verified edition with a stale diagnostic.
- Light mode is a real token theme. Canonical FDR colours, pitch art, badges, and photos stay unrecoloured.
- Design-system tokens are the shared layer for dark and light. Body labels and tabs are at least 12px; standalone controls are 40–44px.
- Local unit tests: 173 passed, 19 skipped. Live deployment remains a separate check.

## 2026-12-25 — Keeper budget, continuity, and rival-aware plans
- Bench goalkeeper value is starter non-appearance EV. A nailed starter collapses that value toward zero.
- Expensive bench-keeper upgrades are blocked unless the starter is absent or the counted EV edge is clear.
- Continuity penalties reduce day-to-day plan flip-flops. Rank posture and mini-league rivals adjust the top plans; missing rivals fall back to FPL Data rank-tier EO.
- Compare Plans shows rival interaction when rival squads are loaded.
- The FPL Data bridge reads 4-bin minutes, congestion, set-piece role, and `price_change_signal` when a snapshot includes them, and falls back to appearance and 60+ probabilities otherwise.
- When `exports/metrics_current/scenarios.json` is published, transfer, chip, and rival scoring use those probability-weighted joint scenarios. If the file is absent or does not cover the compared players, the condensed minutes distribution is used.

## 2026-12-25 — Never-block FPL Data fallback and live official overlay
- An FPL Data edition older than 8–12 hours, or delayed across a deadline while the next gameweek build is running, stays in use. Recommendations continue with a non-blocking `STALE_EDITION` diagnostic that includes age in hours.
- The last verified edition is retained in memory and on disk. A failed refresh reopens that verified edition instead of withholding forecasts. Math is never invented.
- Every solve overlays live official FPL `bootstrap-static` fields: injuries and chance of playing, `now_cost` with half-the-rise selling prices, and live transfer/price-change pressure.
- Newly ruled-out players (`status` `i`/`s`/`u` or chance 0) have next-GW minutes, bins, and xPts zeroed. Chance 25/50/75 scales minutes, 4-bin probabilities, and xPts only when live availability is lower than the snapshot.

## 2026-12-25 — Active Vercel preview project allowlist
- Preview runtime access now accepts Vercel project `prj_4a5EcSLCLs7rttuB4hZ3zZMCLOmw` as well as `prj_TnVh4fWpTcoLHSsa3JdVspTMscbU`. `VERCEL=1` and `VERCEL_ENV=preview` remain required.
- The active stable preview branch URL is https://fpl-site-git-vercel-python-preview-mukundacity-3793s-projects.vercel.app/. Keep Vercel Authentication enabled. Production, unknown projects, and non-preview environments still fail closed without `VORTEX_PREVIEW_PASSWORD`.
- Local unit tests: 196 passed, 22 skipped. Live deployment remains a separate check after merge.

## December 26, 2026 • Player Insights responsiveness

- The dock opens Insights with player and team Stats and the eight-gameweek Prediction view. Players remains available in More, along with Squad Brief and its existing exports.
- Insights loads its assets on entry. Stats uses the official catalog and an included advanced-statistics snapshot, with optional fixture data loaded separately. Prediction requests only the player, fixture and forecast fields shown in the table. The measured GW17 response fell from 971,461 to 78,522 compressed bytes. Immutable provider downloads are reused within each worker. Requests start from navigation or explicit refresh, and empty responses settle with retry controls.
- Interactive reads keep bounded wait times. Planner computation retains its explicit request budget. The header logo uses the existing artwork at 675 × 225 pixels and browser caching. Home also loads 144-pixel versions of all four chip images, preserving the full-size original artwork.
- Regression coverage exercises 800 player rows, failed and empty responses, explicit retry, search, team stats, eight-week forecast pagination and switching between tabs. Confirm the matching deployment and protected URL after merge.
- Live-source verification returned 686 official player records and 551 advanced-stat records. The current FPL Data forecast expanded to 129,489,853 bytes, above the site's 100 MB limit. A bounded local diagnostic with additional headroom then failed the pinned team's probability validation. Insights displays a retryable verification message when every forecast value is missing. For cold requests during GW17, the site can reopen the verified FPL Data publication at `d95e0ad9ff3d054f5bf0be97d4ac0d36d6dc1372` after current and cached editions fail. The normal validators still check the release receipt, deadline, roster and fixtures, and the site labels recovery data as stale. A successful current edition supersedes it.

## 2027-01-02 — Page title contract

The Mini League heading remains the reference: Inter, weight 950, line-height 1.15, `clamp(29px, 3.5vw, 43px)`, mint `#67f4c0` in dark mode, left aligned in a space-between row. A later design-system rule had reduced section titles to 12px and recoloured Mini League titles. The shared contract is the last block in `ui_upgrade/design-system.css`. Primary route titles use that size. The Home gameweek stepper and the 80px top tagline use the same type at a smaller size so narrow screens do not overflow. Light mode darkens mint to `#067647` and Mini League gold to `#8a5a00` for contrast. The desktop rail shows an FPL VORTEX header. Canonical FDR colours, pitch art, formulas and storage keys are unchanged. Not a production promotion.
