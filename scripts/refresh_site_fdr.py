"""Generate live website FDR data with the imported canonical model (no media or Drive)."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from fpl_fdr.pipeline import run
from site_fdr import validated_rows, instant

def main():
    cache = ROOT / ".fdr-cache"
    dest = ROOT / "data" / "fdr" / "forecasts.json"
    with tempfile.TemporaryDirectory(prefix="site-fdr-") as tmp:
        output = Path(tmp)
        result = run(output, cache, forecast_only=True)
        payload = json.loads((output / "forecasts.json").read_text())
        boot = json.loads((ROOT / "data/fpl_api/bootstrap.json").read_text())
        fixtures = json.loads((ROOT / "data/fpl_api/fixtures.json").read_text())
        teams = {int(t["id"]): t for t in boot["teams"]}
        rows = validated_rows(payload, fixtures, teams)
        now = datetime.now(timezone.utc)
        expected = {(int(f["id"]), int(f[side])) for f in fixtures
                    if f.get("event") is not None and f.get("kickoff_time") and not f.get("finished")
                    and not f.get("started") and instant(f["kickoff_time"]) > now
                    for side in ("team_h", "team_a")}
        if not expected or not expected.issubset(rows):
            raise RuntimeError(f"Fresh FDR coverage incomplete: {len(rows)} valid sides, {len(expected)} required")
        # Publish only the website's inputs, not private provider URLs, raw market feeds,
        # or the video/Drive delivery package.
        keys = ("season", "model_version", "as_of_utc", "prediction_as_of_utc",
                "generated_at_utc", "execution_mode", "stale", "selected_model")
        clean = {k: payload[k] for k in keys}
        from hub_inputs import team_inputs
        clean["hub_inputs"] = team_inputs(boot, fixtures)
        clean["teams"] = [{k: t[k] for k in ("id", "code", "name", "short_name")} for t in payload["teams"]]
        allowed = ("fixture_id", "gameweek", "team_id", "opponent_id", "venue",
                   "kickoff", "attack_fdr", "defence_fdr", "overall_fdr",
                   "projected_goals", "projected_goals_against", "cs_probability",
                   "win_probability", "draw_probability", "loss_probability",
                   "expected_league_points", "status", "finished", "started", "market_weight")
        clean["rows"] = [{k: r[k] for k in allowed} for r in payload["rows"]]

        # Keep the original schedule coverage and fixture identities; never
        # publish provider URLs, credentials or raw provider responses.
        supplement = payload.get("supplemental_schedule") or {}
        event_fields = ("id", "type", "competition_code", "competition", "competition_name",
                        "team_codes", "start_utc", "end_utc", "opponent",
                        "opponent_code", "venue", "venue_basis")
        coverage_fields = ("team_code", "from_utc", "through_utc")
        clean["supplemental_schedule"] = {
            "as_of_utc": supplement.get("as_of_utc") or payload["as_of_utc"],
            "events": [{**{k: e[k] for k in event_fields if k in e},
                        "source": "Canonical VORTEX verified competition schedule"}
                       for e in supplement.get("events", [])],
            "complete_club_coverage": [
                {**{k: c[k] for k in coverage_fields if k in c},
                 "source": "Canonical VORTEX verified coverage assertion"}
                for c in supplement.get("complete_club_coverage", [])],
        }

        clean["coverage"] = {"validated_future_sides": len(expected), "backtest_fixtures": result["backtest_fixtures"],
                             "market_fixtures": result["market_fixtures"]}
        dest.parent.mkdir(parents=True, exist_ok=True)
        pending = dest.with_suffix(".tmp")
        pending.write_text(json.dumps(clean, separators=(",", ":"), allow_nan=False), encoding="utf-8")
        os.replace(pending, dest)
        print(f"Published {len(expected)} fresh fixture sides to {dest.relative_to(ROOT)}")

if __name__ == "__main__":
    main()
