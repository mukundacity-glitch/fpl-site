# FPL VORTEX — Canonical website design and continuation record

Last consolidated: 2026-12-06.
Canonical application branch: `vercel-python-preview`.
Approved application baseline: `bb4e5d1f70c126f09349e7ce1d9ba5d74eb073c2` (PR #28).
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
| Destructive action red | #BE2340 |
| Main text | #F8FAFC |
| Muted text | #A7BACB |
| Border | #294357 |
| Control border | #35536A |

Inter with system-font fallback; tabular numerals for analytics. Clear page and section hierarchy; compact but readable data tables. Standard card radius 14px, shared control radius 8–10px, subtle borders and shadows, 8px shared gap. Target standalone actions 40–44px where practical; preserve density of pitch, table, fixture and chip controls. Restrained 160ms transitions; reduced-motion support; visible keyboard focus. Preserve existing light/dark toggle. Maintain readable layouts at 320, 375, 768, 1024, 1440 and 1920px. Wide data tables may use controlled internal scroll; no page-wide overflow. Never recolor canonical FDR, xG/CS scales, injury indicators, team badges, pitch art or player photos as generic UI surfaces. Reset dialog uses neutral Cancel and red destructive confirmation; preserve its working transaction.

## Completed feature and design releases
- #3–#9: canonical FDR only, saved manager ID, compact Home and DEFCON, unified player profile and fixture format, branded PNG sharing and community links.
- #10–#17: Rival Tracker, live and historical comparisons, rank intelligence, watchlist, 100-manager elite samples and public transfer market.
- #18–#21: Mini League Intelligence, compact standings, social/footer and chip icons, rival rank/transfer allowance/finance refresh.
- #22–#24: reversible Plan transfers and switches; row-click replacement, undo, replay FT, persisted manager/rival IDs, four upcoming pitch fixtures and numeric xPts, 20-club fixture matrix and selected GW range.
- #25: right player table shows max eight GWs, canonical FDR with inline xPts, sortable GW/AVG, price movement/IN/OUT and injury flags. Share button no longer blocks AVG.
- #26: single full-width fixture table, transfers immediately below pitch, FDR/Projected Goals/Clean Sheet modes, range selector and sortable headers.
- #27: Gameweek Planner heading, compact toolbar, blue undo/redo, working save/refresh/reset/clear-later/free-transfer controls and native in-app confirmation.
- #28: global premium palette, typography, panels, controls, navigation and CSS-only presentation layer across the website. No change to existing HTML/JS or analytical engine in this PR.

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
PRs #3–#28 all merged into vercel-python-preview. PR #28 final audit palette passed offline tests, JavaScript syntax, PNG export, browser regression and security checks (Actions runs 47699539701 and 47699539708). Full manual screenshot review remains outstanding.

- Final application commit: `bb4e5d1f70c126f09349e7ce1d9ba5d74eb073c2` (PR #28).
- Verified deployment source: `19054a1c896aad6ca2f240dd47b7977d2c739f4b` (application identical to PR #28; documentation-only changes).
- Vercel deployment: `dpl_Hj8FbAjSM3ZaMHZpGmKdkPSm6ArN`, READY.
- Stable protected URL: https://fpl-site-git-vercel-python-preview-ermuku-1848.vercel.app/
- Verified on 2026-12-06: deployment returned HTTP 200, all approved palette tokens and the preceding Plan/fixture/player-market application markers; stable alias reassigned and rechecked HTTP 200 with premium stylesheet and approved accent. The prior quota blocker was cleared for this deployment.
- PR #1 and #2 closed as superseded proposals, not merged into main; zero open PRs at consolidation. The `main` data refresh branch and unique historical branches remain intact. Earlier experimental branches are not active application sources. Branch deletion is not supported by the available repository connector; no unique code, live data, or rollback deployments were removed.

This record is a documentation-only follow-up to the verified deployment. Future agents should inspect the latest branch head and deployment before making changes, preserve the stable origin, and follow the required continuation workflow above.
