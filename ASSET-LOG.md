# VORTEX XI — Pre-Launch Asset & IP Audit Log

> **Status:** Pre-launch audit completed for unofficial fantasy football analytics app (**VORTEX XI**), operated by **[BUSINESS NAME]** in Guilford County, North Carolina, USA.  
> **Rule Applied:** Any third-party image, logo, crest, kit, photo, or font CDN without documented written permission or an open license was marked **NO PROOF OF RIGHTS** and removed or replaced with original (`OWN`) geometric assets or procedural text/shirt silhouettes. **NEEDS HUMAN CHECK** is marked wherever third-party data/API terms or operator rights require verification before launch.

---

## 1. Local Image & Brand Assets (Before -> After)

| Original Path / Location | Asset Type | Original Usage | Origin / License Classification | Action Taken | Current Replacement / Status |
|---|---|---|---|---|---|
| `/1.png` | Raster PNG banner | Header banner & sidebar brand lockup (`vortex_web.py`, `run_vortex.py`, `ui_upgrade/enhancements.js`, `ui_upgrade/sw.js`) | `UNKNOWN` -> `NO PROOF OF RIGHTS` | **Deleted** (`/1.png` removed from repo & all HTTP/SW routes) | `/ui_upgrade/brand-banner.svg` (`OWN`, original geometric shield + `VORTEX XI` wordmark) |
| `/assets/logo.png` | Raster PNG logo | Header logo, player profile modal badge, PNG share card header, manual plan intro (`FPL_VORTEX_9_1_0.py`, `graphic_share.py`, `home_pitch_matrix.json`) | `UNKNOWN` -> `NO PROOF OF RIGHTS` | **Deleted** (`/assets/logo.png` removed) | `/assets/logo-icon.png` (`OWN`, 128×128 geometric V-crest PNG) |
| `/assets/chips/BB.png`, `FH.png`, `TC.png`, `WC.png` | 4 Raster PNG chip graphics | Home chip strip (`home_premium.py`, `vortex_web.py`) | `UNKNOWN` -> `NO PROOF OF RIGHTS` | **Deleted** (`assets/chips/` directory removed) | Inline `OWN` geometric SVG marks in `home_premium.py:home_chip_images()` |
| `/public/assets/aistudio/*` (10 JPEG/PNG files) | Raster AI/screenshot/reference images | Unreferenced imported image directory (`vortex_web.py` static route) | `UNKNOWN` / `COPIED FROM THIRD PARTY` -> `NO PROOF OF RIGHTS` | **Deleted** (all 10 files & static route removed) | None required |
| Missing `ui_upgrade/maskable-icon.svg` | Vector app icon | PWA manifest & service worker (`/icons/maskable-icon.svg`) | `OWN` (newly authored geometric vector) | **Created** (`/ui_upgrade/maskable-icon.svg`) | Served at `/icons/maskable-icon.svg` |
| Missing `ui_upgrade/brand-banner.svg` | Vector header banner | Desktop sidebar & mobile header banner | `OWN` (newly authored geometric vector) | **Created** (`/ui_upgrade/brand-banner.svg`) | Served at `/brand-banner.svg` |
| Dynamic `/silhouette.svg` | Vector player silhouette | Pitch cards, tables, modals (`FPL_VORTEX_9_1_0.py`, `enhancements.js`) | `OWN` (procedural SVG served by backend) | **Kept & standardized** as sole player figure | `/silhouette.svg` |
| Dynamic `/api/jersey/{SHORT}.svg` | Vector team-colored shirt | Pitch cards, tables, rivals, competitions (`FPL_VORTEX_9_1_0.py`, `home_premium.py`, `rival_tracker.py`, `site_competitions.py`) | `OWN` (procedural 2-color SVG generated from club abbreviation + palette) | **Kept & extended** to replace all external PL club crests | `/api/jersey/{SHORT}.svg` (generic striped/split shirt, zero crest copying) |
| Legacy `/crest/*.png` route | Backend image proxy | Fetched `resources.premierleague.com/premierleague/badges/...` (`run_vortex.py:_serve_crest`) | `COPIED FROM THIRD PARTY` -> `NO PROOF OF RIGHTS` | **Disabled** (returns `404`; outbound PL crest fetch removed) | Replaced across UI with `/api/jersey/{SHORT}.svg` |

---

## 2. External Image & Media Endpoints Audited

| Third-Party Origin / URL Pattern | Found In | Classification | Action Taken |
|---|---|---|---|
| `https://resources.premierleague.com/premierleague25/photos/players/110x140/{code}.png` & `/premierleague/photos/players/...` | `FPL_VORTEX_9_1_0.py`, `home_pitch_matrix.json`, `ui_upgrade/enhancements.js`, `graphic_share.py` | `COPIED FROM THIRD PARTY` (agency/Premier League player photos) -> `NO PROOF OF RIGHTS` | **Removed completely.** `portraitUrls()` returns `[]`; client renders `/silhouette.svg` + `/api/jersey/{short}.svg`. `graphic_share.py:allowed_image()` removed `resources.premierleague.com` allowlist. |
| `https://resources.premierleague.com/premierleague/badges/...` | `FPL_VORTEX_9_1_0.py`, `home_premium.py`, `site_competitions.py`, `rival_tracker.py`, `run_vortex.py`, `fpl_fdr/assets.py` | `COPIED FROM THIRD PARTY` (Premier League club crests) -> `NO PROOF OF RIGHTS` | **Removed from active runtime & export downloads.** UI uses `/api/jersey/{SHORT}.svg`; `fpl_fdr/assets.py` uses team abbreviation text fallback. |
| `https://fantasy.premierleague.com/img/flags/{flag}.png` | `rival_tracker.py` | `COPIED FROM THIRD PARTY` -> `NO PROOF OF RIGHTS` | **Removed.** Replaced with plain-text country code / abbreviation badge. |
| `https://i.ytimg.com/vi/{id}/hqdefault.jpg` | `FPL_VORTEX_9_1_0.py` (`homeVideo`), `home_pitch_matrix.json`, `graphic_share.py` | Third-party external media CDN (YouTube; transfers visitor IP/headers) | **Consent-gated.** Blocked unless user opts in via `#vxConsentBanner` / `vxHasConsent('media')`. Shows local `VORTEX XI` text card until consent is granted. **NEEDS HUMAN CHECK:** Confirm `@fplvortex` / `@vortexxi` YouTube channel video thumbnails belong to you. |
| `https://raw.githubusercontent.com/mukundacity-glitch/Vortexnews-bot-Xpost/.../file_000000000bac81f99f529f38efcd282a.png` & `epl_crop` / `VORTEX_FDR_NEON_TEMPLATE.jpg` (`drive_id: 1CDXTTRVitjBLvFmUsXrh40IWbUrbPWLn`) | `fpl_fdr/config.json`, `fpl_fdr/data_sources.json`, `fpl_fdr/assets.py` (`epl-logo`), `fpl_fdr/render.py` | `UNKNOWN` -> `NO PROOF OF RIGHTS` (referenced external artwork URL + Drive template SHA-256) | `fpl_fdr/assets.py` no longer downloads PL club badges and `fpl_fdr/render.py` conditionally omits `epl-logo` when absent. Static URL/SHA references remain in `fpl_fdr/config.json` & `fpl_fdr/data_sources.json` (**NEEDS HUMAN CHECK** — delete or replace with owned background before running `fpl_fdr` batch image export). |
| `https://resources.premierleague.com/premierleague/badges/50/` (metadata entry only) | `fpl_fdr/data_sources.json` (`club_badges` with `ingest_allowed: false`, `redistribution_allowed: false`) | Offline provenance registry (`NO PROOF OF RIGHTS` documented as forbidden) | Kept strictly as a non-ingesting inventory record tested by `test_data_manifest.py` (`ingest_allowed: false`). Zero network downloads occur. |

---

## 3. Fonts, Icons, Sounds & Third-Party Scripts

| Asset / Resource | File Location | Source / License | Third-Party Visitor Data Leak? | Action Taken / Notes |
|---|---|---|---|---|
| Google Fonts (`fonts.googleapis.com`, `fonts.gstatic.com` — Bebas Neue, Outfit, JetBrains Mono) | Previously in `FPL_VORTEX_9_1_0.py`, `vortex_web.py`, `run_vortex.py`, `ui_upgrade/design-system.css` | Open Font License via Google CDN | **Yes** — leaked visitor IP/User-Agent to Google CDN | **Removed completely.** Switched `--font-display`, `--font-sans`, `--font-mono` in `ui_upgrade/design-system.css` and HTML templates to local system font stacks (`system-ui`, `Segoe UI`, `ui-monospace`). **0 font files bundled.** |
| UI Navigation & Status Icons | `ui_upgrade/enhancements.js` (`ICONS`, `FDR_SYM_SVG`, `REFRESH_SYM_SVG`), `home_premium.py` | `OWN` (hand-coded geometric SVG `<path>`/`<rect>`/`<circle>`) | None | Verified clean geometric SVGs with `aria-hidden="true"`. |
| Sounds / Audio Files | Repo-wide scan (`*.mp3`, `*.wav`, `*.ogg`) | None exist | None | **0 audio files found in repository.** |
| `html2canvas@1.4.1` (`cdn.jsdelivr.net` / `unpkg.com`) | `graphic_share.py:loadRenderer()` | MIT License via external CDN | **Yes** (when Share PNG export runs, CDN sees visitor IP) | **Consent-gated.** Script tag injection is blocked until `window.vxHasConsent('media') === true`, with an in-dialog opt-in button (`#vxShareAllowMedia`). **Recommend bundling locally or keeping opt-in.** |

---

## 4. Data Feeds & External APIs (NEEDS HUMAN CHECK)

| Endpoint | Direction | Files | License / Rights Status |
|---|---|---|---|
| `https://fantasy.premierleague.com/api/*` | Server-side HTTPS proxy (`/api/*`) + local JSON/CSV snapshots in `data/` | `FPL_VORTEX_9_1_0.py`, `run_vortex.py`, `server.js`, `fpl_fdr/feeds.py` | **NEEDS HUMAN CHECK:** Public JSON endpoints carry Premier League Terms of Use restrictions (typically non-commercial / personal use, rate limits). Operator must obtain legal review and, if commercializing, verify commercial football data licensing (e.g., licensed stats provider). |
| `https://news.google.com/rss/search?...` | Server-side HTTPS proxy (`/api/press`) | `FPL_VORTEX_9_1_0.py` | Links open externally in new tabs with `rel="noopener noreferrer"` and URL scheme validation (`^https?://`). Headlines/titles only; no full article scraping. |
| `https://www.youtube.com/feeds/videos.xml` | Server-side channel RSS lookup (`homeVideoFetch`) | `FPL_VORTEX_9_1_0.py` | **NEEDS HUMAN CHECK:** Ensure configured YouTube channel belongs to `[BUSINESS NAME]` or remove channel feed if third-party. |
| `https://api.the-odds-api.com/v4/sports/soccer_epl/odds/` | Optional env-keyed (`ODDS_API_KEY`) market feed in `fpl_fdr` batch research (`fpl_fdr/odds.py`, `fpl_fdr/config.json`) | `fpl_fdr/odds.py`, `fpl_fdr/config.json` | Unused in live web UI unless operator supplies API key & complies with Odds API license. **NEEDS HUMAN CHECK** on commercial/gambling disclaimer rules if ever enabled. |
