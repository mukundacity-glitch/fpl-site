"""Read-only audit against SHA-matched MY-FPL-DATA metrics-only edition.
Usage: python scripts/solver_p4_canonical_audit.py EDITION_DIR DATA_REPO_ROOT
Use the actual upstream validator from the read-only source revision.
"""
import sys,json,hashlib
from pathlib import Path
from math import isclose
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(Path(sys.argv[2]).resolve())]
from consumer.verify_forecast import read_metrics
from vortex_math_bridge import PublishedBank
from solver_math import validate_pool,attach_distribution,appearance
from vortex_math_site import decision_ready
from types import SimpleNamespace
receipt,doc=read_metrics(sys.argv[1],allow_retain=False)
start=receipt["start_gameweek"]
bank=PublishedBank(doc,{"gameweek":start})
rows={(r["player_id"],r["gameweek"]):r for r in doc["tables"]["player_gameweek"]}
roster={p["player_id"]:p for p in doc["roster"]}
pool=[];count=0;fixture_count=0
for player_id,p in roster.items():
    weeks=[]
    for gw in range(start,receipt["through_gameweek"]+1):
        src=rows[player_id,gw];w=bank.player(player_id,gw)
        assert w["xpts"]==src.get("gameweek_expected_points",src.get("analytical_xpts")), (player_id,gw,"points")
        assert w["xmins"]==src.get("expected_minutes"), (player_id,gw,"minutes")
        for f in w["fixtures"]:
            fixture_count+=1
        count+=1
        weeks.append(dict(w,gw=gw,minute_event_violations=0))
    pool.append(dict(id=player_id,source_ref=receipt["forecast_sha256"],price_tenths=round(p["price"]*10),weeks=weeks))
# Existing decision pool excludes missing or incoherent forecasts, not zero-fills.
eligible=[p for p in pool if decision_ready(p,range(min(10,39-start)))]
before=[(p["id"],[(w["xpts"],w["xmins"]) for w in p["weeks"]]) for p in eligible]
attach_distribution(eligible,SimpleNamespace(published_rows=rows))
assert before==[(p["id"],[(w["xpts"],w["xmins"]) for w in p["weeks"]]) for p in eligible]
validate_pool(eligible,min(10,39-start),start)
print(json.dumps({"run_id":receipt["run_id"],"receipt_sha256":receipt["forecast_sha256"],
                  "freshness":receipt["freshness"],"player_gameweek_parity":count,"fixture_rows":fixture_count,
                  "eligible_for_10gw":len(eligible),"supported_appearance_weeks":sum(appearance(w) is not None for p in eligible for w in p["weeks"][:10]),
                  "distribution_status":doc["metadata"].get("distribution_status"),
                  "calibration_ready":doc["metadata"].get("calibration_plan",{}).get("ready")},indent=2))
