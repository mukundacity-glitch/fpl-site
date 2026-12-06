"""Public-only rival tracker for the protected VORTEX web preview."""
import asyncio
import re
import time

import FPL_VORTEX_9_1_0 as vx

MAX_ID = 99_999_999


def valid_id(value):
    return bool(re.fullmatch(r"[1-9][0-9]{0,7}", str(value)))


def estimate_ft(history, first_gw, last_gw):
    """2026/27 rules: one new FT per GW, cap five, WC/FH preserve bank.
    Returns start-of-next-GW estimate only, never private remaining balance.
    Missing history or incompatible hit totals make the estimate unavailable.
    """
    if not (isinstance(first_gw, int) and 1 <= first_gw <= last_gw <= 38):
        return None
    rows = {r.get("event"): r for r in history.get("current", [])}
    chips = {r.get("event"): r.get("name") for r in history.get("chips", [])}
    ft = 1
    for gw in range(first_gw, last_gw + 1):
        row = rows.get(gw)
        if not row:
            return None
        if gw == first_gw:
            continue
        n, hit = row.get("event_transfers"), row.get("event_transfers_cost")
        if type(n) is not int or type(hit) is not int or n < 0 or hit < 0:
            return None
        if chips.get(gw) in ("wildcard", "freehit"):
            if hit:
                return None
        else:
            if hit != 4 * max(0, n - ft):
                return None
            ft = max(0, ft - n)
        ft = min(5, ft + 1)
    return ft if last_gw < 38 else None


def rank_movement(current, previous):
    a, b = current.get("overall_rank"), previous.get("overall_rank")
    return b - a if type(a) is int and type(b) is int and a > 0 and b > 0 else None


def player_visual(pid, pmap, tmap):
    """Use season-local element IDs only for identity; stable PL codes for assets."""
    p = pmap.get(pid)
    if not p:
        return None
    t = tmap.get(p.get("team"), {})
    return {"id": pid, "name": p.get("web_name") or "Unavailable",
            "team": t.get("short_name", ""), "team_id": p.get("team"),
            "code": p.get("code"), "photo": p.get("photo"),
            "has_temporary_code": p.get("has_temporary_code"),
            "photo_urls": vx.player_asset_candidates(p),
            "badge_urls": vx.badge_candidates(t)}


async def manager_snapshot(mid):
    if not valid_id(mid):
        raise ValueError("Invalid FPL manager ID")
    mid = int(mid)
    boot = await vx.bootstrap()
    gw = vx.live_target_gw(boot)
    entry, hist, transfers = await asyncio.gather(
        vx.manager_entry(mid), vx.manager_history(mid), vx.manager_transfers(mid))
    if not isinstance(entry, dict) or entry.get("id") != mid:
        raise ValueError("Manager unavailable")
    rows = sorted((r for r in hist.get("current", []) if isinstance(r.get("event"), int)), key=lambda r: r["event"])
    picks = None
    live = None
    pick_gw = None
    # Only compare a published GW; never relabel a prior squad as current.
    if gw:
        for candidate in dict.fromkeys([gw, max(1, gw - 1)]):
            try:
                p = await vx.manager_picks(mid, candidate)
            except Exception:
                continue
            if isinstance(p, dict) and len(p.get("picks", [])) == 15:
                picks, pick_gw = p, candidate
                break
        if pick_gw:
            live = await vx.live_manager(mid, pick_gw)
    pmap, tmap = vx.maps(boot)
    players = []
    live_rows = {p["id"]: p for p in (live or {}).get("players", [])}
    for pick in sorted((picks or {}).get("picks", []), key=lambda p: p["position"]):
        pid = pick["element"]
        p = pmap.get(pid, {})
        t = tmap.get(p.get("team"), {})
        score = live_rows.get(pid, {})
        players.append({
            "id": pid, "name": p.get("web_name") or "Unavailable",
            "team": t.get("short_name", ""), "team_id": p.get("team"),
            "type": p.get("element_type"), "position": pick["position"],
            "is_captain": bool(pick.get("is_captain")),
            "is_vice": bool(pick.get("is_vice_captain")),
            "mult": score.get("mult"), "points": score.get("points"),
            "contribution": score.get("contribution"), "sub": score.get("sub"),
            "code": p.get("code"), "photo": p.get("photo"),
            "has_temporary_code": p.get("has_temporary_code"),
            "photo_urls": vx.player_asset_candidates(p),
            "badge_urls": vx.badge_candidates(t),
            "price_tenths": p.get("now_cost"),
            "selling_price_tenths": pick.get("selling_price"),
            "status": p.get("status"), "news": p.get("news"),
        })
    # History and transfers must belong to the same public GW as the pitch.
    hrows = [r for r in rows if pick_gw and r["event"] <= pick_gw]
    current = next((r for r in hrows if r["event"] == pick_gw), {})
    previous = next((r for r in hrows if r["event"] == pick_gw - 1), {}) if pick_gw else {}
    eh = (picks or {}).get("entry_history") or {}
    tr = [r for r in transfers if pick_gw and isinstance(r.get("event"), int) and r["event"] <= pick_gw]
    tr = sorted(tr, key=lambda r: (r["event"], str(r.get("time", ""))), reverse=True)
    tr = [{"gw": r["event"], "time": r.get("time"),
           "in": pmap.get(r.get("element_in"), {}).get("web_name") or "Unavailable",
           "out": pmap.get(r.get("element_out"), {}).get("web_name") or "Unavailable",
           "in_player": player_visual(r.get("element_in"), pmap, tmap),
           "out_player": player_visual(r.get("element_out"), pmap, tmap)} for r in tr[:30]]
    chips = [{"name": r.get("name"), "gw": r.get("event")} for r in hist.get("chips", [])
             if pick_gw and isinstance(r.get("event"), int) and r["event"] <= pick_gw]
    first = entry.get("started_event")
    ft = estimate_ft(hist, first, pick_gw) if pick_gw else None
    # Suppress player score placeholders if the official live feed was unavailable.
    if pick_gw and not vx.CACHE_META.get(f"event/{pick_gw}/live/", 0):
        for p in players:
            p.update(points=None, contribution=None, mult=None, sub=None)
    region = str(entry.get("player_region_iso_code_short") or "")
    # FPL's flag assets use the three-letter short code when provided.
    flag = str(entry.get("player_region_iso_code_long") or "")
    keys = ["bootstrap-static/", f"entry/{mid}/", f"entry/{mid}/history/", f"entry/{mid}/transfers/"]
    if pick_gw:
        keys += [f"entry/{mid}/event/{pick_gw}/picks/", f"event/{pick_gw}/live/"]
    stamps = [vx.CACHE_META.get(k, 0) for k in keys]
    fresh = bool(stamps and all(stamps) and time.time() - min(stamps) <= 180)
    # No live score from the scorer when its live data is missing.
    live_stamp = vx.CACHE_META.get(f"event/{pick_gw}/live/", 0) if pick_gw else 0
    official = (live or {}).get("official")
    summary = (live or {}).get("summary") or {}
    return {
        "id": mid, "manager": " ".join(str(entry.get(k) or "").strip() for k in ("player_first_name", "player_last_name")).strip(),
        "team": entry.get("name"), "region": entry.get("player_region_name"), "region_short": region,
        "flag": flag if re.fullmatch(r"[A-Z]{3}", flag) else None,
        "gw": gw, "pick_gw": pick_gw, "next_gw": vx.next_planning_gw(boot),
        "players": players, "chip": (picks or {}).get("active_chip"),
        "bank": eh.get("bank"), "value": eh.get("value"), "hits": eh.get("event_transfers_cost"),
        "next_ft": ft, "official_rank": current.get("overall_rank"), "rank_change": rank_movement(current, previous),
        "official_total": current.get("total_points"), "gw_rank": current.get("rank"),
        "live_net": official.get("net_points") if official else summary.get("live_points") if live_stamp else None,
        "live_total": official.get("total_points") if official else summary.get("projected_total") if live_stamp else None,
        "final": bool(official), "transfers": tr, "chips": chips,
        "past": [{"season": r.get("season_name"), "rank": r.get("rank"), "points": r.get("total_points")}
                 for r in hist.get("past", [])],
        "fresh": fresh, "oldest_source": min(stamps) if stamps and all(stamps) else None,
        "live_age": time.time() - live_stamp if live_stamp else None,
    }


def apply(page):
    anchors = {
        "['ownership','Ownership']": "['rivals','Rival Tracker'],['ownership','Ownership']",
        "const PRIMARY_TABS=['pitch','manualplan','players','planner'];": "const PRIMARY_TABS=['pitch','manualplan','rivals','players','planner'];",
        'const VX_NAV_ICONS={': 'const VX_NAV_ICONS={"rivals":"<circle cx=\'8\' cy=\'7\' r=\'3\'/><circle cx=\'17\' cy=\'7\' r=\'3\'/><path d=\'M2 19v-2a6 6 0 0 1 12 0v2M15 12a5 5 0 0 1 7 5v2M10 21h4\'/>",',
        '<section id="ownership" class="page"></section>': '<section id="rivals" class="page"></section><section id="ownership" class="page"></section>',
        "if(id==='ownership')renderOwnership();": "if(id==='rivals')rvOpen();if(id==='ownership')renderOwnership();",
        "</style></head>": CSS + "\n</style></head>",
        "</script></body></html>": JS + "\n</script></body></html>",
    }
    for old, new in anchors.items():
        if page.count(old) != 1:
            raise RuntimeError("Rival Tracker integration anchor changed: " + old)
        page = page.replace(old, new, 1)
    return page


CSS = r'''
/* Rival Tracker: scoped, inherits VORTEX light/dark tokens. */
#rivals .rv-panel{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:14px;margin:10px 0;min-width:0}
#rivals h2,#rivals h3{margin:0 0 9px;overflow-wrap:anywhere}
#rivals .rv-sub{color:var(--muted);font-size:12px;line-height:1.55}
#rivals .rv-controls{display:flex;align-items:center;flex-wrap:wrap;gap:8px;margin:10px 0}
#rivals .rv-controls input{flex:1;min-width:140px;max-width:240px}
#rivals button:focus-visible,#rivals input:focus-visible,#rivals a:focus-visible{outline:2px solid var(--cyan);outline-offset:3px}
#rivals .rv-scroll{overflow:auto;max-width:100%;scrollbar-width:thin}
#rivals table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;font-size:12px}
#rivals th,#rivals td{padding:10px 8px;border-bottom:1px solid var(--line);text-align:left;white-space:nowrap}
#rivals th{color:var(--muted);background:var(--panel2)}
#rivals a{color:var(--cyan)}
#rivals .rv-flag{width:23px;height:15px;object-fit:contain;vertical-align:middle;margin-right:6px}
#rivals .rv-positive{color:var(--green)}#rivals .rv-negative{color:var(--red)}
#rivals .rv-pitches{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
#rivals .rv-pitch{position:relative;background:repeating-linear-gradient(180deg,var(--pitch1) 0 50px,var(--pitch2) 50px 100px);border:1px solid #ffffff66;border-radius:12px;padding:10px 3px;overflow:hidden}
#rivals .rv-pitch:before{content:'';position:absolute;inset:8px;border:1px solid #ffffff66;border-radius:3px;pointer-events:none}
#rivals .rv-pitch:after{content:'';position:absolute;left:8px;right:8px;top:50%;border-top:1px solid #ffffff66;pointer-events:none}
#rivals .rv-row{display:flex;justify-content:center;gap:4px;position:relative;z-index:1;min-height:82px;margin:3px 0}
#rivals .rv-player{flex:0 1 74px;min-width:0;text-align:center;position:relative;color:white;font-size:11px}
#rivals .rv-player .rv-photo{display:block;width:100%;height:56px;object-fit:contain;object-position:bottom}
#rivals .rv-name,#rivals .rv-score{display:block;background:#36013a;color:white;border-radius:3px;padding:3px 1px;overflow-wrap:anywhere;line-height:1.2}
#rivals .rv-score{background:#e6ffe8;color:#14271a;font-weight:800;margin-top:2px}
#rivals .rv-arm{position:absolute;right:0;top:0;color:#36013a;background:#fff;border-radius:50%;font-weight:900;padding:3px 5px}
#rivals .rv-diff .rv-name{background:#0c3159;box-shadow:inset 0 -2px #38d9ff}
#rivals .rv-bench{display:flex;gap:4px;justify-content:center;background:var(--panel2);padding:8px 3px;border-radius:8px;margin-top:6px}
#rivals .rv-bench .rv-player{color:var(--text)}
#rivals .rv-metrics{display:grid;grid-template-columns:repeat(auto-fit,minmax(110px,1fr));gap:8px}
#rivals .rv-metric{padding:9px;background:var(--panel2);border:1px solid var(--line);border-radius:9px}
#rivals .rv-metric strong{font-size:20px;display:block}
#rivals .rv-error{color:var(--red);overflow-wrap:anywhere}
#rivals .rv-advice{line-height:1.55;margin:10px 0;padding:10px;border:1px solid var(--line);border-radius:8px}
@media(max-width:600px){#rivals .rv-pitches{grid-template-columns:1fr}#rivals .rv-row{min-height:89px}}
@media(prefers-reduced-motion:reduce){#rivals *{animation:none!important;transition:none!important}}

/* Premium VORTEX rival graphics; no styles outside this tab. */
#rivals{--rv-gold:#ffcf69;--rv-mint:#67f4c0;--rv-blue:#83caff;--rv-violet:#c8b2ff;--rv-ink:#eaf5ff;--rv-muted:#b8cfe1;font-size:16px;line-height:1.5}
html[data-theme=light] #rivals{--rv-gold:#805400;--rv-mint:#086944;--rv-blue:#145e99;--rv-violet:#6240a0;--rv-ink:var(--text);--rv-muted:var(--muted)}
#rivals .rv-panel{padding:clamp(12px,1.5vw,24px);border-radius:18px;background:linear-gradient(145deg,var(--panel2),var(--panel));box-shadow:0 8px 24px #0002;margin:15px 0}
#rivals h2{font-size:clamp(29px,4vw,48px);font-weight:950;letter-spacing:.045em;line-height:1.15;color:var(--rv-mint);margin:0 0 10px;text-transform:uppercase}
@supports(background-clip:text){#rivals h2{background:linear-gradient(100deg,var(--rv-gold),var(--rv-mint) 45%,var(--rv-blue) 85%);background-clip:text;color:transparent}}
#rivals h3{font-size:clamp(19px,2.1vw,26px);font-weight:900;line-height:1.25;color:var(--rv-blue);letter-spacing:.035em;text-transform:uppercase;margin:0 0 12px}
#rivals h3.rv-history-heading{color:var(--rv-gold);border-bottom:2px solid var(--rv-gold);padding-bottom:12px}
#rivals h3.rv-subheading{font-size:clamp(18px,1.6vw,23px);margin:22px 0 10px;color:var(--rv-mint)}
#rivals .rv-sub,#rivals p{font-size:15px;line-height:1.6;color:var(--rv-muted)}
#rivals .rv-controls{gap:10px;margin:15px 0}
#rivals .rv-controls input,#rivals .btn{min-height:44px;font-size:13px;font-weight:850;letter-spacing:.02em}
#rivals .btn{background:linear-gradient(135deg,#14504b,#17394e);border:1px solid #55cbb4;color:#eafff9;border-radius:10px;padding:9px 13px}
#rivals .btn:disabled{opacity:.6}
#rivals .rv-scroll{border:1px solid var(--line);border-radius:12px;margin:8px 0 12px}
#rivals table{font-size:15px;border-collapse:separate;border-spacing:0}
#rivals th{font-size:13px;text-transform:uppercase;letter-spacing:.04em;font-weight:900;background:#183b55;color:#e6f4ff}
#rivals td,#rivals th{padding:12px 13px;text-align:left}
#rivals tbody tr:nth-child(odd) td{background:var(--panel)}
#rivals tbody tr:nth-child(even) td{background:var(--panel2)}
#rivals tbody tr:hover td{box-shadow:inset 0 -1px var(--rv-blue)}
#rivals td{font-weight:650}
#rivals td small{font-size:13px;color:var(--rv-muted)}
#rivals td.rv-positive{color:var(--rv-mint);font-weight:900}
#rivals td.rv-negative{color:var(--red);font-weight:900}
#rivals .rv-metrics{grid-template-columns:repeat(auto-fit,minmax(min(100%,150px),1fr));gap:10px}
#rivals .rv-metric{background:var(--panel2);border:1px solid var(--line);border-top:3px solid var(--rv-blue);padding:14px;border-radius:12px;font-size:14px;font-weight:800}
#rivals .rv-metric strong{font-size:clamp(24px,3vw,32px);line-height:1.2;color:var(--rv-blue);margin-top:7px}
#rivals .rv-wallet .rv-metric:nth-child(1){border-top-color:var(--rv-mint)}
#rivals .rv-wallet .rv-metric:nth-child(1) strong{color:var(--rv-mint)}
#rivals .rv-wallet .rv-metric:nth-child(2){border-top-color:var(--rv-gold)}
#rivals .rv-wallet .rv-metric:nth-child(2) strong{color:var(--rv-gold)}
#rivals .rv-wallet .rv-metric:nth-child(3){border-top-color:var(--rv-violet)}
#rivals .rv-wallet .rv-metric:nth-child(3) strong{color:var(--rv-violet)}
#rivals .rv-ft-note{border-left:4px solid var(--rv-gold);padding:12px 14px;background:var(--panel2);border-radius:8px;margin:14px 0;color:var(--rv-gold);font-size:14px}
#rivals .rv-ft-note p{margin:3px 0 0}
#rivals .rv-chips{display:flex;flex-wrap:wrap;gap:8px}
#rivals .rv-chip{display:flex;align-items:center;gap:12px;border-radius:9px;padding:9px 12px;background:#173954;color:#effaff;font-size:14px;border:1px solid #6a99bf}
#rivals .rv-chip b{text-transform:uppercase}
#rivals .rv-chip small{font-size:13px;font-weight:800;white-space:nowrap;background:#0003;padding:2px 6px;border-radius:4px}
#rivals .rv-chip-bb{background:#165348;border-color:#54ddac}
#rivals .rv-chip-fh{background:#20487e;border-color:#80b9ff}
#rivals .rv-chip-tc{background:#67431a;border-color:#e9ba64}
#rivals .rv-chip-wc{background:#513779;border-color:#c3a2ff}
#rivals .rv-transfer-table{min-width:0;table-layout:fixed}
#rivals .rv-transfer-table th:first-child{width:62px}
#rivals .rv-transfer-table th:nth-child(2){background:#742f3c;color:#fff}
#rivals .rv-transfer-table th:nth-child(3){background:#155c43;color:#fff}
#rivals .rv-transfer-table td{white-space:normal;vertical-align:middle;padding:8px}
#rivals .rv-transfer-table .rv-out{background:linear-gradient(90deg,#c7455620,transparent),var(--panel)}
#rivals .rv-transfer-table .rv-in{background:linear-gradient(90deg,#29bc7920,transparent),var(--panel)}
#rivals .rv-gw{display:inline-block;border-radius:7px;background:#1d4565;color:#f1faff;font-weight:900;padding:5px 9px}
#rivals .rv-identity{display:flex;align-items:center;gap:9px;min-width:0}
#rivals .rv-identity-text{display:flex;flex-direction:column;min-width:0;overflow-wrap:anywhere}
#rivals .rv-avatar{width:46px;height:54px;flex:0 0 46px;background:var(--panel2);border:1px solid var(--line);border-radius:9px;overflow:hidden}
#rivals .rv-history-photo{width:100%;height:100%;object-fit:contain;object-position:bottom;display:block}
#rivals .rv-clubline{display:flex;align-items:center;gap:5px;font-size:12px;color:var(--rv-muted);font-weight:750;margin-top:3px}
#rivals .rv-club{width:19px;height:19px;object-fit:contain}
#rivals .rv-club[hidden],#rivals .rv-pitch-club[hidden]{display:none}
#rivals .rv-pitch{background:repeating-linear-gradient(180deg,#16824b 0 53px,#116e40 53px 106px);padding:12px 6px}
#rivals .rv-player{font-size:13px;flex-basis:90px;line-height:1.25}
#rivals .rv-player .rv-photo{height:clamp(55px,5.8vw,86px)}
#rivals .rv-row{min-height:108px}
#rivals .rv-name,#rivals .rv-score{font-weight:850;padding:4px 2px}
#rivals .rv-pitch-club{position:absolute;top:2px;left:1px;width:19px;height:19px;object-fit:contain;filter:drop-shadow(0 1px 2px #0008)}
#rivals .rv-arm{font-size:12px}
#rivals .rv-bench{padding:12px 5px;gap:6px}
#rivals .rv-advice{padding:15px;background:var(--panel2);border-left:3px solid var(--rv-mint);font-size:15px}
#rivals .rv-season-table td:nth-child(2){color:var(--rv-gold);font-weight:900}
#rivals .rv-season-table td:nth-child(3){color:var(--rv-mint);font-weight:900}
@media(max-width:600px){#rivals .rv-panel{padding:11px}#rivals table{font-size:14px}#rivals th{font-size:12px}#rivals .rv-transfer-table th:first-child{width:42px}#rivals .rv-transfer-table th,#rivals .rv-transfer-table td{padding:7px 5px}#rivals .rv-transfer-table .rv-identity{gap:5px}#rivals .rv-transfer-table .rv-avatar{width:32px;height:42px;flex-basis:32px}#rivals .rv-transfer-table .rv-identity-text{font-size:13px}#rivals .rv-gw{padding:4px 6px}#rivals .rv-player{font-size:11px}#rivals .rv-row{min-height:94px}#rivals .rv-pitch-club{width:15px;height:15px}}


/* Bottom navigation only: six stable destinations with distinct accents. */
.footer{background:linear-gradient(180deg,#071421f7,#07111dfc);border-top:1px solid #345a72;box-shadow:0 -5px 25px #0005;backdrop-filter:blur(16px)}
.footer #tabsBottom{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));max-width:1080px;gap:7px;padding:5px 3px;overflow:visible}
.footer #tabsBottom .tab{--nav-accent:#83caff;display:flex;flex-direction:row;justify-content:center;align-items:center;min-width:0;min-height:53px;gap:7px;padding:8px 5px;background:linear-gradient(145deg,#183449,#102338);border:1px solid #36536d;border-radius:12px;font-size:clamp(11px,1.25vw,15px)!important;font-weight:900;color:#e1f0fa;line-height:1.18;letter-spacing:.015em;box-shadow:0 2px 6px #0003}
.footer #tabsBottom .tab span{min-width:0;overflow-wrap:normal;text-align:center}
.footer #tabsBottom .tab .vxNavIcon{color:var(--nav-accent);width:22px;height:22px;flex-basis:22px}
.footer #tabsBottom .tab[data-tab=pitch]{--nav-accent:#ffd06c}
.footer #tabsBottom .tab[data-tab=manualplan]{--nav-accent:#67edc2}
.footer #tabsBottom .tab[data-tab=rivals]{--nav-accent:#ff9caa}
.footer #tabsBottom .tab[data-tab=players]{--nav-accent:#80cbff}
.footer #tabsBottom .tab[data-tab=planner]{--nav-accent:#c8aeff}
.footer #tabsBottom #moreBtn{--nav-accent:#a9bfce}
.footer #tabsBottom .tab.active{border-color:var(--nav-accent);box-shadow:inset 0 -3px var(--nav-accent),0 0 12px #5eb5c822;background:linear-gradient(145deg,#28485a,#102738);color:#fff}
.footer #tabsBottom .tab[data-tab=pitch].active{border-color:var(--nav-accent);color:#fff;background:linear-gradient(145deg,#4b3c24,#172b3a)}
.footer #tabsBottom .tab:focus-visible{outline:2px solid var(--nav-accent);outline-offset:2px}
.footer .moreItem{min-height:44px;border-radius:10px;font-weight:850}
@media(max-width:850px){.footer #tabsBottom{gap:4px}.footer #tabsBottom .tab{flex-direction:column;gap:3px;min-height:59px;padding:5px 2px;font-size:clamp(9px,1.7vw,12px)!important;letter-spacing:0}.footer #tabsBottom .tab .vxNavIcon{width:20px;height:20px;flex-basis:20px}.footer #tabsBottom .tab[data-tab=planner] span{overflow-wrap:anywhere}.footer #tabsBottom .vxNavCaret{display:none}}
@media(max-width:380px){.footer #tabsBottom{gap:3px;padding-inline:0}.footer #tabsBottom .tab{font-size:9px!important;border-radius:8px;min-height:61px}.footer #tabsBottom .tab .vxNavIcon{width:18px;height:18px;flex-basis:18px}}
@media(prefers-reduced-motion:reduce){.footer #tabsBottom .tab{transition:none}}

'''

JS = r'''
const RV_KEY='vortex_rivals_v1';
const RV_VALID=v=>/^[1-9][0-9]{0,7}$/.test(String(v));
const RV={ids:[],data:new Map(),errors:new Map(),selected:null,busy:false,forecast:null,modelBusy:false,updated:null,seq:0};
function rvLoadIds(){const d=storageJson(RV_KEY,[]);RV.ids=Array.isArray(d)?[...new Set(d.map(String).filter(RV_VALID))].filter(x=>x!==String(state.managerId)).slice(0,10):[]}
function rvSave(){try{localStorage.setItem(RV_KEY,JSON.stringify(RV.ids))}catch(e){toast('Browser storage unavailable; IDs will not persist.')}}
function rvOwn(){return RV_VALID(state.managerId)?String(state.managerId):null}
function rvNum(v){return v==null||!Number.isFinite(+v)?'—':Number(v).toLocaleString()}
function rvMoney(v){return v==null||!Number.isFinite(+v)?'—':'£'+(+v/10).toFixed(1)+'m'}
function rvDiff(v){return v==null?'—':(v>0?'+':'')+rvNum(v)}
function rvGap(a,b){return a==null||b==null?null:a-b}
function rvOpen(){rvLoadIds();if(!RV.ids.includes(RV.selected))RV.selected=RV.ids[0]||null;rvDraw();rvRefresh()}
function rvAdd(){const input=$('#rvId'),id=(input?.value||'').trim();if(!RV_VALID(id))return toast('Enter a valid FPL manager ID');if(id===rvOwn()||RV.ids.includes(id))return toast('Manager already tracked');if(RV.ids.length>=10)return toast('Maximum 10 rivals');RV.ids.push(id);RV.selected=id;rvSave();rvDraw();rvRefresh()}
function rvRemove(id){RV.ids=RV.ids.filter(x=>x!==id);RV.data.delete(id);RV.errors.delete(id);if(RV.selected===id)RV.selected=RV.ids[0]||null;rvSave();rvDraw()}
function rvSelect(id){if(!RV.ids.includes(id))return;RV.selected=id;rvDraw()}
async function rvRefresh(){
 if(RV.busy||!$('#rivals')?.classList.contains('active'))return;
 const ids=[...new Set([rvOwn(),...RV.ids].filter(Boolean))], own=rvOwn();
 if(!ids.length)return;
 RV.busy=true;rvDraw();
 try{
  // Two at most; the hosted adapter shares a two-slot semaphore with other tabs.
  for(let i=0;i<ids.length;i+=2){
   if(!$('#rivals')?.classList.contains('active'))break;
   await Promise.all(ids.slice(i,i+2).map(async id=>{
    try{const d=await api('/api/rivals/'+id,{timeout:45000,retries:0});if(String(d.id)!==id)throw Error('Manager ID mismatch');if(RV.ids.includes(id)||id===rvOwn()){RV.data.set(id,d);RV.errors.delete(id)}}
    catch(e){if(RV.ids.includes(id)||id===rvOwn())RV.errors.set(id,'Refresh failed · '+(e.message||'retry'))}
   }));rvDraw();
  }
  RV.updated=Date.now();
 }finally{RV.busy=false;rvDraw()}
}
function rvChipName(name){return ({bboost:'Bench Boost',freehit:'Free Hit','3xc':'Triple Captain',wildcard:'Wildcard',manager:'Assistant Manager'})[name]||name||'No active chip'}
function rvClub(p,cls='rv-club'){
 const urls=(p?.badge_urls||[]).filter(u=>typeof u==='string'&&/^https:\/\/resources\.premierleague\.com\//.test(u));
 if(!urls.length)return '';
 return '<img class="'+cls+'" src="'+esc(urls[0])+'" data-rv-urls="'+esc(JSON.stringify(urls))+'" data-rv-index="0" alt="'+esc((p.team_short||p.team||'Club')+' crest')+'" decoding="async" onerror="rvClubNext(this)">';
}
function rvClubNext(img){let u=[];try{u=JSON.parse(img.dataset.rvUrls||'[]')}catch(_){}const i=+img.dataset.rvIndex+1;if(i<u.length){img.dataset.rvIndex=i;img.src=u[i]}else img.hidden=true}
function rvIdentity(p,name){return '<span class="rv-identity">'+(p?'<span class="rv-avatar">'+imgTag(p,'rv-history-photo')+'</span>':'')+'<span class="rv-identity-text"><b>'+esc(p?.name||name||'Unavailable')+'</b>'+(p?.team?'<span class="rv-clubline">'+rvClub(p)+esc(p.team)+'</span>':'')+'</span></span>'}
function rvPlayer(p,other,bench=false){
 const distinct=!other.has(p.id),cap=p.is_captain?'C':p.is_vice?'V':'';
 return '<div class="rv-player '+(distinct?'rv-diff':'')+'">'+(bench?'<div>'+esc(p.type===1?'GK':p.position-12===1?'1st':p.position-12===2?'2nd':'3rd')+'</div>':'')+imgTag(p,'rv-photo')+rvClub(p,'rv-pitch-club')+(cap?'<span class="rv-arm">'+cap+'</span>':'')+'<span class="rv-name">'+esc(p.name)+'</span><span class="rv-score">'+rvNum(p.contribution)+' pts'+(p.sub?' · '+esc(p.sub):'')+'</span></div>'
}
function rvPitch(d,other){
 const p=d?.players||[],otherIds=new Set((other?.players||[]).map(x=>x.id)),name=d?.team||'No team loaded';
 return '<div class="rv-panel"><h3>'+esc(name)+'</h3><div class="rv-sub">GW '+rvNum(d?.pick_gw)+' · '+rvNum(d?.live_net)+' net points · '+esc(rvChipName(d?.chip))+'</div>'+
 (p.length?'<div class="rv-pitch">'+[1,2,3,4].map(t=>'<div class="rv-row">'+p.filter(x=>x.position<=11&&x.type===t).map(x=>rvPlayer(x,otherIds)).join('')+'</div>').join('')+'</div><div class="rv-bench">'+p.filter(x=>x.position>11).sort((a,b)=>a.position-b.position).map(x=>rvPlayer(x,otherIds,true)).join('')+'</div>':'<p class="rv-sub">Published squad unavailable.</p>')+'</div>'
}
function rvCompare(a,b){
 if(!a||!b||!a.pick_gw||a.pick_gw!==b.pick_gw||!a.players.length||!b.players.length)return '<div class="rv-panel rv-sub">Select a rival and load your own manager on Home. Comparison requires squads from the same published gameweek.</div>';
 const am=new Map(a.players.map(x=>[x.id,x])),bm=new Map(b.players.map(x=>[x.id,x]));
 const ids=[...new Set([...am.keys(),...bm.keys()])];
 const rows=ids.map(id=>{const x=am.get(id),y=bm.get(id);const px=x?x.contribution:0,py=y?y.contribution:0;return {p:x||y,x,y,px,py,g:rvGap(px,py)}}).sort((x,y)=>Math.abs(y.g??0)-Math.abs(x.g??0));
 const common=a.players.filter(p=>bm.has(p.id)).length;
 const metric=(n,v)=>'<div class="rv-metric"><span class="rv-sub">'+n+'</span><strong>'+v+'</strong></div>';
 return '<div class="rv-metrics">'+metric('GW net gap',rvDiff(rvGap(a.live_net,b.live_net)))+metric('Season points gap',rvDiff(rvGap(a.live_total,b.live_total)))+metric('Shared squad',common+'/15')+metric('Your differentials',15-common)+'</div><div class="rv-pitches">'+rvPitch(a,b)+rvPitch(b,a)+'</div><div class="rv-panel"><h3>Player differential ledger</h3><p class="rv-sub">Published XI and bench order; points include effective captain and auto-sub multipliers from the existing live scorer. Transfer hits are separate. Blue names mark players absent from the other squad.</p><div class="rv-scroll"><table><thead><tr><th>Player</th><th>My position / pts</th><th>Rival position / pts</th><th>Net swing</th></tr></thead><tbody>'+rows.map(r=>'<tr><td>'+rvIdentity(r.p,r.p.name)+'</td><td>'+(r.x?rvNum(r.x.position)+' / '+rvNum(r.px):'—')+'</td><td>'+(r.y?rvNum(r.y.position)+' / '+rvNum(r.py):'—')+'</td><td class="'+(r.g>0?'rv-positive':r.g<0?'rv-negative':'')+'">'+rvDiff(r.g)+'</td></tr>').join('')+'<tr><td>Transfer deductions</td><td>'+rvNum(a.hits)+'</td><td>'+rvNum(b.hits)+'</td><td>'+rvDiff(rvGap(b.hits,a.hits))+'</td></tr></tbody></table></div></div>'
}
function rvHistory(d){
 if(!d)return '';
 const ts=d.transfers||[],past=d.past||[],chips=d.chips||[];
 const chipClass={bboost:'bb',freehit:'fh','3xc':'tc',wildcard:'wc',manager:'am'};
 const chipHtml=chips.map(c=>'<span class="rv-chip rv-chip-'+(chipClass[c.name]||'other')+'"><b>'+esc(rvChipName(c.name))+'</b><small>GW '+rvNum(c.gw)+'</small></span>').join('');
 return '<section class="rv-panel rv-history"><h3 class="rv-history-heading">'+esc(d.manager)+' · PUBLIC HISTORY</h3><div class="rv-metrics rv-wallet"><div class="rv-metric"><span class="rv-sub">LAST PUBLIC BANK</span><strong>'+rvMoney(d.bank)+'</strong></div><div class="rv-metric"><span class="rv-sub">EST. NEXT GW FREE TRANSFERS</span><strong>'+rvNum(d.next_ft)+'</strong></div><div class="rv-metric"><span class="rv-sub">LAST PUBLISHED SQUAD VALUE</span><strong>'+rvMoney(d.value)+'</strong></div></div><div class="rv-ft-note"><b>FREE TRANSFER ESTIMATE</b><p>Calculated from public transfer history using 2026/27 rules. Private pre-deadline balances are not visible.</p></div><h3 class="rv-subheading">CHIPS USED</h3><div class="rv-chips">'+(chipHtml||'<p class="rv-sub">No chips published.</p>')+'</div><h3 class="rv-subheading">TRANSFER HISTORY</h3><p class="rv-sub">Player portraits and current club crests from official FPL data. Latest 30 published moves.</p><div class="rv-scroll"><table class="rv-transfer-table"><thead><tr><th scope="col">GW</th><th scope="col">TRANSFER OUT</th><th scope="col">TRANSFER IN</th></tr></thead><tbody>'+(ts.length?ts.map(t=>'<tr><td><span class="rv-gw">'+rvNum(t.gw)+'</span></td><td class="rv-out">'+rvIdentity(t.out_player,t.out)+'</td><td class="rv-in">'+rvIdentity(t.in_player,t.in)+'</td></tr>').join(''):'<tr><td colspan="3">No transfers published.</td></tr>')+'</tbody></table></div><h3 class="rv-subheading">OFFICIAL SEASON FINISHES</h3><div class="rv-scroll"><table class="rv-season-table"><thead><tr><th scope="col">SEASON</th><th scope="col">OVERALL RANK</th><th scope="col">POINTS</th></tr></thead><tbody>'+(past.length?past.slice().reverse().map(t=>'<tr><td>'+esc(t.season)+'</td><td>'+rvNum(t.rank)+'</td><td>'+rvNum(t.points)+'</td></tr>').join(''):'<tr><td colspan="3">No previous seasons published.</td></tr>')+'</tbody></table></div></section>'
}
async function rvModel(){
 const a=RV.data.get(rvOwn()),b=RV.data.get(RV.selected);
 if(RV.modelBusy||!a||!b||!a.pick_gw||a.pick_gw!==b.pick_gw||a.next_gw<=a.pick_gw)return;
 RV.modelBusy=true;RV.forecast=null;rvDraw();
 try{const f=await api('/api/players?horizon=3&start_gw='+a.next_gw,{timeout:120000,retries:0});if(+f.gw!==+a.next_gw||!Array.isArray(f.players))throw Error('Forecast gameweek mismatch');RV.forecast=f}
 catch(e){toast('VORTEX forecast unavailable: '+e.message)}
 finally{RV.modelBusy=false;rvDraw()}
}
function rvSuggestions(d,f){
 if(!d?.players||d.players.length!==15||d.chip==='freehit'||d.pick_gw+1!==f.gw)return [];
 const pool=new Map(f.players.map(p=>[p.id,p])),owned=new Set(d.players.map(p=>p.id)),teamCounts=new Map();
 d.players.forEach(p=>teamCounts.set(p.team_id,(teamCounts.get(p.team_id)||0)+1));
 const options=[];
 for(const out of d.players){
  const old=pool.get(out.id);if(!old||old.horizon_xpts==null||!Number.isFinite(+old.horizon_xpts)||d.bank==null)continue;
  const sale=out.selling_price_tenths, ceiling=sale??out.price_tenths;
  if(ceiling==null)continue;
  for(const p of f.players){
   if(owned.has(p.id)||p.element_type!==out.type||p.status!=='a'||p.xmins<55||p.price_tenths==null||p.price_tenths>ceiling+d.bank)continue;
   if((teamCounts.get(p.team_id)||0)-(p.team_id===out.team_id?1:0)>=3)continue;
   const gain=+p.horizon_xpts- +old.horizon_xpts;if(Number.isFinite(gain)&&gain>0)options.push({out:old,in:p,gain,conditional:sale==null,requiredSale:Math.max(0,p.price_tenths-d.bank)});
  }
 }
 return options.sort((x,y)=>y.gain-x.gain).slice(0,4);
}
function rvAdvice(a,b){
 if(!a||!b||!a.pick_gw||a.pick_gw!==b.pick_gw)return '';
 const f=RV.forecast,ready=f&&+f.gw===+a.next_gw&&a.next_gw>a.pick_gw;
 let html='<div class="rv-panel"><h3>VORTEX rival intelligence</h3><p class="rv-sub">Read-only hypotheses, not revealed transfers. Evaluate three future GWs with the existing VORTEX xPTS, xMins and FDR model. No paid AI. Conditional options use a market-price ceiling and show the required actual sale value.</p><button class="btn" onclick="rvModel()" '+(RV.modelBusy||a.next_gw<=a.pick_gw?'disabled':'')+'>'+(RV.modelBusy?'Calculating…':'ANALYZE NEXT MOVES')+'</button>';
 if(!ready)return html+'</div>';
 const explain=(d,own)=>{
  const choices=rvSuggestions(d,f),pool=new Map(f.players.map(p=>[p.id,p])),enemy=new Set((own?b:a).players.map(p=>p.id));
  const cap=d.chip==='freehit'?null:d.players.filter(p=>p.position<=11).map(p=>pool.get(p.id)).filter(p=>p&&p.xmins>=55).sort((x,y)=>y.next_xpts-x.next_xpts)[0];
  const options=choices.map(x=>'<div class="rv-advice"><b>'+esc(x.out.name)+' → '+esc(x.in.name)+'</b><br>+'+x.gain.toFixed(2)+' squad xPTS across 3 GWs · '+rvMoney(x.in.price_tenths)+' · '+rvNum(x.in.xmins)+' xMins'+(x.conditional?' · needs actual sale value ≥ '+rvMoney(x.requiredSale):' · affordable on last public values')+(enemy.has(x.in.id)?' · reduces differential':' · differential target')+'</div>').join('');
  return '<h3 style="margin-top:14px">'+(own?'Your options':'Possible rival moves')+'</h3>'+(options||'<p class="rv-sub">No plausible improvement found with the available public data. Free Hit squads require a restored baseline. Conditional options require actual selling prices to be checked.</p>')+(cap?'<p>Captain candidate: <b>'+esc(cap.name)+'</b> · '+(+cap.next_xpts).toFixed(2)+' next-GW xPTS (before multiplier; assumes same XI).</p>':'')
 };
 const gap=rvGap(a.live_total,b.live_total);
 return html+'<p class="rv-sub">GW '+rvNum(f.gw)+' · '+esc(f.model||'VORTEX')+' · estimates from last public squad. Alternatives are independent one-transfer scenarios, not a combined plan. Squad xPTS gain is not guaranteed starting-XI gain.</p>'+explain(b,false)+explain(a,true)+'<p class="rv-sub">'+(gap==null?'Points gap unavailable.':gap<0?'Chasing '+rvNum(-gap)+' points: favor high projected-points differentials over copying every rival pick.':gap>0?'Leading by '+rvNum(gap)+' points: preserve strong shared assets and avoid unnecessary hits.':'Level on points: prioritize projected points and captaincy.')+' Verify actual available transfers and sale prices in FPL before acting. Use the existing Optimization and Chips tabs for legal multi-transfer paths and chip strategy.</p></div>'
}
function rvDraw(){
 const root=$('#rivals');if(!root?.classList.contains('active'))return;
 const input=$('#rvId'),typed=input?.value||'',focused=input===document.activeElement;
 const own=rvOwn(),a=RV.data.get(own),b=RV.data.get(RV.selected);
 const records=[...(own?[own]:[]),...RV.ids].map(id=>({id,d:RV.data.get(id),err:RV.errors.get(id),own:id===own}));
 records.sort((x,y)=>(y.d?.live_total??-1)-(x.d?.live_total??-1));
 root.innerHTML='<div class="rv-panel"><h2>RIVAL TRACKER</h2><div class="rv-sub">Official FPL public data · '+RV.ids.length+'/10 rivals · '+(RV.busy?'Refreshing…':RV.updated?'Last refresh attempt '+new Date(RV.updated).toLocaleTimeString():'Ready')+'</div><div class="rv-controls"><input class="input" id="rvId" aria-label="Rival FPL manager ID" inputmode="numeric" placeholder="Enter FPL manager ID" onkeydown="if(event.key===\'Enter\')rvAdd()"><button class="btn" onclick="rvAdd()">ADD MANAGER</button><button class="btn" onclick="rvRefresh()" '+(RV.busy?'disabled':'')+'>REFRESH</button></div><p class="rv-sub">Your own manager: '+(own?esc(own):'not set — add your ID on Home')+'. IDs saved only in this browser. Private changes appear after the deadline. Live points are provisional until FPL finalizes them.</p><div class="rv-scroll"><table><thead><tr><th>Watchlist #</th><th>Manager / country</th><th>Team</th><th>Live total</th><th>GW net</th><th>Official OR</th><th>OR change</th><th>Est. next FT</th><th>GW / status</th><th>Actions</th></tr></thead><tbody>'+records.map((r,i)=>{
 const d=r.d,flag=d?.flag&&/^[A-Z]{3}$/.test(d.flag)?'<img class="rv-flag" alt="'+esc(d.region||'')+'" src="https://fantasy.premierleague.com/img/flags/'+d.flag+'.svg" onerror="this.hidden=true">':'';
 return '<tr><td>'+(i+1)+'</td><td>'+flag+'<a target="_blank" rel="noopener noreferrer" href="https://fantasy.premierleague.com/entry/'+r.id+'/history">'+esc(d?.manager||'ID '+r.id)+'</a>'+(r.own?' · You':'')+'<br><small>'+esc(d?.region||'')+'</small></td><td>'+esc(d?.team||'—')+'</td><td>'+rvNum(d?.live_total)+'</td><td>'+rvNum(d?.live_net)+'</td><td>'+rvNum(d?.official_rank)+'</td><td>'+rvDiff(d?.rank_change)+'</td><td>'+rvNum(d?.next_ft)+'</td><td>GW '+rvNum(d?.pick_gw)+' · '+(r.err?'Stale/error':d?.fresh?'Fresh':d?'Cached / incomplete':'Pending')+'</td><td>'+(r.own?'Home':'<button class="btn" onclick="rvSelect(\''+r.id+'\')">'+(RV.selected===r.id?'SELECTED':'COMPARE')+'</button> <button class="btn" aria-label="Remove manager '+r.id+'" onclick="rvRemove(\''+r.id+'\')">×</button>')+'</td></tr>'
 }).join('')+'</tbody></table></div>'+records.filter(r=>r.err).map(r=>'<p class="rv-error">'+esc(r.id+': '+r.err)+'</p>').join('')+'<p class="rv-sub">Watchlist ordering is by available season points; it is not an all-time global ranking. Historical finishes are shown below. Official FPL does not publish verified X handles or cross-manager 3–7-year all-time rankings.</p></div>'+rvCompare(a,b)+rvAdvice(a,b)+rvHistory(b);
 const next=$('#rvId');if(next){next.value=typed;if(focused)next.focus()}
}
setInterval(()=>{if(document.visibilityState==='visible'&&$('#rivals')?.classList.contains('active'))rvRefresh()},90000);
'''
