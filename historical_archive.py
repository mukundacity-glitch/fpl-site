"""Read-only historical archive. No provider requests and no forecast regeneration."""
from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
import math
import re
import sqlite3
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PREFIX = "data/historical_archive/"
ADVANCED_MODEL = "VORTEX-V2.2-PLAYER-XPTS-HARDENED-DISTRIBUTION"
SEASON = re.compile(r"(\d{4})-(\d{2})\Z")
SHA = re.compile(r"[0-9a-f]{40}\Z")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def season_key(value):
    require(isinstance(value, str), "Missing season")
    value = value.replace("/", "-")
    m = SEASON.fullmatch(value)
    require(m is not None and int(m[2]) == (int(m[1]) + 1) % 100, "Invalid season")
    return value


def instant(value):
    require(isinstance(value, str), "Missing timestamp")
    date = datetime.fromisoformat(value.replace("Z", "+00:00"))
    require(date.tzinfo is not None, "Timestamp must include timezone")
    return date.astimezone(timezone.utc)


def valid_number(value):
    return type(value) in (int, float) and math.isfinite(value)


def integer(value, lo=1, hi=None):
    require(type(value) is int and value >= lo and (hi is None or value <= hi), "Invalid integer")
    return value


def unique(items, key):
    result = {}
    for item in items:
        k = key(item)
        require(k not in result, "Duplicate archive identity")
        result[k] = item
    return result


def git_blob_sha(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def load_index(root=ROOT):
    root = Path(root)
    index = json.loads((root / PREFIX / "source_index.json").read_text())
    require(index.get("schema_version") == 1, "Unsupported index schema")
    entries = unique(index["entries"], lambda e: e["path"])
    for p, e in entries.items():
        require(p.startswith(PREFIX) and ".." not in Path(p).parts and not Path(p).is_absolute(),
                "Invalid archive path")
        require(SHA.fullmatch(e["git_blob_sha"]) and SHA.fullmatch(e["source_commit"]),
                "Invalid source identity")
    return index, entries


def verified_bytes(root, entry):
    path = Path(root) / entry["path"]
    require(path.resolve().is_relative_to(Path(root).resolve() / PREFIX.rstrip("/")),
            "Archive path escapes root")
    raw = path.read_bytes()
    require(git_blob_sha(raw) == entry["git_blob_sha"], "Archive checksum mismatch: " + entry["path"])
    if entry.get("sha256"):
        require(hashlib.sha256(raw).hexdigest() == entry["sha256"], "SHA256 mismatch")
    return raw


def unpack(raw, compressed=False):
    if compressed:
        # A corrupt or oversized archive must fail, not silently consume unbounded memory.
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
            raw = stream.read(32 * 1024 * 1024 + 1)
    require(len(raw) <= 32 * 1024 * 1024, "Archive exceeds size limit")
    return json.loads(raw)


def official_season(boot):
    first = next(e for e in boot["events"] if e["id"] == 1)
    year = instant(first["deadline_time"]).year
    return f"{year}-{(year + 1) % 100:02}"


def official_events(boot):
    return unique(boot["events"], lambda e: integer(e["id"], 1, 38))


def schema(db):
    db.executescript("""
        CREATE TABLE source_file(path TEXT PRIMARY KEY, git_blob_sha TEXT NOT NULL,
            sha256 TEXT NOT NULL, source_repository TEXT NOT NULL,
            source_commit TEXT NOT NULL, source_path TEXT NOT NULL, kind TEXT NOT NULL);
        CREATE TABLE snapshot(season TEXT, gw INTEGER, family TEXT, version TEXT,
            snapshot_id TEXT, generated TEXT, deadline TEXT, source_path TEXT, release_status TEXT,
            PRIMARY KEY(season, family, version, snapshot_id));
        CREATE TABLE prediction(season TEXT, gw INTEGER, family TEXT, version TEXT,
            snapshot_id TEXT, player_id INTEGER, player_code INTEGER, xpts REAL, xmins REAL,
            PRIMARY KEY(season, family, version, snapshot_id, player_id));
        CREATE TABLE outcome(season TEXT, gw INTEGER, version TEXT, snapshot_id TEXT,
            player_id INTEGER, points REAL, minutes REAL,
            PRIMARY KEY(season, version, snapshot_id, player_id));
        CREATE TABLE match_result(season TEXT, provider TEXT, fixture_id TEXT, gw INTEGER,
            source_gameweek INTEGER, observed_at TEXT, home_id INTEGER, away_id INTEGER, home_goals INTEGER, away_goals INTEGER,
            PRIMARY KEY(season, provider, fixture_id, observed_at));
        CREATE TABLE fixture_archive(season TEXT, snapshot_id TEXT, fixture_id INTEGER,
            gw INTEGER, home_id INTEGER, away_id INTEGER,
            PRIMARY KEY(season, snapshot_id, fixture_id));
        CREATE TABLE fdr_archive(season TEXT, snapshot_id TEXT, fixture_id INTEGER,
            gw INTEGER, model_version TEXT, payload TEXT,
            PRIMARY KEY(season, snapshot_id, fixture_id));
        CREATE TABLE actual_player(season TEXT, gw INTEGER, player_id INTEGER, payload TEXT,
            PRIMARY KEY(season, gw, player_id));
        CREATE TABLE completed_week(season TEXT, gw INTEGER, deadline TEXT,
            PRIMARY KEY(season, gw));
    """)


def register_boot(db, boot):
    season = official_season(boot)
    for gw, event in official_events(boot).items():
        if event.get("finished") is True and event.get("data_checked") is True:
            deadline = instant(event["deadline_time"]).isoformat()
            old = db.execute("SELECT deadline FROM completed_week WHERE season=? AND gw=?",
                             (season, gw)).fetchone()
            require(old is None or old[0] == deadline, "Conflicting settled deadline")
            db.execute("INSERT OR IGNORE INTO completed_week VALUES (?,?,?)", (season, gw, deadline))
    return season


def store_predictions(db, meta, rows):
    season, gw, family, version, sid, generated, deadline, path, status = meta
    require(instant(generated) < instant(deadline), "Post-deadline forecast")
    db.execute("INSERT INTO snapshot VALUES (?,?,?,?,?,?,?,?,?)", meta)
    seen = set()
    for pid, code, xp, xm in rows:
        integer(pid)
        integer(code)
        require(pid not in seen, "Duplicate player prediction")
        seen.add(pid)
        require(xp is None or valid_number(xp), "Invalid xPts")
        require(xm is None or (valid_number(xm) and xm >= 0), "Invalid xMins")
        db.execute("INSERT INTO prediction VALUES (?,?,?,?,?,?,?,?,?)",
                   (season, gw, family, version, sid, pid, code, xp, xm))
    require(bool(seen), "Empty prediction cohort")


def phase12_package(db, manifest, players, fixtures, fdr, boot, receipt, attestation, path):
    season = season_key(manifest["season"])
    gw = integer(manifest["gameweek"], 1, 38)
    require(official_season(boot) == season, "Wrong official season")
    event = official_events(boot)[gw]
    generated, deadline = instant(manifest["forecast_timestamp"]), instant(manifest["deadline_time"])
    require(deadline == instant(event["deadline_time"]), "Official deadline mismatch")
    require(generated <= instant(attestation) < deadline, "Missing pre-deadline commit evidence")
    require(manifest.get("immutable_forecast_package") is True and manifest.get("is_pre_deadline") is True,
            "Not an original pre-deadline package")
    require(manifest.get("schema_version") == 12 and manifest.get("phase12_version"), "Invalid Phase 12 manifest")
    version = manifest["phase_versions"]["phase10"]
    require(isinstance(version, str) and bool(version), "Missing model version")
    sid = manifest["snapshot_id"]
    require(isinstance(sid, str) and sid.startswith(f"{season}_GW{gw}_"), "Snapshot identity mismatch")
    require(receipt["source_commit"] and len(players) >= 100, "Incomplete package")
    roster = unique(boot["elements"], lambda p: integer(p["id"]))
    parsed = unique(players, lambda p: integer(p["player_id"]))
    rows = []
    for pid, row in parsed.items():
        require(row["gameweek"] == gw and roster.get(pid, {}).get("code") == row["player_code"],
                "Player season, identity or gameweek mismatch")
        count = integer(row["fixture_count"], 0, 20)
        xp, xm = row["gameweek_expected_points"], row["expected_minutes"]
        require(xm is None or (valid_number(xm) and 0 <= xm <= 90 * count + 1e-8),
                "Invalid fixture-adjusted expected minutes")
        rows.append((pid, row["player_code"], xp, xm))
    flags = manifest.get("production_flags", {})
    status = "research_only" if not flags.get("phase10_decision_release_ready") else "source_release_ready"
    store_predictions(db, (season, gw, "phase12", version, sid, generated.isoformat(),
                          deadline.isoformat(), path, status), rows)
    fixture_map = unique(fixtures, lambda f: integer(f["fixture_id"]))
    for fid, row in fixture_map.items():
        require(row["id"] == fid and row["event"] == row["gameweek"], "Fixture identity mismatch")
        if row["gameweek"] is not None:
            integer(row["gameweek"], 1, 38)
        db.execute("INSERT INTO fixture_archive VALUES (?,?,?,?,?,?)",
                   (season, sid, fid, row["gameweek"], integer(row["team_h"]), integer(row["team_a"])))
    for fid, row in unique(fdr, lambda f: integer(f["fixture_id"])).items():
        fixture = fixture_map[fid]
        require((row["gameweek"], row["home_team_id"], row["away_team_id"]) ==
                (fixture["gameweek"], fixture["team_h"], fixture["team_a"]), "FDR fixture mismatch")
        require(row.get("is_pre_deadline_data") is True and
                instant(row["forecast_timestamp"]) < deadline and bool(row["model_version"]),
                "FDR provenance invalid")
        for k in ("attack_fdr_home", "attack_fdr_away", "defence_fdr_home", "defence_fdr_away"):
            require(valid_number(row[k]) and 1 <= row[k] <= 5, "Invalid original FDR rating")
        db.execute("INSERT INTO fdr_archive VALUES (?,?,?,?,?,?)",
                   (season, sid, fid, row["gameweek"], row["model_version"], json.dumps(row, allow_nan=False)))


def typescript_package(db, doc, path, official):
    season = season_key(doc["season"])
    gw = integer(doc["targetGw"], 1, 38)
    snapshot = doc["snapshot"]
    meta = snapshot["meta"]
    require(doc["schemaVersion"] == 1 and doc["source"] == "prospective-only", "Unknown forecast format")
    require(season_key(meta["season"]) == season and meta["nextEventId"] == gw, "Wrong forecast season/GW")
    event = unique(snapshot["gameweeks"], lambda e: integer(e["id"], 1, 38))[gw]
    generated, retrieved, deadline = map(instant, (doc["computedAt"], doc["retrievedAt"], doc["deadlineAt"]))
    require(retrieved <= generated < deadline and retrieved == instant(meta["generatedAt"])
            and deadline == instant(event["deadlineTime"]), "Forecast timestamps invalid")
    if season in official:
        require(deadline == instant(official[season][gw]["deadline_time"]), "Official deadline mismatch")
    version = doc["modelVersion"]
    require(isinstance(version, str) and version.startswith("typescript-mechanistic-"), "Wrong model family")
    require(re.fullmatch("[0-9a-f]{64}", doc["inputId"]) is not None, "Invalid frozen input identity")
    require(version in Path(path).name and f"/{season}/gw{gw}/" in path, "File identity mismatch")
    roster = unique(snapshot["players"], lambda p: integer(p["id"]))
    predictions = unique(doc["predictions"], lambda p: integer(p["playerId"]))
    require(set(roster) == set(predictions), "Incomplete prediction cohort")
    rows = []
    for pid, prediction in predictions.items():
        weeks = unique(prediction["gameweeks"], lambda w: integer(w["gw"], 1, 38))
        row = weeks[gw]
        rows.append((pid, roster[pid]["code"], row["points"], row["expectedMinutes"]))
    # File identity keeps multiple genuine observations of the same input distinct.
    sid = f"gw{gw}/" + Path(path).name.removesuffix(".json.gz")
    store_predictions(db, (season, gw, "typescript", version, sid, generated.isoformat(),
                          deadline.isoformat(), path, "calibration_unverified"), rows)
    return season, gw, version, sid, doc["inputId"], deadline, set(roster)


def add_outcomes(db, doc, meta):
    season, gw, version, sid, input_id, deadline, roster = meta
    require(doc["schemaVersion"] == 1 and doc["source"] == "official-fpl-event-live"
            and season_key(doc["season"]) == season and doc["targetGw"] == gw
            and doc["inputId"] == input_id and doc["modelVersion"] == version
            and instant(doc["observedAt"]) > deadline, "Outcome does not match original forecast")
    rows = unique(doc["outcomes"], lambda r: integer(r["playerId"]))
    require(set(rows) == roster, "Incomplete outcome cohort")
    for pid, r in rows.items():
        require(type(r["points"]) is int, "Invalid actual points")
        minutes = r.get("minutes")
        require(minutes is None or (valid_number(minutes) and minutes >= 0), "Invalid actual minutes")
        db.execute("INSERT INTO outcome VALUES (?,?,?,?,?,?,?)",
                   (season, gw, version, sid, pid, r["points"], minutes))


def observations(db, data, status, raw):
    require(hashlib.sha256(raw).hexdigest() == status["sha256"], "Observation SHA256 mismatch")
    require(status["complete"] is True and data["schema_version"] == 1, "Incomplete observation archive")
    through = integer(data["through_gameweek"], 1, 38)
    require(through == status["through_gameweek"] and data["next_gameweek"] == through + 1,
            "Observation coverage mismatch")
    require(instant(data["generated_at"]) == instant(status["generated_at"]), "Observation timestamp mismatch")
    require(data["source_commit"] == status["source_commit"], "Observation provider revision mismatch")
    boot = data["bootstrap"]
    season = register_boot(db, boot)
    fixture_map = unique(data["fixtures"], lambda f: integer(f["id"]))
    timelines = unique(data["timelines"], lambda f: integer(f["fixture_id"]))
    expected = {fid for fid, f in fixture_map.items() if f.get("event") and 1 <= f["event"] <= through}
    require(set(timelines) == expected and len(expected) == status["verified_fixtures"] == status["expected_fixtures"],
            "Missing or duplicate completed fixtures")
    for fid, timeline in timelines.items():
        fixture = fixture_map[fid]
        require((fixture["team_h"], fixture["team_a"], fixture["kickoff_time"]) ==
                (timeline["home"], timeline["away"], timeline["kickoff"]), "Observation fixture identity mismatch")
        require(fixture["finished"] or fixture["finished_provisional"], "Unfinished observed fixture")
        require([fixture["team_h_score"], fixture["team_a_score"]] == timeline["score"], "Observation score mismatch")
        goals = [0, 0]
        prior = 0
        for g in timeline["goals"]:
            require(valid_number(g["minute"]) and prior <= g["minute"] <= 90 and g["side"] in ("h", "a"),
                    "Invalid archived goal chronology")
            goals[0 if g["side"] == "h" else 1] += 1
            prior = g["minute"]
        require(goals == timeline["score"], "Goal archive does not match result")
    require(set(data["live"]) == {str(g) for g in range(1, through + 1)}, "Incomplete actual player history")
    for gw, payload in data["live"].items():
        for pid, record in unique(payload["elements"], lambda r: integer(r["id"])).items():
            stats = record["stats"]
            require(valid_number(stats["total_points"]) and valid_number(stats["minutes"]) and stats["minutes"] >= 0,
                    "Invalid archived actual statistics")
            db.execute("INSERT INTO actual_player VALUES (?,?,?,?)",
                       (season, int(gw), pid, json.dumps(record, allow_nan=False)))
    return boot


def build_database(root=ROOT, database=":memory:"):
    """Deterministically rebuild local SQLite from immutable source bytes; no runtime network."""
    root = Path(root)
    index, entries = load_index(root)
    db = sqlite3.connect(str(database))
    schema(db)
    raw = {}
    report = {"files": len(entries), "quarantined": [], "checksums": {}, "scope": "offline"}
    try:
        for path, entry in sorted(entries.items()):
            data = verified_bytes(root, entry)
            raw[path] = data
            digest = hashlib.sha256(data).hexdigest()
            report["checksums"][path] = digest
            db.execute("INSERT INTO source_file VALUES (?,?,?,?,?,?,?)",
                       (path, entry["git_blob_sha"], digest, entry["source_repository"],
                        entry["source_commit"], entry["source_path"], entry["kind"]))
        official = {}
        boots = {}
        boot = json.loads((root / "data/fpl_api/bootstrap.json").read_text())
        season = register_boot(db, boot)
        official[season], boots[season] = official_events(boot), boot
        for path in sorted(raw):
            if entries[path]["kind"] == "official_bootstrap":
                boot = unpack(raw[path])
                season = register_boot(db, boot)
                official[season], boots[season] = official_events(boot), boot
        for path in sorted(raw):
            if entries[path]["kind"] == "observations" and path.endswith("/latest.json.gz"):
                status_path = path.rsplit("/", 1)[0] + "/status.json"
                boot = observations(db, unpack(raw[path], True), unpack(raw[status_path]), raw[path])
                season = official_season(boot)
                if season not in official:
                    official[season], boots[season] = official_events(boot), boot
        for path in sorted(raw):
            if entries[path]["kind"] != "phase12_seed" or not path.endswith("/manifest.json"):
                continue
            folder = path.rsplit("/", 1)[0]
            manifest = unpack(raw[path])
            entry = entries[path]
            companions = [folder + "/" + n for n in ("player_gameweek_forecast.json", "fixtures_raw.json", "team_fdr.json")]
            require(all(entries[p]["source_commit"] == entry["source_commit"] for p in companions), "Mixed source package")
            phase12_package(db, manifest, *(unpack(raw[p]) for p in companions),
                            boots[season_key(manifest["season"])], entry,
                            index["source_commit_attestation"][entry["source_commit"]], path)
        for path in sorted(raw):
            if entries[path]["kind"] != "typescript_forecast":
                continue
            db.execute("SAVEPOINT imported")
            try:
                meta = typescript_package(db, unpack(raw[path], True), path, official)
                outcome_path = path.removesuffix(".json.gz") + ".outcome.json.gz"
                if outcome_path in raw:
                    add_outcomes(db, unpack(raw[outcome_path], True), meta)
                db.execute("RELEASE imported")
            except (ValueError, KeyError, TypeError, sqlite3.IntegrityError, OSError) as exc:
                db.execute("ROLLBACK TO imported")
                db.execute("RELEASE imported")
                report["quarantined"].append({"path": path, "reason": str(exc)[:200]})
        for path, data in raw.items():
            if path.endswith("/vaastav-2018-2026.csv"):
                for row in csv.DictReader(io.StringIO(data.decode("utf-8-sig"))):
                    season = season_key(row["season"])
                    require(instant(row["kickoff_utc"]).year in (int(season[:4]), int(season[:4])+1), "Match season mismatch")
                    source_gw = integer(int(row["gameweek"]), 1)
                    # The source retains COVID-resumption round labels 39–47.
                    # Preserve the original match and label; do not guess an FPL mapping.
                    require(source_gw <= 38 or (season == "2019-20" and source_gw <= 47),
                            "Unexpected provider gameweek")
                    gw = source_gw if source_gw <= 38 else None
                    db.execute("INSERT INTO match_result VALUES (?,?,?,?,?,?,?,?,?,?)",
                               (season, row["source"], row["source_match_id"], gw, source_gw,
                                "", integer(int(row["home_team_code"])), integer(int(row["away_team_code"])),
                                integer(int(row["home_goals"]), 0), integer(int(row["away_goals"]), 0)))
            elif path.endswith("/match_history/2026-27.json"):
                doc = unpack(data)
                season = season_key(doc["season"])
                for fid, row in unique(doc["matches"], lambda r: integer(r["fixtureId"])).items():
                    for stamp, version in unique(row["versions"], lambda v: instant(v["observedAt"]).isoformat()).items():
                        db.execute("INSERT INTO match_result VALUES (?,?,?,?,?,?,?,?,?,?)",
                                   (season, doc["source"], str(fid), integer(version["event"], 1, 38), version["event"], stamp,
                                    integer(row["homeTeamCode"]), integer(row["awayTeamCode"]),
                                    integer(version["homeGoals"], 0), integer(version["awayGoals"], 0)))
        db.commit()
        report["counts"] = {table: db.execute("SELECT COUNT(*) FROM " + table).fetchone()[0]
                            for table in ("snapshot", "prediction", "outcome", "match_result", "fixture_archive",
                                          "fdr_archive", "actual_player", "completed_week")}
        report["unmapped_provider_gameweeks"] = db.execute("SELECT count(*) FROM match_result WHERE gw IS NULL").fetchone()[0]
        report["model_coverage"] = [dict(zip(("season", "family", "version", "snapshots", "gameweeks"), r))
                                    for r in db.execute("SELECT season,family,version,count(*),count(DISTINCT gw) "
                                                        "FROM snapshot GROUP BY season,family,version")]
        return db, report
    except Exception:
        db.close()
        raise


def historical_average(db, season, before_gw, version=ADVANCED_MODEL, family="phase12"):
    """Latest authentic observation per settled GW and exact model version; missing stays null."""
    season = season_key(season)
    before_gw = integer(before_gw, 1, 39)
    # Rank whole snapshots, not individual player values. Never cherry-pick missing rows.
    sql = """
        WITH eligible AS (
          SELECT s.*, ROW_NUMBER() OVER (PARTITION BY s.gw ORDER BY s.generated DESC,s.snapshot_id DESC) AS rank
          FROM snapshot s JOIN completed_week w ON s.season=w.season AND s.gw=w.gw AND s.deadline=w.deadline
          WHERE s.season=? AND s.gw<? AND s.family=? AND s.version=?
        )
        SELECT p.player_id,p.player_code,p.xpts,p.xmins,p.gw,p.snapshot_id
        FROM prediction p JOIN eligible e ON p.season=e.season AND p.family=e.family
          AND p.version=e.version AND p.snapshot_id=e.snapshot_id
        WHERE e.rank=1 ORDER BY p.gw,p.player_id
    """
    rows = db.execute(sql, (season, before_gw, family, version)).fetchall()
    by_player = {}
    for pid, code, xp, xm, gw, sid in rows:
        by_player.setdefault((pid, code), []).append((xp, xm, gw, sid))
    result = {}
    for (pid, code), observations in by_player.items():
        values = [x[0] for x in observations if x[0] is not None]
        minutes = [x[1] for x in observations if x[1] is not None]
        result[f"{pid}:{code}"] = {
            "avg": math.fsum(values) / len(values) if values else None,
            "xmins_avg": math.fsum(minutes) / len(minutes) if minutes else None,
            "sample_count": len(values), "missing_count": before_gw - 1 - len(values),
            "first_snapshot": observations[0][3], "last_snapshot": observations[-1][3],
            "gameweeks": [x[2] for x in observations if x[0] is not None],
            "missing_reason": None if values else "NOT_CAPTURED_OR_UNAVAILABLE",
        }
    return {"season": season, "before_gw": before_gw, "family": family, "model_version": version,
            "status": "research_only" if family == "phase12" else "calibration_unverified",
            "available_gameweeks": sorted({r[4] for r in rows}),
            "expected_gameweeks": before_gw - 1, "players": result,
            "source": "FPL-SITE immutable local historical archive"}


@lru_cache(maxsize=8)
def historical_summary(season, before_gw):
    db, report = build_database()
    try:
        return historical_average(db, season, before_gw)
    finally:
        db.close()


@lru_cache(maxsize=2)
def archived_actuals(season):
    """Archived settled official actuals, never substituted for predictions."""
    db, _ = build_database()
    try:
        result = {}
        for gw, payload in db.execute("SELECT a.gw,a.payload FROM actual_player a JOIN completed_week w "
                                      "ON a.season=w.season AND a.gw=w.gw WHERE a.season=?", (season_key(season),)):
            result.setdefault(gw, {"elements": []})["elements"].append(json.loads(payload))
        return result
    finally:
        db.close()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--database", default=":memory:")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    db, report = build_database(database=args.database)
    db.close()
    if args.report:
        args.report.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k != "checksums"}, indent=2))
