"""Generate the local V3 player edition using the extracted MY-FPL-DATA math."""
from argparse import ArgumentParser
from functools import partial
from hashlib import sha256
from pathlib import Path
import json

from site_projections import MASTER_COMMIT, MODEL


def generate(output, history_cache, target_gw):
    from .model.forecast import calculate_predictions
    from .model.stage4c import run_live_pipeline
    # Use the current master-selected extracted source, not the legacy notebook
    # as an executable source. The notebook exists only for parity tests.
    doc = run_live_pipeline(history_cache=history_cache, target_gw=target_gw,
                            predict=partial(calculate_predictions, notebook=None))
    doc.update(master_source_commit=MASTER_COMMIT, selected_player_model=MODEL,
               consumer_scope="day1_research_estimates")
    raw = json.dumps(doc, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("xb") as f:
        f.write(raw)
    with output.with_suffix(".sha256").open("x") as f:
        f.write(sha256(raw).hexdigest()+"\n")
    print("Fresh master V3 player edition:", doc["season"], doc["start_gameweek"],
          "fixture rows", len(doc["tables"]["player_fixture"]), "sha256", sha256(raw).hexdigest())
    return doc


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--history-cache", type=Path, required=True)
    p.add_argument("--target-gw", type=int, required=True)
    a = p.parse_args()
    generate(a.output,a.history_cache,a.target_gw)


if __name__ == "__main__":
    main()
