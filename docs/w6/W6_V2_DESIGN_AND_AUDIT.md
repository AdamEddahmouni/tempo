# Tempo W6-V2 — Design Audit, System Rationale & Before/After Index

**Workstream:** W6-V2 (`wp/w6-visual-excellence`)  
**Base release candidate:** `wp/w8-release` @ `884dfa81c2c0115b36edce6908848c73e98cf7b3`  
**Scope:** Strictly frontend-only (`frontend/**`). Zero changes to backend, intelligence engine, evaluation methodology, or generated API contracts.

---

## 1. Phase 1 Live-Stack UX & Visual Audit (Before State)

An empirical audit was run against the live FastAPI backend (`TEMPO_INFERENCE_MODE=rules_only`, seeded via `backend/scripts/w8_showcase.py seed`) and Vite `--mode live`, capturing 7 baseline screenshots in `frontend/verification/w6-v2/before/`.

### Critical & High-Impact Defects Identified

| Area | Before Finding | W6-V2 Resolution |
| --- | --- | --- |
| **Brand & Visual Identity** | Generic light-grey slate admin palette (`rgb(243, 245, 247)` canvas, flat white cards, generic blue links) lacking distinctive commercial workstation character. | Cohesive obsidian-black (`#09090D`), deep graphite (`#111118` / `#151520`), and calibrated violet (`#7C3AED` / `#A78BFA`) visual language with subtle top ambient depth and hairline borders. |
| **Brand Mark** | Text-only `Tempo` span in the header. | Original geometric `TempoMark` emblem (`src/components/TempoMark.tsx`) + matching SVG favicon (`index.html`) expressing rhythmic cadence, timing bars, and precision. |
| **Decision Approval Overlap (Critical)** | Sticky bottom `ApprovalBar` overlapped `ActionDetail` cards and headings during scroll (`03-decision-desktop.png`, `07-decision-mobile-390.png`). | Docked `ApprovalBar` cleanly in-flow at the top of the right intelligence column (`approvalOverlap: false` verified geometrically across all 21 shots). |
| **Operations Scanning & Controls** | No portfolio telemetry summary, no search, no status filter, no sorting, no urgency magnitude cues. | Added 4-cell architectural portfolio telemetry rail, client-side search, status filter pills, sort selector (preserving default urgency ranking and single-request HTTP AUD-018 behavior), urgency meters, and sticky executive preview. |
| **Deal Workspace Hierarchy & Policy Wall** | Communication timeline sat below `RecordMessage`; active and superseded facts were intermixed; 19 vertical policy fieldsets created a 7,522 px scroll wall with permanently-disabled Save buttons on fixed invariants. | Promoted Communication Timeline above `RecordMessage`; added `Active` / `Historical` / `All` fact filters; split Policies into filterable `Configurable agency preferences`, tunable `Hard safety safeguards`, and a compact 2-column `Fixed invariants` grid (reducing desktop page height from `7,522 px` to `6,772 px`). |
| **Decision Intelligence Differentiator** | `pareto_candidate_ids` was hidden from the UI; duplicate action types in `Tradeoff` (`Counter the offer` vs `Counter the offer`) were indistinguishable; component scores appeared only in a collapsed text table. | Surfaced Pareto frontier badges and `All / Pareto / Blocked` filter pills; added 6-objective visual heuristic profile cards with relationship-safety color banding; disambiguated `Tradeoff` options with `#rank` + description snippets and a `Delta` column. |
| **Intelligence Lab Clarity** | `FactsChanged` and `PreferencesChanged` stacked linearly without a deal switcher, weight allocation overview, or prominent hard-policy boundary. | Placed Factual vs Preference adaptation side-by-side in equal pillars, added a deal selector, active 6-objective weight distribution bars, explicit scope badges, bespoke `.tempo-range` sliders, and a crimson `Hard-policy wall`. |
| **Mobile Ergonomics** | 3-row header wrap on 390 px; un-constrained grids risked horizontal scroll on narrow screens. | Tightened mobile header to a crisp 2-row obsidian bar (`112 px`), stacked mobile Deal hero CTAs, enforced `min-w-0` grid discipline, and verified `0 px` horizontal overflow on every viewport from `390x844` to `1920x1080`. |

---

## 2. Tempo Design System Architecture

### Color & Surface System (`src/styles/tokens.css`)
- **Layered obsidian-to-graphite depth** (never flat grey, never neon glassmorphism):
  - `--color-ground: #09090D` (canvas obsidian)
  - `--color-sunk: #0F0F16` (recessed wells, inputs, table wells)
  - `--color-surface: #151520` (primary sheets & cards)
  - `--color-elevated: #1D1D2C` (selected states, command dock, interactive surfaces)
  - `--color-hover: #252538` (hover elevation)
- **Calibrated Violet Accent**:
  - Primary interactive: `--color-accent: #7C3AED`, hover `#8B5CF6`
  - Accessible dark-surface text accent: `--color-accent-bright: #C4B5FD` (WCAG AAA contrast on `#151520`)
  - Accent border/fill: `--color-accent-border: #4C2F85`, `--color-accent-bg: #1F1536`
- **Semantic Status & Party Encodings** (color + icon + border/shape, never color alone):
  - Brand (square marker): `#A78BFA` on `#201738`
  - Creator (circle marker): `#38BDF8` / `#7DD3FC` on `#0F2433`
  - Pass / Enforced: `#34D399` on `#0E2921`
  - Warn / Stale / Advisory: `#FBBF24` on `#2B210E`
  - Block / Hard Policy Violation: `#F87171` on `#2A1318`
  - Claim verification standing retains distinct border styles (`solid`, `dashed`, `3px double`, `dotted`).

### Typography
- **UI & Editorial Hierarchy**: `Schibsted Grotesk Variable` (`--text-head`, `--text-title`, `--text-lead`, `--text-body`, `--text-meta`, `--text-micro`) with `tabular-nums` across all currency amounts, urgency scores, weights, and heuristic rankings.
- **Verbatim Quoted Evidence**: `Newsreader Variable` serif (`.said`) with restrained translucent plum `<mark>` underlines (`rgb(139 92 246 / 0.16)`) for instant separation between quoted source evidence and system commentary.

### Motion & Accessibility (`src/styles/index.css`)
- **Motion tokens**: `--ease-out: cubic-bezier(0.22, 1, 0.36, 1)`, `--ease-in-out: cubic-bezier(0.65, 0, 0.35, 1)`, `--dur-fast: 140ms`, `--dur-med: 240ms`, `--dur-slow: 420ms`.
- **State-grounded motion only**: panel entrance (`.view-enter`), TermGap band/marker transitions, meter fill animations, one-shot `.changed` plum highlight on factual/preference updates, `@starting-style` native `<dialog>` entrance, and shimmer skeletons.
- **Reduced motion**: `@media (prefers-reduced-motion: reduce)` forces `animation: none !important; transition: none !important; scroll-behavior: auto !important;` — verified in Chromium (`animDuration: "0s"`, `transDuration: "0s"`).
- **Focus & Keyboard**: high-contrast violet `:focus-visible` ring + halo, `J`/`K`/`Enter`/`Space` queue traversal, `A`/`E`/`R` scoped approval dock shortcuts, and `Escape` dialog dismissal.

---

## 3. Genuine Before / After Screenshot Comparison Index

All screenshots were captured live against the real FastAPI backend (`TEMPO_INFERENCE_MODE=rules_only`) seeded from `backend/scripts/w8_showcase.py seed` with identical initial decisions (`deal_show_006`, `deal_show_002`, `deal_show_003`).

| Route / Scenario | Viewport | Before (`frontend/verification/w6-v2/before/`) | After (`frontend/verification/w6-v2/after/`) |
| --- | --- | --- | --- |
| Operations Queue & Preview | `1440x900` | `before/01-operations-desktop.png` | `after/01-operations-desktop.png` |
| Deal Workspace & Timeline | `1440x900` | `before/02-deal-desktop.png` | `after/02-deal-desktop.png` |
| Policy Management Section | `1440x900` | *(nested at bottom of 02-deal)* | `after/02b-policies-desktop.png` |
| Decision Workspace & Tradeoffs | `1440x900` | `before/03-decision-desktop.png` | `after/03-decision-desktop.png` |
| Approval / Consent Modal Dialog | `1440x900` | `before/04-decision-dialog-desktop.png` | `after/04-decision-dialog-desktop.png` |
| Intelligence Lab (Baseline) | `1440x900` | `before/05-lab-desktop.png` | `after/05-lab-desktop.png` |
| Operations Mobile | `390x844` | `before/06-operations-mobile-390.png` | `after/06-operations-mobile-390.png` |
| Decision Mobile | `390x844` | `before/07-decision-mobile-390.png` | `after/07-decision-mobile-390.png` |
| Live Factual Adaptation Diff (Lab) | `1440x900` | — | `after/08-lab-factual-adaptation.png` |
| Live Scoped Preference Adaptation (Lab) | `1440x900` | — | `after/09-lab-preference-adaptation.png` |
