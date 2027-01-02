# Shared Plan route, readable league cards, More page titles

- Target: `mukundacity-glitch/fpl-site` only. Branch `fix/shared-plan-optimize` from `origin/vercel-python-preview` at `cbd4a19`. Do not edit MY-FPL-DATA, `main`, billing, or forecast equations.
- Plan and Optimize now share one draft. Plan transfers are sent with the existing search so Optimize prefers not to reverse them. "Use this route in Plan" writes the selected route's named transfers into the Plan draft. Same forecasts, squad rules and scoring. Not a new model.
- Published overall rank, when FPL already loaded it, shows the gap to 5,000 as a count of places. That is not a probability and not a separate Top 5K optimizer. No rank-tier EO field for 5,000 exists in the feed, so no new weight was invented. MY-FPL-DATA was not changed.
- Mini League cards under 1080px keep rank and team on their own full-width rows, with a solid rank band. The scroller is constrained to the page width so a wide card cannot stretch the page. The 1080px fit check is unchanged.
- Ownership, Press, Prices, Injuries, Solver, Chips, Settings and Squad Brief headings use the shared title family at 22–32px. Stylesheet cache key is `design-system.css?v=14`.
- Stitch and Cursor plugins were not available. No Lighthouse score is claimed. No forecast formula changed.
- Next step: run the unit suite and the Rival Tracker browser check, then open a pull request into `vercel-python-preview`.

# League fit, three-gameweek board, official transfer facts


- Target: `mukundacity-glitch/fpl-site` only. Branch `fix/planner-horizon-and-league-fit` from `origin/vercel-python-preview` at `40a563e`. Do not edit MY-FPL-DATA, `main`, billing, protection, or historical data.
- League table: PR #105 merged a fit check that kept a wide table below 1080px, so the Rival Tracker browser test failed at 1024px with every column on. The table uses cards again when the scroller is under 1080px or the table is wider than the scroller. The 720px minimum width on standings is gone. Rank stays 76px when the table itself fits.
- Next three gameweeks: `three_gameweek_board` labels ROLL / TRANSFER / HIT from moves the existing route already scored, and copies net xPts versus the hold. No weights, xPts, FDR, or solver equations changed. The screen says this is not a rank forecast. Top 5K, Top 10K and winning a mini-league are not separate optimizers. Published overall rank is shown only when FPL already loaded it.
- Transfer activity still uses official `transfers_in_event` / `transfers_out_event`. The cards now also show official ownership, season xG / xA / xGI, DEFCON, news, and an Unavailable or Doubt flag from official status and chance of playing. Those season totals are not next-week forecasts and do not replace VORTEX xPts. A transfer count is still not a buy signal.
- SAFE / BALANCED / AGGRESSIVE are unchanged aliases of the existing postures.
- Preview checks now also run when `mini_league.py`, `FPL_VORTEX_9_1_0.py`, or `ui_upgrade/**` change. Stylesheet cache key is `design-system.css?v=13`.
- Stitch and Cursor plugins were not available. No Lighthouse score is claimed. No new forecast formula. GitHub merge into `vercel-python-preview` is not a Vercel billing change. Do not describe production as serving this until a READY deployment is checked.
- Next step: run the unit suite and Rival Tracker browser check, push, open the pull request, and merge only after the GitHub test job is green.

# Planner postures and transfer check — same math, clearer controls

- Target: `mukundacity-glitch/fpl-site` only. Branch `fix/mini-league-full-table`. Do not edit MY-FPL-DATA, `main`, billing, or Vercel settings.
- SAFE / BALANCED / AGGRESSIVE on Optimize call the existing search postures (`protective`, `balanced`, `aggressive`). `safe` is an alias of `protective`. No weights, xPts, FDR, or solver equations changed. Copy states they do not guarantee rank.
- Transfer activity now marks popular names already in the squad and says a transfer count is not a buy signal. Official counts only.
- Light mode text on Planner, Rival Tracker and Plan uses `#0f172a` / `#334155`. Stylesheet cache key is `design-system.css?v=12`.
- Stitch and Cursor plugins were not available. No Lighthouse score is claimed. Production promotion is a GitHub merge of this branch into `vercel-python-preview`, not a billing or Vercel dashboard change.
- Next step: run the unit suite, push, and merge the GitHub pull request if the suite passes.

# Mini League table — full page and readable rank column

- Target: `mukundacity-glitch/fpl-site` only. Work from `audit/page-title-contract`. Do not touch `main`, MY-FPL-DATA, billing, or historical data.
- Confirmed defects: standings kept only 10 of each official page, so the rest of a mini-league looked unloaded. The rank and league-name column was squeezed (6% / 46px) and league names inherited a 12px button size, so the first column was hard to read, especially in light mode.
- Repair: every official row on the page is returned. Private leagues are listed first. Rank and league name stay sticky, 15px, and high contrast (`#f8fafc` on dark, `#0f172a` on white). Widths under 560px use cards where rank and team each take a full row. Live squad detail stays capped at 20 managers so a slow feed cannot hide the table. Official rank and points are shown for everyone. No forecast formula, FDR scale, or storage key changed.
- Not in this change: Planner/Optimize unification, new simulations, or MY-FPL-DATA edits. Those need a separate validated math release. This page can only list leagues the public FPL entry returns.
- Next step: review before any production promotion.

# Page-title contract — audit repair in progress

- Target: `mukundacity-glitch/fpl-site` only. Feature branch from `vercel-python-preview` at `91083ee9f7aebcdbc3d23a9a1701e67ed1ba2d2a`. Do not touch `main`, MY-FPL-DATA, billing, protection, or historical data.
- Confirmed defect: `ui_upgrade/design-system.css` forced `.sectionHead h2` to 12px and every `h2` to `clamp(18px, 2vw, 26px) !important`, and painted headings with body text. That overrode the Mini League page title (`clamp(29px, 3.5vw, 43px)`, weight 950, line-height 1.15, mint `#67f4c0`, flex space-between).
- Repair: a final page-title contract restores that Mini League heading and applies it to the primary title of Fixtures, Rival Tracker, Players, Plan, Optimize and Player Insights. Home's gameweek title and the 80px top tagline share the same family, weight, color and line-height; their sizes stay inside the existing header and stepper so 320px does not overflow. Desktop left rail gets an "FPL VORTEX" header on the same contract, capped at 29px so it fits the 232px rail. Light mode uses `#067647` / `#8a5a00` because the dark mint and gold fail contrast on `#f4f7fb`.
- Versioned `/design-system.css` and `/enhancements.js` responses now cache for 24h. The HTML shell stays `Cache-Control: no-store`. No forecast formulas, FDR scales, or storage keys changed.
- Next step: review the pull request into `vercel-python-preview`. Do not merge until the owner approves. Re-run preview CI on the PR head. This branch is not a production promotion.
- Local evidence: `python -m unittest discover -s tests` — 214 tests, 22 skipped, 0 failures. Hosted JavaScript parsed with `node --check`. Chromium at 320/375/768/1024/1440/1920 in light and dark showed no page errors and no horizontal overflow. Computed Mini League title at 1440 dark: 43px, weight 950, line-height 49.45px, color #67f4c0. Light titles use #067647. Screenshots: `docs/audit/2027-01-02/`.
- Not claimed: Lighthouse LCP/INP/CLS on Vercel, a click-through of every control with a saved squad, or a new forecast model. Stitch was not available. MY-FPL-DATA was not modified.

---

# Solver Recommendations — Phase 7 (implementation validated; awaiting review)

- Target: `mukundacity-glitch/fpl-site`, temporary branch `solver-recommendations-p7`, based on application branch `vercel-python-preview` at `8c3d96133513ff18839d5aebd4282c0aee86a1ff`.
- Scope: Optimize/Team Planner recommendation payload only. Preserve page structure, graphics, layout, assets, forecast producer, MY-FPL-DATA, and the separate main/data branch.
- Existing preview research engine already supplies roll/transfer/hit decisions, whole-squad counted-XI scoring, captain/vice, chip-history handling, sensitivity, and mini-league rival overlays.
- Phase 7 work: expose legal, affordable marginal buy/sell rankings from the existing bounded whole-squad candidate search; add structured action/captaincy/chip rationale; keep expert/elite benchmark explicitly unavailable unless a verified source exists. Do not label mini-league rivals or official ownership as expert picks.
- Evidence constraints: no fabricated risk probabilities, no claim of calibrated expert consensus, no change to canonical forecasts or underlying scoring equations. Preserve the existing research/shadow-only validation status.
- Baseline preview app file SHA: `3db2aed7aca3d8a0794ecf4e73ea57a0a65deedc`; decision engine SHA: `b8d81a90ef041512b2c473eb8cf311ce8cfd66a1`.
- Status: `solver_recommendations.py` and `tests/test_solver_recommendations.py` are committed (`195a2220`, `d42ba800`). `FPL_VORTEX_9_1_0.py` now attaches the structured Phase 7 payload to `planner_paths` and ranks the existing candidate list by legal whole-squad marginal gain for the selected outgoing player (`1b4ef69e`). A follow-up aligns the captain/vice payload to the exact displayed route scorer (`9a83ed25`, `60b0fef1`) and adds a regression test (`99e521c0`). The existing UI structure and styling are unchanged. Initial preview CI run `53084575263` executed 210 tests and exposed two defects: the captaincy test incorrectly required the captain to remain in the opening squad after a legal transfer, and the Home presentation patch used an exact `tpCandidateRows` anchor. The test now checks the selected route squad; `home_pitch_matrix.json` was synchronized to the new renderer while preserving its existing visual replacement. Fix commits: `1791b324` and `cde1e148`. Latest preview run `53084891092` passed on PR head `216062d9f1c4418db9ec0cd53ff44a1c3b0ad88b`: 211 tests, 22 skipped; hosted JavaScript parse; Chrome PNG export; Rival Tracker browser interactions; Player Insights browser interactions. Security scan `53084891138` passed on the same head. Vercel preview check passed and deployment was reported Ready. Shared mathematical release check was skipped as expected (no MY-FPL-DATA changes).
- Next step: obtain a code review against the current PR head and owner approval. Re-run all required checks after any review fix. Merge only after no blocking findings; production promotion/deployment remains a separate release decision.

---

# Local forecast compatibility review · 2026-12-26

This local branch is based on vercel-python-preview at 917070c. No push or deployment was requested. Keep the separate main-based EV solver changes on their own branch.

The reader accepts bounded forecasts up to 180 MB decoded and uses the published reconciled tables for the verified DEFCON edition. It checks captured history, fixture identity, team probabilities and player point and minute totals. Older editions and manual scenarios continue to use the pinned engine. The minutes feasibility check allows floating-point error up to 1e-12 for the probability ordering.

All 204 tests passed with the pinned engine and archived GW16 inputs. Hosted JavaScript parsed successfully. An offline GW17 replay of source 7a9e8cf agreed with the main reader for 686 players over ten weeks. This verifies compatibility only. Before release, recheck the serving branch, current receipt, response time and memory on a staging deployment.

# Previous handoff


## Current task
Allow the active Vercel preview project so the `vercel-python-preview` deployment is not blocked by the app-level 503.

## Status (2026-12-25)
- `vortex_web.py` Preview runtime access now accepts `prj_4a5EcSLCLs7rttuB4hZ3zZMCLOmw` and still accepts `prj_TnVh4fWpTcoLHSsa3JdVspTMscbU`.
- `VERCEL == "1"` and `VERCEL_ENV == "preview"` remain required. Unknown project IDs and non-preview environments still fail closed without `VORTEX_PREVIEW_PASSWORD`.
- `DEPLOYMENT_PREVIEW.md` names `https://fpl-site-git-vercel-python-preview-mukundacity-3793s-projects.vercel.app/` as the active stable preview branch URL.
- Local unit tests: 196 passed, 22 skipped.

## Open items
1. Open a PR targeting `vercel-python-preview` and wait for CI.
2. Live protected preview still needs a matching READY deployment check after merge. Unauthenticated requests currently hit Vercel Authentication first. The previous `ermuku-1848` alias returned HTTP 402 `DEPLOYMENT_DISABLED`.
3. Forecast accuracy is not backtested on the owner's real team.
4. The live GW17 export may still omit `scenarios.json`; the site loads that file when published and otherwise keeps the condensed distribution.
5. The Vortex Math engine pin stays `8f41a940` so candidate-parity fixtures remain valid.

## Next step
Commit, push, open the PR, and watch CI until all checks pass.

## Decisions and notes
- Work on `vercel-python-preview`; follow AGENTS.md.
- Keep both Vercel project IDs so existing tests stay compatible.
- Do not weaken Vercel Authentication or the password fail-closed path.
- User-facing math hub name is FPL Data.
- Canonical FDR colours are unchanged.

## Auto log
<!-- AUTO -->
Updated: 2027-01-02 17:03 UTC on `fix/shared-plan-optimize`

Files in this commit:
- mini_league.py

Previous commits:
- 96c9c03 Share the Plan route with Optimize and keep league cards readable.
- cbd4a19 Merge pull request #106 from mukundacity-glitch/fix/planner-horizon-and-league-fit
- eeb6255 Keep league tables on the page and label the scored three-week route.
- 40a563e Merge pull request #105 from mukundacity-glitch/fix/mini-league-full-table
- 712fb8f Expose the existing planner postures and squad-aware transfer counts.
- 5fad593 Show every official mini-league row and keep the rank column readable.
- 44c5b91 Restore the Mini League heading as the shared page-title contract.
- 91083ee Complete Phase 7 solver recommendations
<!-- /AUTO -->
