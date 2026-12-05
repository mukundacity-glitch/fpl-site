"""Home-only presentation patch. Preserve the original 9.1.0 model."""
import json
from pathlib import Path

PATCH = json.loads(Path(__file__).with_name("home_pitch_matrix.json").read_text(encoding="utf-8"))

def apply(page):
    pairs = [(PATCH["old"], PATCH["new"]), *PATCH.get("replacements", [])]
    for old, new in pairs:
        if page.count(old) != 1:
            raise RuntimeError("Home layout anchor changed: " + old[:80])
        page = page.replace(old, new, 1)
    if page.count("</style></head>") != 1:
        raise RuntimeError("Home style anchor changed")
    return page.replace("</style></head>", PATCH["css"] + "\n</style></head>", 1)
