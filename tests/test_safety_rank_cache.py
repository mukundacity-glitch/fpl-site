"""Regression tests for official rank direction and stale browser safety values."""
import pathlib
import subprocess
import unittest

SOURCE = pathlib.Path(__file__).resolve().parents[1] / "home_live_tracker.py"


class SafetyRankCacheTests(unittest.TestCase):
    def test_browser_reconciliation(self):
        text = SOURCE.read_text(encoding="utf-8")
        helpers = text[text.index("function vxSafetyRankConsistent("):
                       text.index("function vxSafetyArchiveRead(")]
        cases = r"""
const assert=require('node:assert/strict');
const red={id:123,gw:9,season_key:'season',final:true,net:66,previous_total:800,
 rank:12000,previous_rank:10000,rank_change:-2000,safety_verified:false,safety_lower:67,safety_upper:null};
const old={...red,rank:8000,rank_change:2000,safety_verified:true,safety:64,margin:2,safety_lower:64,safety_upper:64};
const wrong={...red,safety_verified:true,safety:64,margin:2,safety_lower:64,safety_upper:64};
const good={...red,safety_verified:true,safety:68,margin:-2,safety_lower:68,safety_upper:68};
assert.equal(vxSafetyRankConsistent(wrong),false);
assert.equal(vxSafetyReconcile(wrong,null).safety_lower,67);
assert.equal(vxSafetyReconcile(wrong,null).safety_verified,false);
assert.equal(vxSafetyReconcile(red,old).safety_verified,false);
assert.equal(vxSafetyReconcile(red,good).margin,-2);
assert.equal(vxSafetyReconcile(red,{...good,previous_total:799}).safety_verified,false);
assert.equal(vxSafetyReconcile(red,{...good,season_key:'old'}).safety_verified,false);
assert.equal(vxSafetyReconcile({...red,safety_lower:69},good).safety_verified,false);
assert.equal(vxSafetyReconcile({...red,rank_change:2000},good).rank_change,-2000);
const flat={...red,rank:10000,rank_change:0,safety_lower:66,safety_upper:66,safety:66,margin:0,safety_verified:true};
assert.equal(vxSafetyRankConsistent(flat),true);
assert.equal(vxSafetyRankConsistent(old),true);
assert.equal(vxSafetyRankConsistent({...flat,margin:-1,safety:67}),false);
assert.equal(vxSafetyReconcile({...red,rank:null},null).rank_change,null);
for(let n=-10;n<=10;n++) for(let m=-5;m<=5;m++){
 const x={...red,net:n,rank:10000-m,rank_change:m,safety_lower:null,safety_upper:null};
 for(let k=-3;k<=3;k++){
  const y={...x,safety_verified:true,safety:n-k,margin:k};
  assert.equal(vxSafetyRankConsistent(y),(m<0)===(k<0));
 }
}
"""
        subprocess.run(["node", "-e", helpers + cases], check=True)

    def test_archive_is_not_painted_before_official_response(self):
        text = SOURCE.read_text(encoding="utf-8")
        paint = text[text.index("function vxTrackPaint("):text.index("async function vxTrackTick(")]
        self.assertNotIn("vxSafetyArchiveRead(", paint)
        self.assertIn("vortex_safety_v2:", text)
        final = text[text.index("async function vxTrackFinal("):text.index("function vxTrackContext(")]
        self.assertIn("vxSafetyReconcile(row,previous)", final)
        self.assertLess(final.index("await get(path+'?summary=1')"), final.index("vxSafetyArchiveRead(ctx)"))

    def test_summary_paints_before_exact_lookup(self):
        text = SOURCE.read_text(encoding="utf-8")
        helpers = text[text.index("function vxSafetyRankConsistent("):
                       text.index("function vxSafetyArchiveRead(")]
        final = text[text.index("async function vxTrackFinal("):
                     text.index("function vxTrackContext(")]
        cases = r"""
const assert=require('node:assert/strict');
const ctx={key:'123:15',mid:'123',gw:15};
const vxFinalSafety=new Map(),vxLiveSafety=new Map(),vxFinalPending=new Set(),vxFinalRetry=new Map();
const vxSafetyArchiveRead=()=>null,vxSafetyArchiveWrite=()=>{};
const vxTrackContext=()=>ctx,painted=[];
const vxTrackPaint=()=>painted.push(vxFinalSafety.get(ctx.key));
const summary={id:123,gw:15,season_key:'season',final:true,net:66,previous_total:885,rank:164130,
 previous_rank:161499,rank_change:-2631,safety_verified:false,safety_lower:67,safety_upper:null};
let release,calls=[];
const api=async url=>{calls.push(url);return url.endsWith('?summary=1')?summary:new Promise(r=>release=r)};
(async()=>{
 const pending=vxTrackFinal(ctx);
 for(let i=0;i<10&&!release;i++)await Promise.resolve();
 assert.equal(calls.length,2);
 assert.equal(painted.at(-1).safety_lower,67);
 assert.equal(painted.at(-1).safety_verified,false);
 release({...summary,safety:67,margin:-1,safety_upper:67,safety_verified:true});
 await pending;
 assert.equal(painted.at(-1).margin,-1);
 assert.equal(painted.at(-1).safety_verified,true);
 assert.equal(vxFinalPending.size,0);
})().catch(e=>{console.error(e);process.exitCode=1});
"""
        subprocess.run(["node", "-e", helpers + final + cases], check=True, timeout=10)


if __name__ == "__main__":
    unittest.main()
