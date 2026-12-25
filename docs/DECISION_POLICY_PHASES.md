# VORTEX website decision-engine research acceptance checklist

Scope: existing fpl-site application preview branch. Preserve all graphics, layout, HTML/CSS design, assets, data refresh and publishing. Only the existing button's request/selection/storage logic changes to support the backend output. MY-FPL-DATA remains read-only. Current production main is unchanged.

## 0 Audit
- [x] Source audit of current main `9274c8c92ad5649d9ac77262d1aba0b103e3e354`: `vortex_agent.py` 1956 (raw horizon shortlist), 1875–1877 (12% reserve proxy), 1443–1480 (fixed FT schedule), 58–118 and 1483–1504 (EO and probability proxies), 1561–1619 (approximate substitutions), 1171–1176 (BB additive bench gain), 1545 vs 1567 (different captain rules). In `FPL_VORTEX_9_1_0.py` 727–733 the replay adds bench points on top of counted score.
- [x] Controlled reserve GK reproduction: capped FT, 8 GWs, legal 15-player synthetic squad, elite starting keeper xPts=5 and appearance .95, reserve xPts=0, replacement xPts=4.8 priced the same. The old main optimizer transfers P2→P201; the new counted-XI policy rolls. Five controlled cases and exact inputs reproducible with `scripts/audit_decision_policy.py`.
- [ ] Exact historical user screenshot cannot be reproduced: current website hosting returns HTTP 402 and the exact old squad/projection edition was not saved in this repo. Do not substitute a constructed squad for Mike's authenticated one.

## 1 Rules
- [x] Unique legal squad, quotas and club caps; exact budget and sale price helper (75→78 = 76); fixed-price forecast scenario with supplied sale prices preserved. Unknown sale price is explicitly an assumption, not an authenticated price.
- [x] One FT per ordinary GW capped at five; four points per extra transfer. Atomic combined transfer legality, maximum 20 per GW outside WC/FH; WC/FH retain saved FTs, FH restores squad/bank/sale prices, and cannot be consecutive including GW19/20. Two separate chip pools, live API deadline identities. Unknown chip history withholds chip recommendations.
- [x] Official expiry correction: GW19 is **2027-01-01 18:30 GMT**, per Dec 23 official announcement https://www.premierleague.com/en/news/4362085/how-and-when-to-use-your-chips-in-fpl. No hardcoded date in solver.

## 2 Scoring
- [x] One counted-XI scorer used by transfer search, lineup display and fresh squad/chip strategy; no constant bench credit, no minutes double-multiplier. 100 seeded synthetic squads give matching search and display captain/XI/scores.
- [x] Exact realized score including legal bench order, reserve keeper substitution, captain/vice and BB/TC; scenario evaluator selects XI, bench and captain on the predeadline scenario set (no hindsight). Controlled tests exercise negative points and GK/DEF/bench substitution, BB not double-counted.
- [x] Whole-squad marginal shortlist value and separately considered structural funding moves. Bench-only keeper has zero deterministic counted upside absent actual rotation or BB.
- [ ] Current producer does not publish an approved coherent joint outcome/availability distribution. The production-compatible deterministic path does not fake normal autosub EV or probabilities. Scenario scorer is tested for supplied controlled outcomes; large-scale scenario-based optimization and same-club dependence await approved canonical scenarios, not invented local probabilities.

## 3 Plan comparison
- [x] Bounded beam preserving root roll, transfer, hit and chip alternatives; a separately retained best no-hit path. Optimized roll reuses banked FT at subsequent deadlines. Hits cost four once, use explicit 0.5 free and 1.5 hit point margins before testing. No transfer depth in final two projection GWs.
- [x] Terminal FT reference 1.75 points (sensitivity 2.0), dynamic value from matched rollout with/without additional banked FT, plus small configurable £1m bank preference (0.1 points) for deterministic non-chip comparison. Literal final points separate from discounted search and terminal preference. No double subtraction of option costs. Information-value function computes expected value of information only for supplied verified conditional opportunity distributions; current unavailable value null.
- [x] Five controlled 8-GW comparisons: same literal optimal scores as exact SciPy/HiGHS fixed-price, no-chip MILP on all five. Some first moves differ when ties exist; reserve-keeper and future swing choose roll. See JSON (MILP gap zero in all five). No claim of global optimality in full search.
- [x] Paired outcome vectors on identical locked plans; predictive 80% quantile interval, P(beats roll), exact hit costs and calibrated threshold helper (55%/60%, interval lower bound positive). This is tested on controlled shared paths. Not a claim of real calibrated scenario risk.
- [ ] Fully stochastic plan optimization, verified announcement priors and calibrated paired scenario risk remain gated on the canonical engine release. Decision risk null, information value null, not guessed.

## 4–6 Joint chips, risk, API
- [x] Joint bounded chip/transfer policy carries chip pools, expiry and FH reversion, and compares literal scores. Full WC/FH squad generation is bounded heuristic not guaranteed global optimum. Future second-half chip proposals are provisional when full expiry outside horizon; do not force premature root activation.
- [x] Existing `/api/planner-paths` shape preserved, including transfer rows, players, FTs, bank and chip; added recommendation and comparison data. Existing button sends official history only; selected tab follows solver verdict rather than blindly highest raw score. Private browser decision snapshots are append-only per local team on Solve; no transmission to external service.
- [x] Samples supplied Dec 24: evaluated four distinct Python files in isolation. Sample A legal=False, cost £168.1m, four from a club, crashes with NoneType. Sample B legal=True despite a £124.1m starting squad against £100m; it returns CHIP from synthetic random draws. Samples also omit true WC/FH semantics, separate buy/sell prices, calibrated risk and full formation checks. Do not copy them. Adopted their shared per-scenario vector idea using a stricter scorer, exact legality and paired comparisons. See controlled regression test.
- [ ] Verified rank cohort, calibrated probabilities, and actual scenario-backed transfers: not available today, no accuracy claim.

## 7 Tests and shadow gate
- [x] Retrospective GW16 point-in-time replay with archived verified producer snapshot and official settled result. Five constructed legal squads (not actual user squads), one correlated GW, new 366, incumbent 374, always-roll 331, greedy 378, ownership-greedy 380 actual net points. Mixed evidence; new underperforms old by 8 over the five correlated samples. Not independent, no confidence interval or superiority claim. See JSON and `scripts/replay_decision_policy.py`, pinned before and after sources.
- [x] GW17 live-source dry run used 686 player forecasts, ten GWs, constructed legal squad and observed source edition (not a prediction of the user's live team). Root decision evaluated against optimized roll; no synthetic risk estimates.
- [ ] Authenticated saved historical squads and top-10k cohort not available; no manufactured archive.
- [ ] Six-to-ten prospective gameweeks before driving production decisions. No automatic main merge or activation based on these initial results. Retain ongoing MY-FPL-DATA shadow validation and collect policy results predeadline, then assess against outcomes.
- [ ] Live deployment blocked by Vercel HTTP 402. No billing or protection changes. Actual live Solve unavailable until hosting restored.

The decision candidate is a research-only implementation: code tests do not equal predictive superiority. Existing production math and posting paths are untouched.
