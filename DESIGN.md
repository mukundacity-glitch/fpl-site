# FPL VORTEX — Dual-Theme Design System (`/DESIGN.md`)

This document defines the centralized, dual-theme design system for the **FPL VORTEX** Home Page (`#pitch`) and Left Navigation Sidebar (`.vx-sidebar`).

> **Scope Boundary:** Tokens and component contracts below govern `#pitch` (Home), `.vx-sidebar`, and shared semantic CSS custom properties (`--vx-*`). Other workspace tabs (`#fixtureinsights`, `#players`, `#manualplan`, `#planner`, `#rivals`, `#minileague`, etc.), mathematical models, APIs, data pipelines, and solver logic are intentionally untouched.

---

## 1. Dual-Theme Colour Architecture

Themes are implemented with semantic CSS custom properties on `:root`, `html[data-theme="dark"]`, `html[data-theme="light"]`, and OS preference (`@media (prefers-color-scheme: light) { html:not([data-theme="dark"]) }`) inside `ui_upgrade/design-system.css`—never via colour inversion.

### Core Surfaces, Ink & Accents

| Semantic Role | CSS Token | Dark Theme | Light Theme | Contrast vs Surface |
| --- | --- | --- | --- | --- |
| Main background | `--vx-bg` | `#0A1122` | `#F5F7FB` | — |
| Surface & cards | `--vx-surface` | `#111A31` | `#FFFFFF` | — |
| Alternate table rows | `--vx-surface-alt` | `#152039` | `#F0F3F8` | — |
| Borders & dividers | `--vx-border` | `#26345A` | `#DCE3EE` | — |
| Primary text | `--vx-text` | `#F6F8FD` | `#10182B` | `16.4:1` (Dark) / `17.7:1` (Light) |
| Secondary text | `--vx-text-secondary` | `#9BA8C6` | `#52617A` | `7.3:1` (Dark) / `6.3:1` (Light) |
| Premium gold accent | `--vx-accent-gold` | `#EDC467` | `#8A6116` | `10.9:1` (Dark) / `5.5:1` (Light) |
| Gold CTA foreground | `--vx-accent-gold-ink` | `#0A1122` | `#FFFFFF` | `11.4:1` (Dark) / `5.5:1` (Light) |

### Fixture Difficulty Colours (Theme-Aware & WCAG AA Verified)

Base semantic tokens remain constant across modes:
- **Easy**: `--vx-fdr-easy: #2DCB81`
- **Favourable**: `--vx-fdr-favourable: #55C4EF`
- **Moderate**: `--vx-fdr-moderate: #3B4768`
- **Difficult**: `--vx-fdr-difficult: #D93A55`

Theme-aware badge/pill tokens adapt foreground and tint to guarantee WCAG 2.2 AA contrast (`>= 4.5:1` normal text):

| Tier | Dark Pill (`bg` / `fg` / `border`) | Dark Contrast | Light Pill (`bg` / `fg` / `border`) | Light Contrast |
| --- | --- | --- | --- | --- |
| **Easy** | `#2DCB81` / `#052315` / `rgba(45,203,129,.55)` | `7.84:1` | `#DCFCE7` / `#065F46` / `rgba(45,203,129,.40)` | `7.00:1` |
| **Favourable** | `#55C4EF` / `#062230` / `rgba(85,196,239,.55)` | `8.23:1` | `#DDF3FD` / `#0C4A6E` / `rgba(85,196,239,.44)` | `8.25:1` |
| **Moderate** | `#3B4768` / `#F6F8FD` / `rgba(155,168,198,.25)` | `8.64:1` | `#E5E9F2` / `#28354D` / `rgba(59,71,104,.24)` | `10.12:1` |
| **Difficult** | `#C8304B` / `#FFFFFF` / `#D93A55` | `4.73:1` | `#FCE4E8` / `#9F1239` / `rgba(217,58,85,.36)` | `6.64:1` |

*(Note: Dark Difficult uses `#C8304B` fill paired with `#D93A55` border and `#FFFFFF` ink because pure `#D93A55` with `#FFFFFF` measures `4.48:1`, just shy of `4.5:1` AA.)*

---

## 2. Locked Typography Scale (`Inter` + Tabular Numerals)

All Home Page and Sidebar typography uses `'Inter', system-ui, -apple-system, 'Segoe UI', Roboto, Arial, sans-serif`, with `font-variant-numeric: tabular-nums` enforced on every statistical metric, rank, price, fixture score, and countdown timer.

| Role | Token | Desktop (`>= 850px`) | Mobile (`< 850px`) | Weight |
| --- | --- | --- | --- | --- |
| H1 page title | `--vx-fs-h1` / `--vx-fw-h1` | `36px` | `28px` | `800` |
| H2 section heading | `--vx-fs-h2` / `--vx-fw-h2` | `22px` | `20px` | `700` |
| H3 subheading | `--vx-fs-h3` / `--vx-fw-h3` | `16px` | `16px` | `600` |
| Sidebar section heading | `--vx-fs-sb-h` / `--vx-fw-sb-h` | `16px` | — | `700` |
| Navigation label | `--vx-fs-nav` / `--vx-fw-nav` | `14px` | `14px` | `500` |
| Key statistical value | `--vx-fs-kpi` / `--vx-fw-kpi` | `32px` | `28px` | `750` |
| Table & match data | `--vx-fs-table` / `--vx-fw-table` | `17px` | `15px` | `600` |
| Body text | `--vx-fs-body` / `--vx-fw-body` | `15px` | `14px` | `400` |
| Secondary / badge label | `--vx-fs-label` / `--vx-fw-label` | `13px` | `13px` (min) | `500` |

---

## 3. Spacing, Radii, Borders & Motion

- **4px Grid Spacing Scale:** `--vx-sp-1: 4px`, `--vx-sp-2: 8px`, `--vx-sp-3: 12px`, `--vx-sp-4: 16px`, `--vx-sp-6: 24px`, `--vx-sp-8: 32px`, `--vx-sp-12: 48px`.
- **Radii:** Cards `--vx-r-card: 12px`; Buttons, inputs & stat cells `--vx-r-btn: 8px`.
- **Borders:** `1px solid var(--vx-border)` (`--vx-bw: 1px`) across cards, alternating rows, dividers, and sidebar rail. Zero heavy drop shadows or glowing neon card outlines.
- **Transitions:** `170ms cubic-bezier(0.2, 0.8, 0.2, 1)` (`--vx-transition`).

---

## 4. Left Sidebar Anatomy (`.vx-sidebar`)

- **Dimensions:** Expanded `224px`, collapsed `58px` on desktop (`>= 1024px`); automatically collapses into mobile top bar + bottom dock below `1024px`.
- **Hierarchy:** `16px` (`700`) section headings (`Workspace`, `Analytics & Tools`) separated by `1px solid var(--vx-border)` and `16px` spacing.
- **Nav Items:** Uniform `18px` icons (`stroke-width: 1.85`), `14px` (`500`) labels, `36px` minimum hit height, subtle gold tint (`--vx-accent-gold-soft`) + `3px` left accent bar when active, clear hover & `2px` gold `:focus-visible` ring.

---

## 5. Home Page (`#pitch`) Hierarchy & Responsive Grid

1. **Top Utility Bar (`52px`) & Editorial Title Strip:** Clean theme switcher, gameweek deadline countdown, `FPL VORTEX` gold eyebrow, `36px`/`28px` `Squad & Matchday` H1, and concise supporting subtitle (redundant top-bar title badge is hidden on `#pitch`).
2. **Primary Analytical Grid (`.vxStudioShell`):**
   - **`< 850px` (Mobile):** Single-column stacked cards + sticky `Pitch | Next 5 | Fixtures` stage switcher.
   - **`850px – 1319px` (Tablet / Small Laptop):** Two-row layout (`My Team + Spotlight` side-by-side above `Pitch + Right Rail`) keeping Starting XI readable at `1024px`.
   - **`>= 1320px` (Broadcast Desktop):** 3-column layout (`292px–304px` My Team & Spotlight | `minmax(360px/390px, 1fr)` Pitch/List Squad | `396px–416px` Deadline, Next 5 / Fixtures & Market Odds).
3. **KPI & Data Tables:** `LIVE NET` and `TOTAL` anchored at `32px` (`750`) in Row 1; `RANK`, `BANK`, and `FT` balanced cleanly in Row 2; `Next 5`, `Fixtures`, and `Market Odds` use alternating `--vx-surface` / `--vx-surface-alt` rows and theme-aware FDR chips.
4. **Media & Footer:** `Videos` showcase, community links strip, and non-affiliated FPL disclaimer.
