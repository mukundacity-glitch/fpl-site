"""Phase 2 replay and real browser layout gate (test data only).
Chromium/Chrome is preinstalled on standard Linux GitHub Actions runners.
If the local environment lacks a browser, report a skip; on CI, absence fails
the visual gate. No external font/image/API requests or added dependency.
"""
from pathlib import Path
import base64
from html import escape
import io
import os
import re
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]

def browser_executable():
    for name in ('google-chrome','google-chrome-stable','chromium-browser','chromium'):
        path = shutil.which(name)
        if path and (name != 'chromium' or Path('/usr/lib/chromium/chromium').exists()):
            return path
    return None

class SolverPhase2Release(unittest.TestCase):
    def test_solver_request_scope_and_mode_preview(self):
        subprocess.run(['node','tests/test_solver_p2_ui.js'],cwd=ROOT,check=True,timeout=90)

    def test_solver_math_replay(self):
        subprocess.run([sys.executable,'scripts/solver_ui_baseline.py','docs/SOLVER_P1_BASELINE.json'],
                       cwd=ROOT,check=True,timeout=120,stdout=subprocess.DEVNULL)

    def test_responsive_browser(self):
        executable = browser_executable()
        if not executable:
            if os.getenv('GITHUB_ACTIONS') == 'true':
                self.fail('Required Chrome/Chromium executable missing on the CI runner')
            self.skipTest('Local Chromium binary is missing; browser gate must run on CI')
        from playwright.sync_api import sync_playwright
        from PIL import Image
        import vortex_web
        app_html=vortex_web.web_html()
        # Preserve original styles and their document order; no proprietary assets
        # are substituted, and player labels are clearly synthetic fixture names.
        css=[]
        for m in re.finditer(r'<style(?:\s[^>]*)?>([\s\S]*?)</style>|<link\b[^>]*rel="stylesheet"[^>]*href="([^"]+)"[^>]*>',app_html):
            if m.group(1) is not None:
                css.append(m.group(1))
            elif m.group(2).startswith('/'):
                path=ROOT/'ui_upgrade'/m.group(2).split('?')[0].lstrip('/')
                if path.is_file(): css.append(path.read_text())
        self.assertTrue(any('tp-solver-focused' in c for c in css))
        body=subprocess.check_output(['node','tests/test_solver_p2_ui.js','--fixture'],cwd=ROOT,text=True,timeout=30)
        self.assertIn('tp-solver-result-card',body)
        self.assertIn('tp-solve-compare',body)
        self.assertIn('tp-solver-mode-result',body)
        self.assertIn('Classic mini-league',body)
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path=executable,headless=True,args=['--no-sandbox'])
            try:
                page=browser.new_page(viewport={'width':1440,'height':900},device_scale_factor=1)
                page.route('**/*',lambda route:route.abort())
                for theme in ('light','dark'):
                    # App CSS and actual renderer markup; the upstream adapter fixture
                    # deliberately does not use a live manager or external photos.
                    css_text="\n".join(css)
                    html=f'<!doctype html><html data-theme="{theme}"><head><meta name="viewport" content="width=device-width,initial-scale=1"><style>{css_text}</style></head><body><main class="shell"><section id="planner" class="page active"><div class="tp-workspace-host">{body}</div></section></main></body></html>'
                    page.set_content(html,wait_until='domcontentloaded')
                    for width in (320,375,768,1024,1440,1920):
                        page.set_viewport_size({'width':width,'height':900})
                        page.locator('.tp-solver-workspace').wait_for(state='visible')
                        data=page.evaluate("""() => {
                          const r = s => {const x=document.querySelector(s),b=x.getBoundingClientRect();return {x:b.x,y:b.y,w:b.width,h:b.height,right:b.right,scroll:x.scrollWidth,client:x.clientWidth}};
                          return {vw:innerWidth,doc:document.documentElement.scrollWidth,left:r('.tp-left-pane'),right:r('.tp-right-pane'),mode:r('[aria-label="Plan mode"]'),slider:r('[aria-label="Planning horizon in gameweeks"]'),chip:r('[aria-label="Chip strategy"]'),run:r('.tp-solver-primary-action'),controls:r('.tp-solver-controls'),result:r('.tp-solver-result-card'),league:r('[aria-label="Classic mini-league"]'),strategy:r('.tp-solver-mode-result')};
                        }""")
                        with self.subTest(theme=theme,width=width):
                            self.assertLessEqual(data['doc'],width+2,data)
                            self.assertLessEqual(data['controls']['scroll'],data['controls']['client']+2,data)
                            for name in ('mode','slider','chip','run','result','league','strategy'):
                                r=data[name];self.assertGreater(r['w'],0,data)
                                self.assertGreater(r['h'],0,data)
                                self.assertGreaterEqual(r['x'],-2,data)
                                self.assertLessEqual(r['right'],width+2,data)
                            self.assertGreaterEqual(data['run']['h'],44,data)
                            if width>=1080:self.assertLessEqual(data['left']['right'],data['right']['x']+2,data)
                            else:self.assertLessEqual(data['left']['y'],data['right']['y'],data)
                            self.assertEqual(page.locator('.tp-opt-card').count(),15)
                            print(f'SOLVER_BROWSER {theme} {width}px: document={data["doc"]}, pitch={round(data["left"]["w"])}, solver={round(data["right"]["w"])}, button={round(data["run"]["h"])}')
                        # Small, explicitly test-only evidence thumbnails on PRs;
                        # no uploads, network, accounts, real team IDs or telemetry.
                        if theme=='dark' and width in (375,1440) and os.getenv('GITHUB_EVENT_NAME')=='pull_request':
                            if width==375: page.locator('.tp-solver-workspace').scroll_into_view_if_needed()
                            shot=Image.open(io.BytesIO(page.screenshot(type='jpeg',quality=65)))
                            shot.thumbnail((850,700))
                            out=io.BytesIO();shot.save(out,format='JPEG',quality=55)
                            enc=base64.b64encode(out.getvalue()).decode()
                            for i in range(0,len(enc),6000):print(f'SOLVER_SCREENSHOT_{width}_{i//6000} {enc[i:i+6000]}')
            finally:
                browser.close()

if __name__ == '__main__':
    unittest.main()
