# True-To-Cost — Design System

> **Principle:** Serious borrower-protection platform. Dark navy structural base, crisp 1px slate borders, strict tabular typography for every financial figure.  
> **Anti-Slop Rule:** No purple AI glows, no frosted-glass blobs, no oversized rounded cards, no fake buzzwords, no emoji icons.

---

## 1. Color Palette

| Token | Hex | Usage |
|---|---|---|
| `--bg-canvas` | `#0B1220` | Primary application background |
| `--bg-surface` | `#101A2E` | Panels, cards, tables, drawers |
| `--bg-surface-elevated` | `#15223B` | Hover states, modal headers, active tabs |
| `--bg-input` | `#0D1628` | Form inputs, textareas, code/equation blocks |
| `--border-default` | `#1E2D45` | Crisp 1px structural borders |
| `--border-strong` | `#2D4263` | Active input borders, drawer dividers |
| `--text-primary` | `#F1F5F9` | Headings, primary financial figures, body |
| `--text-secondary` | `#94A3B8` | Labels, helper text, metadata |
| `--text-muted` | `#64748B` | Captions, table column headers, disabled states |
| `--accent-teal` | `#14B8A6` | Primary action, verified/effective badges, active step |
| `--accent-teal-hover` | `#0D9488` | Hover state for primary buttons |
| `--accent-amber` | `#F59E0B` | Warning, demo fallback badge, `NOT_YET_ELIGIBLE`, `UNKNOWN`, stale analysis |
| `--accent-rose` | `#F43F5E` | Critical gap, `HIGH` severity, `NOT_FOUND`, `DISPUTED`, `INELIGIBLE`, HTTP 403 gate |
| `--accent-emerald` | `#10B981` | `CONFIRMED`, `ELIGIBLE`, `READY_TO_FILE`, valid hash chain |
| `--accent-sky` | `#38BDF8` | `INFO`, nominal comparison label, `SourceRef` citation chips |

---

## 2. Typography

- **Primary Font:** `Inter`, system-ui, `-apple-system`, sans-serif.
- **Monospace Font:** `JetBrains Mono`, `ui-monospace`, `SFMono-Regular`, monospace (hashes, rule IDs, equation block, API trace JSON).
- **Mandatory Financial Rule:** Every currency amount (`₹`), percentage (`%`), basis point (`bps`), percentage point (`pp`), date, page number, and sequence number uses `font-variant-numeric: tabular-nums` (Tailwind `tabular-nums`).

| Role | Size | Weight | Tracking | Notes |
|---|---|---|---|---|
| Page Title | `20px` (`text-xl`) | `600` | `-0.02em` | Tight heading tracking |
| Section Title | `15px` (`text-[15px]`) | `600` | `-0.015em` | Panel headers |
| KPI Figure | `28px` (`text-[28px]`) | `600` | `-0.025em` | `tabular-nums`, paired with unit label |
| Body | `13px–14px` | `400` | `0` | `leading-relaxed` for prose/letters |
| Label / Badge | `11px` | `500` | `0.02em` | Uppercase only for compact status pills |

---

## 3. Grid, Spacing & Elevation

- **Spacing Scale:** Strict 4px / 8px base (`gap-2`, `gap-3`, `gap-4`, `gap-6`, `p-4`, `p-5`, `p-6`).
- **Max Content Width:** `1280px` (`max-w-7xl mx-auto`), comfortable horizontal padding (`px-4 sm:px-6`).
- **Border Radius:** Restrained precision (`rounded-md` = 6px for inputs/buttons, `rounded-lg` = 8px for cards/panels).
- **Elevation:** Flat hierarchy using `1px` borders (`border-[#1E2D45]`) and surface tone steps instead of blurred drop shadows.

---

## 4. Status & Honesty Badges

1. **Mode Badge (Top Bar):**
   - `demo_fallback`: Amber pill — `DEMO FALLBACK` (visible whenever `mode === "demo_fallback"` or `storage_mode !== "firestore_gcs"`).
   - `live`: Teal/slate pill — `LIVE GEMINI` (only when `mode === "live"`).
2. **Consent Status Pills:**
   - `CONFIRMED` → Emerald border/text
   - `NOT_FOUND` → Rose border/text
   - `DISPUTED` → Rose border/text
   - `UNKNOWN` → Amber border/text
3. **RB-IOS Eligibility Pills (Separate from `draft_mode`):**
   - `ELIGIBLE` → Emerald | `NOT_YET_ELIGIBLE` → Amber | `INELIGIBLE` → Rose | `NEEDS_MORE_INFORMATION` → Sky/Amber
   - `READY_TO_FILE` → Emerald solid-outline | `PRELIMINARY_DRAFT` → Amber dashed-outline
4. **APR Labelling Rule (`ADR-004`):**
   - Primary figure is always **Effective APR** (`(1 + r_m)^12 - 1`).
   - Nominal APR (`12 * r_m`) appears **only** in a secondary muted comparison slot explicitly labelled **`nominal`**.

---

## 5. Icons

- Use `lucide-react` exclusively (`16px` inline, `18px` headers, stroke width `1.75`). Zero emojis anywhere in the UI.
