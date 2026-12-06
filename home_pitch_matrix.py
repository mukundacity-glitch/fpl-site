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
    page = compact_matrix_header(page)
    return page.replace("</style></head>", PATCH["css"] + COMPACT_CSS + "\n</style></head>", 1)

def compact_matrix_header(page):
    """Update only the hosted Home matrix header and profile history typography."""
    old_heading = '<div class="sectionHead"><h3>20-TEAM FIXTURE MATRIX</h3><span class="tiny">NEXT 10</span></div>'
    heading = '<div class="sectionHead vxMatrixHeading"><h3 aria-label="Fixture Difficulty Rating Table"><span>FIXTURE DIFFICULTY</span> <span>RATING TABLE</span></h3></div>'
    if page.count(old_heading) != 2:
        raise RuntimeError("Home fixture heading anchor changed")
    page = page.replace(old_heading, heading)
    start = page.index("function renderTeamMatrix(){")
    end = page.index("\n", start)
    matrix = page[start:end]
    redundant = '<span class="tiny" style="margin-left:auto;align-self:center">GW${first}–GW${last}</span></div><div class="matrixSwipe">↔ SWIPE LEFT / RIGHT TO VIEW ALL GAMEWEEKS</div>'
    if matrix.count(redundant) != 1:
        raise RuntimeError("Home matrix toolbar anchor changed")
    matrix = matrix.replace(redundant, '</div>')
    for mode in ("FDR", "XG", "CS"):
        condition = "${mode==='" + mode + "'?'active':''}"
        old_button = 'class="matrixMode ' + condition + '" onclick="setMatrixMode(\'' + mode + '\')"'
        new_button = 'class="matrixMode vxMatrixTab-' + mode.lower() + ' ' + condition + '" aria-pressed="${mode===\'' + mode + '\'}" onclick="setMatrixMode(\'' + mode + '\')"'
        if matrix.count(old_button) != 1:
            raise RuntimeError("Home mode button anchor changed")
        matrix = matrix.replace(old_button, new_button)
    return page[:start] + matrix + page[end:]


COMPACT_CSS = """
#pitch .homeMatrix{padding-top:6px}
#pitch .homeMatrix .vxMatrixHeading{display:block;text-align:center;margin:0 0 3px!important;padding:0}
#pitch .homeMatrix .vxMatrixHeading h3{margin:0!important;padding:0;font-size:clamp(14px,1.35vw,19px)!important;font-weight:900;line-height:1.2;letter-spacing:.035em}
#pitch .homeMatrix .vxMatrixHeading h3 span:first-child{color:#168b63}
#pitch .homeMatrix .vxMatrixHeading h3 span:last-child{color:#236db6}
html[data-theme=dark] #pitch .homeMatrix .vxMatrixHeading h3 span:first-child{color:#55efab}
html[data-theme=dark] #pitch .homeMatrix .vxMatrixHeading h3 span:last-child{color:#64b5ff}
#pitch .homeMatrix .matrixModes{display:flex;justify-content:center;align-items:center;flex-wrap:nowrap;gap:5px;margin:0 0 4px!important;padding:0}
#pitch .homeMatrix .matrixModes .matrixMode{flex:1 1 auto;min-width:0;white-space:normal;min-height:28px;padding:4px 5px!important;line-height:1.15;border-radius:7px;border:1px solid var(--vx-tab-edge);background:var(--vx-tab-bg)!important;color:var(--vx-tab-ink)!important;box-shadow:none}
#pitch .homeMatrix .vxMatrixTab-fdr{--vx-tab-edge:#22b88b;--vx-tab-bg:#d5f8e9;--vx-tab-ink:#07533e;--vx-tab-active:#087c59}
#pitch .homeMatrix .vxMatrixTab-xg{--vx-tab-edge:#478ee0;--vx-tab-bg:#dcecff;--vx-tab-ink:#124d90;--vx-tab-active:#235db3}
#pitch .homeMatrix .vxMatrixTab-cs{--vx-tab-edge:#b38ae8;--vx-tab-bg:#f1e5ff;--vx-tab-ink:#61319c;--vx-tab-active:#7540b3}
#pitch .homeMatrix .matrixModes .matrixMode.active{background:var(--vx-tab-active)!important;color:#fff!important;box-shadow:0 2px 5px #0003}
#pitch .homeMatrix .matrixModes .matrixMode:focus-visible{outline:2px solid var(--vx-tab-edge);outline-offset:2px}
.mp-profile .mp-table{font-size:15px!important;font-variant-numeric:tabular-nums}
.mp-profile .mp-table th,.mp-profile .mp-table td{font-size:15px!important;padding:8px 7px;line-height:1.35}
.mp-profile .mp-table th{font-weight:800}
.mp-profile .mp-table td:first-child,.mp-profile .mp-table th:first-child{text-align:left}
.mp-profile #mpProfileDetail h3{font-size:20px;line-height:1.2;margin:14px 0 9px}
.mp-profile .mp-tablewrap{overflow-x:auto;max-width:100%}
"""
