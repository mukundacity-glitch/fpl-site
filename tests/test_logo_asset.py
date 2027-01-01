"""The approved FPL VORTEX logo is the user-supplied 1.png (2172x724).

Regression guard: the artwork must be served unchanged (byte-for-byte) and
no page surface may point at the superseded logo_988005b6.png artwork again.
"""
import hashlib
import struct
import unittest
from pathlib import Path

import run_vortex as runner
import vortex_web as web

ROOT = Path(__file__).resolve().parents[1]
LOGO = ROOT / "1.png"
# md5 of the approved artwork as supplied; if this ever changes, the logo
# itself was altered instead of just fixing where it is served from.
LOGO_MD5 = "62d44c35559a0296d0732776875bb610"
LOGO_ROUTES = (
    "/1.png",
    "/logo.png",
    "/logo-icon.png",
    "/assets/aistudio/logo_988005b6.png",
    "/public/assets/aistudio/logo_988005b6.png",
    "/assets/aistudio/1_f8d802d1.png",
    "/public/assets/aistudio/1_f8d802d1.png",
)


def png_size(data):
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    return struct.unpack(">II", data[16:24])


class LogoAssetTests(unittest.TestCase):
    def test_artwork_is_unchanged(self):
        data = LOGO.read_bytes()
        self.assertEqual(hashlib.md5(data).hexdigest(), LOGO_MD5)
        self.assertEqual(png_size(data), (2172, 724))

    def test_bundled_copy_is_identical(self):
        copy = ROOT / "public" / "assets" / "aistudio" / "1_f8d802d1.png"
        self.assertEqual(copy.read_bytes(), LOGO.read_bytes())

    def test_local_server_serves_the_approved_logo(self):
        self.assertEqual(runner.LOGO_FILE.read_bytes(), LOGO.read_bytes())
        for route in LOGO_ROUTES:
            self.assertIn(route, runner._STATIC_FILES, route)
            self.assertEqual(
                runner._STATIC_FILES[route][0].read_bytes(), LOGO.read_bytes(), route
            )

    def test_vercel_handler_prefers_the_approved_logo(self):
        source = (ROOT / "vortex_web.py").read_text(encoding="utf-8")
        fallback = source.index("_logo_path = _root")
        self.assertLess(source.index('_root / "1.png"', fallback),
                        source.index("1_f8d802d1.png", fallback))
        self.assertLess(source.index("1_f8d802d1.png", fallback),
                        source.index("logo_988005b6.png", fallback))

    def test_header_branding_uses_the_approved_logo(self):
        old = ('<div class="brand"><img class="brandLogo" src="/logo.png" '
               'alt="FPL VORTEX logo"><div class="brandText">'
               '<h1 class="wordmark">FPL VORTEX</h1>'
               "<small>LIVE SQUAD INTELLIGENCE</small></div></div>")
        page = web.apply_header_branding(
            f"<html><head><style></style></head><body>{old}"
            '<button id="installBtn">')
        self.assertIn('src="/1.png"', page)
        self.assertIn('width="2172" height="724"', page)
        self.assertNotIn("logo_988005b6", page)

    def test_surfaces_do_not_reference_the_superseded_logo(self):
        for rel in ("ui_upgrade/enhancements.js", "ui_upgrade/optimize_tab.js",
                    "ui_upgrade/task-gg-optimize.js"):
            text = (ROOT / rel).read_text(encoding="utf-8")
            self.assertIn('src="/1.png"', text, rel)
            self.assertNotIn("/assets/aistudio/logo_988005b6.png", text, rel)
        mini_league = (ROOT / "mini_league.py").read_text(encoding="utf-8")
        self.assertIn('src="/1.png"', mini_league)
        self.assertNotIn("/assets/aistudio/logo_988005b6.png", mini_league)


if __name__ == "__main__":
    unittest.main()
