"""Home-only presentation patch, based on the earlier 9.0.7 layout."""
import json
from pathlib import Path

PATCH = json.loads(Path(__file__).with_name("home_pitch_matrix.json").read_text(encoding="utf-8"))

def apply(page):
    if page.count(PATCH["old"]) != 1 or page.count("</style></head>") != 1:
        raise RuntimeError("Home layout anchors changed")
    return page.replace(PATCH["old"], PATCH["new"], 1).replace(
        "</style></head>", PATCH["css"] + "\n</style></head>", 1)
