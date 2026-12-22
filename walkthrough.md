# Security Summary

During the pre-launch security, privacy, IP/asset, and accessibility remediation of **VORTEX XI**, the following vulnerabilities and data-leak vectors were identified and resolved:

1. **Cross-Origin Resource Sharing (CORS) Hardening (`FPL_VORTEX_9_1_0.py`, `server.js`)**:
   - **Before:** Wildcard `Access-Control-Allow-Origin: *` was emitted across backend API endpoints.
   - **Fix:** Replaced wildcard CORS with an explicit origin allowlist via `VORTEX_ALLOWED_ORIGINS` (returning the matching origin + `Vary: Origin`, and rejecting arbitrary cross-origin callers). Disabled Express `x-powered-by` header in `server.js` and added `X-Content-Type-Options: nosniff` and `Referrer-Policy: no-referrer` on both the Python WSGI/HTTP handlers and Express server.
2. **XSS / Unsafe URL Prevention (`FPL_VORTEX_9_1_0.py`, `ui_upgrade/enhancements.js`, `graphic_share.py`)**:
   - **Fix:** Enforced strict `^https?://` scheme validation on all rendered external press RSS article links in both backend parsing and frontend `loadPress()`, enforced `rel="noopener noreferrer"` on external anchors, replaced `window.open(...)` popups in `mini_league.py` and `graphic_share.py` with inline notifications and explicit `<a>` links, and retained HTML escaping (`esc` / `vxEsc`) on all rendered player/team strings.
3. **SSRF & Unauthorized Third-Party Image Proxy Elimination (`run_vortex.py`, `vortex_web.py`, `graphic_share.py`)**:
   - **Before:** `/crest/{id}.png` fetched remote badge PNGs from `resources.premierleague.com`, and `graphic_share.py` allowlisted `resources.premierleague.com` for image proxying.
   - **Fix:** Disabled remote `resources.premierleague.com` crest fetching (`/crest/*` now returns `404`), removed `resources.premierleague.com` from `graphic_share.py:allowed_image()`, and validated Express `/api/*` proxy paths in `server.js` against path traversal (`..`) and unexpected characters.
4. **Visitor Data-Leak & Consent Gate Enforcement (`FPL_VORTEX_9_1_0.py`, `vortex_web.py`, `run_vortex.py`, `graphic_share.py`, `ui_upgrade/design-system.css`, `ui_upgrade/enhancements.js`)**:
   - **Fix:** Removed all Google Fonts CDN links (`fonts.googleapis.com` / `fonts.gstatic.com`) so visitor IP/headers are never sent to external font CDNs. Added `window.vxHasConsent('media')` + `#vxConsentBanner` (`vortex_consent_v1` in `localStorage`) so third-party YouTube thumbnails (`i.ytimg.com`) and the optional `html2canvas` share-export CDN script remain blocked until explicit user opt-in.

---

## PoC Verification

### 1. Rendered HTML & Static/Dynamic Bundle Checks
Executed `python3 -c "import vortex_web; ..."` and repo-wide `grep` inspections after final edits:
- `vortex_web.web_html()` compiles all sequential frontend patches (`home_pitch_matrix.json`, `home_premium.py`, `site_competitions.py`, `rival_tracker.py`, `mini_league.py`, `graphic_share.py`, `plan_pitch_controls.py`, `home_live_tracker.py`) cleanly (`773,188` bytes HTML).
- Zero matches in rendered HTML for `resources.premierleague`, `fantasy.premierleague.com/img`, `fonts.google`, `fonts.gstatic`, `/1.png`, `/logo.png`, `assets/chips`, `public/assets/aistudio`, `window.open`, and `FPL VORTEX`.
- Confirmed `GET /` (`200 OK`), `/brand-banner.svg` (`200 OK`, SVG), `/logo-icon.png` (`200 OK`, PNG), `/icons/maskable-icon.svg` (`200 OK`, SVG), `/silhouette.svg` (`200 OK`, SVG), `/api/jersey/ARS.svg` (`200 OK`, SVG), `/enhancements.js` (`200 OK`, `82,057` bytes), `/design-system.css` (`200 OK`, `156,855` bytes), `/manifest.webmanifest` (`200 OK`), `/sw.js` (`200 OK`), `/crest/3.png` (`404 Not Found`), and `/1.png` (`404 Not Found`) via WSGI invocation against `run_vortex.wrapped_app`.

### 2. Automated Unit Tests
- `python3 -m unittest discover -s tests -v`: **10/10 tests PASSED (`OK`)**.
- `python3 -m unittest fpl_fdr/tests/test_light_cards.py fpl_fdr/tests/test_views_schedule_drive.py fpl_fdr/tests/test_data_manifest.py -v`: **17/17 runnable tests PASSED** (`test_browser_export_full_roster` skipped in headless runtime; `test_background_asset` and 2 `data_manifest` subtests require optional batch dependencies `Pillow`/`requests` from `fpl_fdr/requirements.txt`).
