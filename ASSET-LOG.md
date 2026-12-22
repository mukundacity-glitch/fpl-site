# ASSET-LOG — Read-Only Asset Audit

> **Mode:** READ-ONLY AUDIT MODE. No assets were modified, replaced, or deleted during this audit.  
> **Project Baseline:** Restored to commit `7444ae51c99636833b62321418c704f969ecf1e6` (`2026-12-22 06:02:43 -0500`, before 9:00 AM EST).  
> **Backup Branch:** Local branch `backup/pre-restore-ce46ed7a` preserves the prior state (`ce46ed7a`).

---

## 1. Local Image & Icon Files

| File | Where Used | Source (if known) | License (if known) | Status |
|---|---|---|---|---|
| `/1.png` | Desktop sidebar banner & mobile header banner (`run_vortex.py`, `vortex_web.py`, `ui_upgrade/enhancements.js`, `ui_upgrade/sw.js`) | Repository root asset | Unknown | **NEEDS PROOF** |
| `/assets/logo.png` | Header brand logo, player profile modal badge, PNG share card header, manual plan intro (`FPL_VORTEX_9_1_0.py`, `graphic_share.py`, `home_pitch_matrix.json`, `run_vortex.py`, `vortex_web.py`) | Repository `assets/` directory | Unknown | **NEEDS PROOF** |
| `/assets/chips/BB.png` | Home chip selector (`home_premium.py`, `vortex_web.py`, `run_vortex.py`) | Repository `assets/chips/` directory | Unknown | **NEEDS PROOF** |
| `/assets/chips/FH.png` | Home chip selector (`home_premium.py`, `vortex_web.py`, `run_vortex.py`) | Repository `assets/chips/` directory | Unknown | **NEEDS PROOF** |
| `/assets/chips/TC.png` | Home chip selector (`home_premium.py`, `vortex_web.py`, `run_vortex.py`) | Repository `assets/chips/` directory | Unknown | **NEEDS PROOF** |
| `/assets/chips/WC.png` | Home chip selector (`home_premium.py`, `vortex_web.py`, `run_vortex.py`) | Repository `assets/chips/` directory | Unknown | **NEEDS PROOF** |
| `/public/assets/aistudio/1_0f0ab5cd.jpeg` | Static directory (`public/assets/aistudio/`) | Unknown / AI Studio import artifact | Unknown | **NEEDS PROOF** |
| `/public/assets/aistudio/1_f8d802d1.png` | Static directory (`public/assets/aistudio/`) | Unknown / AI Studio import artifact | Unknown | **NEEDS PROOF** |
| `/public/assets/aistudio/2_20f87d13.jpeg` | Static directory (`public/assets/aistudio/`) | Unknown / AI Studio import artifact | Unknown | **NEEDS PROOF** |
| `/public/assets/aistudio/Gemini_Generated_Image_71d8c633_48bd5927.jpeg` | Static directory (`public/assets/aistudio/`) | AI-generated image | Unknown | **NEEDS PROOF** |
| `/public/assets/aistudio/Gemini_Generated_Image_8253b8bf_3294c1a7.jpeg` | Static directory (`public/assets/aistudio/`) | AI-generated image | Unknown | **NEEDS PROOF** |
| `/public/assets/aistudio/Gemini_Generated_Image_960fd264_04a5929b.jpeg` | Static directory (`public/assets/aistudio/`) | AI-generated image | Unknown | **NEEDS PROOF** |
| `/public/assets/aistudio/Screenshot_2026-12-20_at_2.43.45_PM_52ce6ea7.png` | Static directory (`public/assets/aistudio/`) | Screenshot | Unknown | **NEEDS PROOF** |
| `/public/assets/aistudio/Screenshot_2026-12-20_at_9.26.51_PM_abd3c653.png` | Static directory (`public/assets/aistudio/`) | Screenshot | Unknown | **NEEDS PROOF** |
| `/public/assets/aistudio/Screenshot_2026-12-21_at_6.58.49_PM_ed98139c.png` | Static directory (`public/assets/aistudio/`) | Screenshot | Unknown | **NEEDS PROOF** |
| `/public/assets/aistudio/Screenshot_2026-12-21_at_9.41.20_PM_9f2be6f0.png` | Static directory (`public/assets/aistudio/`) | Screenshot | Unknown | **NEEDS PROOF** |
| `/ui_upgrade/maskable-icon.svg` | PWA manifest & service worker (`/icons/maskable-icon.svg` via `run_vortex.py`, `vortex_web.py`, `ui_upgrade/manifest.webmanifest`) | Repository `ui_upgrade/` SVG | Project-authored SVG (unverified ownership record) | **NEEDS PROOF** |

---

## 2. Procedural / Dynamic Inline Assets

| File / Route | Where Used | Source (if known) | License (if known) | Status |
|---|---|---|---|---|
| `/silhouette.svg` | Fallback player silhouette (`FPL_VORTEX_9_1_0.py`, `ui_upgrade/enhancements.js`) | Generated inline SVG in `FPL_VORTEX_9_1_0.py` | Project code | **OK (Project-authored SVG)** |
| `/api/jersey/{SHORT}.svg` | Team shirt fallback SVG (`FPL_VORTEX_9_1_0.py`, `home_premium.py`, `rival_tracker.py`, `site_competitions.py`) | Generated inline SVG in `FPL_VORTEX_9_1_0.py` | Project code | **OK (Project-authored SVG)** |
| Inline UI SVGs (`ICONS`, `FDR_SYM_SVG`, `REFRESH_SYM_SVG`) | Navigation rail, dock, toolbar (`ui_upgrade/enhancements.js`, `vortex_web.py`) | Project-authored geometric SVG paths | Project code | **OK (Project-authored SVG)** |

---

## 3. External Image, Media, Font & Script Assets

| File / URL Pattern | Where Used | Source (if known) | License (if known) | Status |
|---|---|---|---|---|
| `https://resources.premierleague.com/premierleague/photos/players/...` & `premierleague25/...` & `premierleague26/...` | Player portraits across pitch, tables, profiles, share cards (`FPL_VORTEX_9_1_0.py`, `home_pitch_matrix.json`, `ui_upgrade/enhancements.js`, `graphic_share.py`) | Premier League CDN (`resources.premierleague.com`) | Proprietary / third-party rights | **NEEDS PROOF** |
| `https://resources.premierleague.com/premierleague/badges/...` (`/crest/{code}.png`) | Club crests across pitch, matrix, competitions, rivals, offline FDR (`FPL_VORTEX_9_1_0.py`, `home_premium.py`, `site_competitions.py`, `run_vortex.py`, `fpl_fdr/assets.py`, `fpl_fdr/data_sources.json`) | Premier League CDN (`resources.premierleague.com`) | Proprietary / third-party rights | **NEEDS PROOF** |
| `https://fantasy.premierleague.com/img/flags/{flag}.svg` | Rival country/region flags (`rival_tracker.py`) | Fantasy Premier League CDN (`fantasy.premierleague.com`) | Proprietary / third-party rights | **NEEDS PROOF** |
| `https://i.ytimg.com/vi/{id}/hqdefault.jpg` | Home video thumbnails (`FPL_VORTEX_9_1_0.py`, `home_pitch_matrix.json`, `graphic_share.py`) | YouTube CDN (`i.ytimg.com`) | Third-party / YouTube Terms | **NEEDS PROOF** |
| `https://fonts.googleapis.com/...` & `https://fonts.gstatic.com` | Display, body, and monospace web fonts — Bebas Neue, Outfit, JetBrains Mono (`run_vortex.py`, `vortex_web.py`) | Google Fonts CDN | Open Font License (OFL) — external CDN | **OPEN LICENSE (CDN)** |
| `https://cdn.jsdelivr.net/npm/html2canvas@1.4.1/dist/html2canvas.min.js` & `unpkg.com` | Share graphic PNG exporter (`graphic_share.py`) | jsDelivr / unpkg CDN (`html2canvas`) | MIT License | **OPEN LICENSE (CDN)** |
| `https://raw.githubusercontent.com/mukundacity-glitch/Vortexnews-bot-Xpost/.../file_000000000bac81f99f529f38efcd282a.png` & Google Drive template `1CDXTTRVitjBLvFmUsXrh40IWbUrbPWLn` | Offline FDR poster assets (`fpl_fdr/config.json`, `fpl_fdr/data_sources.json`, `fpl_fdr/assets.py`) | GitHub / Google Drive | Unknown | **NEEDS PROOF** |

---

## 4. Fonts & Audio Summary

- **Local font files** (`.woff`, `.woff2`, `.ttf`, `.otf`): None bundled in repository (fonts are loaded via Google Fonts CDN in `run_vortex.py` and `vortex_web.py`).
- **Audio / sound files** (`.mp3`, `.wav`, `.ogg`): None present in repository.
