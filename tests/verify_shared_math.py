"""Independent same-input parity between pinned original and candidate website.

Only external reads are the official public snapshot and incumbent canonical FDR.
Network access is replaced at the original/candidate application boundary so
both perform actual identical website calculations, not comparison of saved forecasts.
"""
import argparse
import asyncio
from copy import deepcopy
from datetime import datetime,timezone
from hashlib import sha1,sha256
import importlib.util
import json
from pathlib import Path
import sys
from unittest.mock import AsyncMock,patch
from urllib.request import Request,urlopen

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import FPL_VORTEX_9_1_0 as candidate
import site_fdr
import site_projections


def blob(data):
    return sha1(f"blob {len(data)}\0".encode()+data).hexdigest()


def original_source(baseline,hub):
    manifest=json.loads((ROOT/"shared_math/release.json").read_bytes())
    source=(Path(baseline)/"FPL_VORTEX_9_1_0.py").read_bytes()
    pinned=(Path(hub)/manifest["source_path"]).read_bytes()
    local=(ROOT/manifest["distribution_path"]).read_bytes()
    if blob(source)!=manifest["original_site_blob"] or pinned!=local or blob(local)!=manifest["source_git_blob"]:
        raise ValueError("Source identity changed")
    text=source.decode()
    start=text.index("def _f(v: Any,")
    end=text.index("def price_pressure(",start)
    constants=["import math","from typing import Any, Iterable",
               'XPTS_MODEL = "VORTEX calibrated xPts v5"',
               "FDR_MULT = {1: 1.25, 2: 1.13, 3: 1.00, 4: 0.88, 5: 0.76}"]
    if ("\n".join(constants)+"\n\n"+text[start:end]).encode()!=local:
        raise ValueError("Shared source differs from original incumbent mathematics")
    imports=("# Pinned, locally bundled MY-FPL-DATA release; no runtime download or model substitution.\n"
        "from shared_math.v5 import (\n"
        "    XPTS_MODEL, FDR_MULT, _f, xmins_estimate, _clamp, _rate90,\n"
        "    _appearance_components, _strength_ratio, _clean_sheet_probability,\n"
        "    fixture_projection, fixture_xpts,\n"
        ")\n")
    expected=text[:start]+text[end:]
    for const in constants[2:]:
        if expected.count(const+"\n")!=1:
            raise ValueError("Original constant identity changed")
        expected=expected.replace(const+"\n","")
    anchor=constants[1]+"\n"
    if expected.count(anchor)!=1:
        raise ValueError("Original import anchor changed")
    expected=expected.replace(anchor,anchor+"\n"+imports)
    if (ROOT/"FPL_VORTEX_9_1_0.py").read_bytes()!=expected.encode():
        raise ValueError("Application changed outside authorized mathematical distribution")
    spec=importlib.util.spec_from_file_location("baseline_vortex_app",Path(baseline)/"FPL_VORTEX_9_1_0.py")
    module=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=module
    spec.loader.exec_module(module)
    return module,manifest


def pool(app,boot,fixtures,context,gw,detail=None,overrides=None):
    detail=detail or {}
    overrides=overrides or {}
    with patch.object(app,"bootstrap",new=AsyncMock(return_value=deepcopy(boot))), \
         patch.object(app,"fixtures",new=AsyncMock(return_value=deepcopy(fixtures))), \
         patch.object(app,"summaries",new=AsyncMock(return_value=deepcopy(detail))), \
         patch.object(site_fdr,"load_rows",return_value=deepcopy(context)), \
         patch.object(site_projections,"projections",return_value=None):
        return asyncio.run(app.build_pool(horizon=10,start_gw=gw,overrides=overrides,detailed_ids=detail))


def capture(hub):
    sys.path.insert(0,str(Path(hub)/"fpl_vortex_core/src"))
    from fpl_vortex_core.ingestion.official_team_feed import coherent_pair,fetch,coherent_schedule
    request=Request(site_fdr.FEED_URL,headers={"Accept":"application/json","Cache-Control":"no-cache","User-Agent":"FPL-VORTEX-shared-math-parity"})
    with urlopen(request,timeout=30) as response:
        raw=response.read(2_000_001)
    if not 0<len(raw)<=2_000_000:
        raise ValueError("Bad FDR source size")
    feed=json.loads(raw)
    first,second=coherent_pair(fetch)
    boot,fixtures=json.loads(first[0]),json.loads(second[0])
    observed=max(first[1],second[1])
    rounds,gw=coherent_schedule(boot,fixtures,observed=observed)
    if gw is None:
        raise ValueError("No official future gameweek")
    ctx=site_fdr.validated_rows(feed,fixtures,{t["id"]:t for t in boot["teams"]},now=observed)
    return boot,fixtures,ctx,gw,dict(cutoff=observed.isoformat(),deadline=rounds[gw]["deadline_time"],
        bootstrap_sha256=sha256(first[0]).hexdigest(),fixtures_sha256=sha256(second[0]).hexdigest(),
        fdr_sha256=sha256(raw).hexdigest())


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--baseline",type=Path,required=True)
    cli.add_argument("--hub",type=Path,required=True)
    args=cli.parse_args()
    baseline,manifest=original_source(args.baseline,args.hub)
    boot,fixtures,context,gw,lineage=capture(args.hub)
    current=pool(candidate,boot,fixtures,context,gw)
    old=pool(baseline,boot,fixtures,context,gw)
    if current!=old:
        raise ValueError("Actual default website pool differs from original incumbent")
    rows=current[0]
    fixture_count=sum(len(w["fixtures"]) for p in rows for w in p["weeks"])
    weekly_count=sum(len(p["weeks"]) for p in rows)
    if not rows or not fixture_count:
        raise ValueError("Empty website parity run")
    # Deliberately synthetic manual/detailed history scenarios, same inputs on both sides.
    ids={}
    for p in boot["elements"]:
        ids.setdefault(p["element_type"],p["id"])
    detail={pid:{"history":[{"minutes":m,"starts":int(m>=60)} for m in (0,45,60,90,90,70)]}
            for pid in ids.values()}
    overrides={ids[1]:55.5,ids[2]:0,ids[3]:90}
    if pool(candidate,boot,fixtures,context,gw,detail,overrides)!=pool(baseline,boot,fixtures,context,gw,detail,overrides):
        raise ValueError("Manual or detailed website mode differs")
    if datetime.now(timezone.utc)>=datetime.fromisoformat(lineage["deadline"].replace("Z","+00:00")):
        raise ValueError("Parity calculation crossed deadline")
    print(json.dumps(dict(scope="unchanged_incumbent_website_import_parity",source_commit=manifest["source_commit"],
        source_git_blob=manifest["source_git_blob"],players=len(rows),fixture_rows=fixture_count,
        weekly_rows=weekly_count,gameweek=gw,default_pool_exact=True,manual_detailed_pool_exact=True,
        lineage=lineage,production_release_enabled=False),sort_keys=True))


if __name__=="__main__":
    main()
