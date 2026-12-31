"""Export website fixture data from an immutable, verified MY-FPL-DATA edition."""
from datetime import datetime, timezone, timedelta
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from vortex_math_bridge import open_team_edition, provider_history_pending
from site_fdr import validated_rows, instant


def build_export(forecast, receipt, source_ref, boot, fixtures, *, now=None, supplemental=None):
    now = now or datetime.now(timezone.utc)
    if not re.fullmatch(r"[0-9a-f]{40}", source_ref):
        raise ValueError("Invalid MY-FPL-DATA checkout identity")
    edition = open_team_edition(forecast=forecast, forecast_receipt=receipt,
        source_ref=source_ref, bootstrap=boot, fixtures=fixtures, now=now)
    if edition.stale:
        raise ValueError("Canonical MY-FPL-DATA forecast is stale; retaining previous website export")
    teams = {int(t["id"]): t for t in boot["teams"]}
    future = [f for f in fixtures if f.get("event") is not None and f.get("kickoff_time")
              and not f.get("finished") and not f.get("started") and instant(f["kickoff_time"]) > now]
    expected = {(int(f["id"]), int(f[side])) for f in future for side in ("team_h","team_a")}
    rows = []
    for fx in future:
        sides = {}
        for key in ("team_h", "team_a"):
            tid = int(fx[key])
            matches = [r for r in edition.team_rows(tid, int(fx["event"])) if r["fixture_id"] == fx["id"]]
            if len(matches) != 1:
                raise ValueError(f"Canonical FDR coverage incomplete for fixture {fx['id']}")
            sides[tid] = matches[0]
        for tid, model in sides.items():
            home = model["home"]
            opp = int(fx["team_a"] if home else fx["team_h"])
            odds = model["odds"]
            win = odds["home_win_probability" if home else "away_win_probability"]
            loss = odds["away_win_probability" if home else "home_win_probability"]
            draw = odds["draw_probability"]
            rows.append(dict(fixture_id=fx["id"], gameweek=fx["event"], team_id=tid,
                opponent_id=opp, venue="H" if home else "A", kickoff=fx["kickoff_time"],
                attack_fdr=model["attack_fdr"], defence_fdr=model["defence_fdr"],
                overall_fdr=model["overall_fdr"], projected_goals=model["projected_goals"],
                projected_goals_against=sides[opp]["projected_goals"],
                cs_probability=model["clean_sheet_probability"], win_probability=win,
                draw_probability=draw, loss_probability=loss,
                expected_league_points=3*win+draw, status="current research forecast",
                finished=False, started=False))
    payload = dict(format_version=2, source="MY-FPL-DATA", source_ref=source_ref,
        forecast_sha256=receipt["forecast_sha256"], season=receipt["season"],
        model_version=receipt["selected_math"]["team_fdr"], selected_model="MY-FPL-DATA canonical",
        as_of_utc=edition.calculated_at, prediction_as_of_utc=edition.calculated_at,
        generated_at_utc=now.isoformat(), execution_mode="live", stale=False,
        teams=[{k:t[k] for k in ("id","code","name","short_name") if k in t} for t in teams.values()],
        rows=rows, coverage={"validated_future_sides":len(expected)},
        hub_inputs={"status":"verified_canonical", "digest":receipt["forecast_sha256"],
                    "fixtures":len(future)})
    pending = provider_history_pending(receipt)
    if pending is not None:
        payload["provider_history_pending"] = pending
    # The calendar is a separate observational feed. Do not relabel older
    # competition events as freshly verified with the new forecast timestamp.
    if isinstance(supplemental, dict):
        try:
            from fpl_fdr.schedule import validate
            from site_competitions import ALLOWED
            validate(supplemental, list(teams.values()), {"allowed_types":ALLOWED})
            if -timedelta(minutes=5) <= now-instant(supplemental["as_of_utc"]) <= timedelta(hours=24):
                payload["supplemental_schedule"] = supplemental
        except (KeyError, ValueError, TypeError):
            pass
    verified = validated_rows(payload, fixtures, teams, now=now)
    if not expected or expected != set(verified):
        raise ValueError(f"Canonical FDR coverage incomplete: {len(verified)} of {len(expected)}")
    return payload


def main():
    source = ROOT / "forecast-source"
    ref = subprocess.check_output(["git","-C",str(source),"rev-parse","HEAD"], text=True).strip()
    stage = source / "exports" / "metrics_current"
    receipt = json.loads((stage / "receipt.json").read_text())
    boot = json.loads((ROOT / "data/fpl_api/bootstrap.json").read_text())
    fixtures = json.loads((ROOT / "data/fpl_api/fixtures.json").read_text())
    dest = ROOT / "data" / "fdr" / "forecasts.json"
    supplemental = None
    if dest.is_file():
        supplemental = json.loads(dest.read_text()).get("supplemental_schedule")
    # Verify compressed bytes, digest, scope, timestamps, complete matching
    # fixture identities and all forecast sides before an atomic replacement.
    payload = build_export((stage / "current-predictions.json.gz").read_bytes(),
        receipt, ref, boot, fixtures, supplemental=supplemental)
    dest.parent.mkdir(parents=True, exist_ok=True)
    pending = dest.with_suffix(".tmp")
    pending.write_text(json.dumps(payload,separators=(",", ":"),allow_nan=False), encoding="utf-8")
    os.replace(pending, dest)
    print(f"Published {len(payload['rows'])} verified canonical fixture sides from {ref}")

if __name__ == "__main__":
    main()
