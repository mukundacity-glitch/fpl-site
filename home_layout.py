"""Exact 9.0.7 Home layout excerpts plus the requested recommendation widget."""
import json
from pathlib import Path
PATCH = json.loads((Path(__file__).with_name("home_layout.json")).read_text(encoding="utf-8"))

def apply(page):
    for old, new in ((PATCH["oldPitch"], PATCH["newPitch"]), (PATCH["oldVideo"], PATCH["newVideo"]), (PATCH["oldExtras"], PATCH["newExtras"])):
        if page.count(old) != 1:
            raise RuntimeError("Home layout anchor changed")
        page = page.replace(old, new, 1)
    marker = "function homeAfter(){"
    if page.count(marker) != 1:
        raise RuntimeError("Home refresh anchor changed")
    page = page.replace(marker, PATCH["js"] + "\n" + marker + "homeRecommendationFetch(false);", 1)
    return page.replace("</style></head>", PATCH["css"] + "\n</style></head>", 1)
