"""Append-only archive intake. Runtime readers never contact the source repositories.

Public model snapshots may be copied from a pinned Git tree. Private Phase 12
packages require locally supplied original bytes, an independently recorded
pre-deadline commit receipt and official bootstrap. No new forecast is calculated.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from historical_archive import (ROOT, PREFIX, SHA, build_database, git_blob_sha,
                                load_index, require, verified_bytes)

PUBLIC_REPO = "mukudahal/FPLVORTEX"


def fetch(url):
    req = Request(url, headers={"User-Agent": "VORTEX-history-intake", "Accept": "application/json"})
    with urlopen(req, timeout=30) as response:
        data = response.read(32 * 1024 * 1024 + 1)
    require(len(data) <= 32 * 1024 * 1024, "Source file exceeds size limit")
    return data


def index_entry(path, raw, source_repo, source_commit, source_path, kind):
    return {"path": path, "git_blob_sha": git_blob_sha(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "source_repository": source_repo, "source_commit": source_commit, "source_path": source_path,
            "kind": kind}


def append(root, additions, attestation=None):
    """Install only new paths; reject mutation, validate complete candidate, restore on failure."""
    root = Path(root)
    index, previous = load_index(root)
    for entry in previous.values():
        verified_bytes(root, entry)
    path = root / PREFIX / "source_index.json"
    original = path.read_bytes()
    added = []
    try:
        for entry, raw in additions:
            name = entry["path"]
            require(name.startswith(PREFIX) and ".." not in Path(name).parts, "Unsafe path")
            require(git_blob_sha(raw) == entry["git_blob_sha"], "Incoming checksum mismatch")
            if name in previous:
                require(previous[name]["git_blob_sha"] == entry["git_blob_sha"],
                        "Refusing to overwrite authentic snapshot: " + name)
                continue
            dest = root / name
            require(dest.resolve().is_relative_to(root.resolve() / PREFIX.rstrip("/")), "Unsafe archive path")
            require(not dest.exists(), "Unindexed file collision")
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("xb") as output:
                output.write(raw)
            added.append(dest)
            index["entries"].append(entry)
            previous[name] = entry
        for commit, stamp in (attestation or {}).items():
            old = index.setdefault("source_commit_attestation", {}).get(commit)
            require(old is None or old == stamp, "Conflicting original commit timestamp")
            index["source_commit_attestation"][commit] = stamp
        index["entries"].sort(key=lambda r: r["path"])
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
            temp = Path(handle.name)
            handle.write((json.dumps(index, indent=2) + "\n").encode())
        os.replace(temp, path)
        db, report = build_database(root)
        db.close()
        quarantined = {q["path"] for q in report["quarantined"]}
        require(not any(str(p.relative_to(root)) in quarantined for p in added), "New forecast failed semantic validation")
        return {"added": len(added), "report": report}
    except Exception:
        path.write_bytes(original)
        for dest in added:
            dest.unlink()
        raise


def public_additions(root, commit=None):
    api = f"https://api.github.com/repos/{PUBLIC_REPO}"
    commit = commit or json.loads(fetch(api + "/commits/main"))["sha"]
    require(SHA.fullmatch(commit) is not None, "Invalid source commit")
    tree = json.loads(fetch(api + "/git/trees/" + commit + "?recursive=1"))
    require(not tree.get("truncated"), "Incomplete source tree")
    _, previous = load_index(root)
    result = []
    for blob in tree["tree"]:
        source_path = blob["path"]
        if blob["type"] != "blob" or not source_path.startswith("data/forecast-archive/") or not source_path.endswith(".json.gz"):
            continue
        dest = PREFIX + source_path.replace("data/forecast-archive/", "typescript/", 1)
        if dest in previous:
            require(previous[dest]["git_blob_sha"] == blob["sha"], "Upstream replaced immutable snapshot: " + source_path)
            continue
        raw = fetch(f"https://raw.githubusercontent.com/{PUBLIC_REPO}/{commit}/{quote(source_path, safe='/')}")
        require(git_blob_sha(raw) == blob["sha"], "Pinned source checksum mismatch")
        kind = "typescript_outcome" if ".outcome." in source_path else "typescript_forecast"
        result.append((index_entry(dest, raw, PUBLIC_REPO, commit, source_path, kind), raw))
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--public-commit")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    result = append(ROOT, public_additions(ROOT, args.public_commit))
    if args.report:
        args.report.write_text(json.dumps(result["report"], indent=2) + "\n")
    print(json.dumps({"added": result["added"], "counts": result["report"]["counts"],
                      "quarantined": result["report"]["quarantined"]}, indent=2))


if __name__ == "__main__":
    main()
