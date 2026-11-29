# DESIGN.md: PaperTrail design system

The single source of truth for how every PaperTrail screen looks and behaves, on desktop and on phones. All three people build their screens from this file and the shared components P1 ships in `frontend/src/components/`. If a screen needs something this file does not cover, add it here in the same PR.

Read with [`CLAUDE.md`](../CLAUDE.md) (rules) and [`PLAN.md`](../PLAN.md) (who builds which screen).

---

## 1. Direction

**Forensic editorial.** Large, wide display type, a calm monochrome 3D object as the centrepiece of each screen, everything else arranged in a bento grid of rounded tiles with generous space and thin rules. It should feel like a precise instrument, not a dashboard full of widgets.

Three principles:

1. **One hero per screen.** Each screen has one main visual (a 3D object, the map, the graph or a chart) in the Hero tile. Everything else supports it.
2. **Text carries the truth.** 3D and colour make it look good and reinforce meaning, but every state is also written in words (CLAUDE.md rule 8).
3. **Calm, never accusing.** Alerts are urgent about *packets and events*, never about *people*. Attribution leads use neutral styling, never red (CLAUDE.md rule 2).

---

## 2. The bento format

Every screen uses the same format. The top of each page is a bento of up to eight tiles; data-heavy screens continue with a full-width **work area** below it.

```
┌───────────────────────────────── Navigation ─────────────────────────────────┐
├──────────────────┬─────────────────────────────────┬─────────────────────────┤
│                  │                                 │          Card           │
│      Title       │                                 │   (live status/alerts)  │
│ (heading + key   │              Hero               │                         │
│     number)      │     (3D scene, map, graph       ├─────────────────────────┤
│                  │        or main chart)           │          Text           │
├────────────┐     │                                 │   (secondary facts)     │
│   Media    │     │                                 │                         │
├────────────┤     │                                 ├─────────────────────────┤
│    Body    │     │                                 │           CTA           │
│ (short     │     │                                 │   (primary action)      │
│  list)     │     │                                 │                         │
└────────────┴─────┴─────────────────────────────────┴─────────────────────────┘
│                 Work area (full width, optional): tables, diffs, timelines     │
└────────────────────────────────────────────────────────────────────────────────┘
```

### Tile roles

| Tile | Purpose | Typical content |
|---|---|---|
| **Title** | What this screen is and the one number that matters | Display heading, a big stat (`StatTile`), one line of context |
| **Hero** | The main visual | `Scene3D`, Leaflet map, Cytoscape graph, Recharts chart |
| **Card** | Live state that changes | Alert list, verdict, approval count |
| **Text** | Secondary facts and explanations | Key/value list, short explanation, legend |
| **Media** | A preview | Thumbnail of a leak, mini map, sparkline |
| **Body** | A short list | Last 5 events, top 3 leads |
| **CTA** | The primary action(s) | One filled button, at most one secondary |
| **Work area** | Detail below the fold | `DataTable`, diff, timeline |

A screen may leave out tiles; the grid closes the gap. Never add a ninth tile; move detail into the work area.

### Templates

Four named templates, chosen per screen with `<BentoGrid template="...">`. All of them stack into one column on phones.

| Template | Shape | Used by |
|---|---|---|
| `hub` | the format above: title left, hero centre, card and text on the right | Command Centre, Risk Compiler, Forensic Lab |
| `atlas` | one very wide hero (map or graph) with a narrow rail of title, card, text and CTA on the left | SealChain map, Exposure Graph, Red Team Lab |
| `ledger` | title and a wide, shorter hero side by side, three equal panels underneath, then the work area | Ledger Explorer, Question Workspace, Phoenix, LeakWatch |
| `poster` | big hero on the left, title and the main form on the right | Login |

Pick by the screen's job: overview → `hub`, spatial data → `atlas`, records and checks → `ledger`, a single entry point → `poster`. A page can still override areas with `areas={{ md, xl }}` when none fits.

### Grid and breakpoints (`hub`)

Tailwind default breakpoints. The grid is CSS `grid-template-areas` inside `BentoGrid`.

| Width | Columns | Layout |
|---|---|---|
| **≥ 1280 px (`xl`)** | 12 | as drawn above |
| **768–1279 px (`md`–`lg`)** | 6 | two columns of tiles; Hero spans the right half of the first two rows |
| **< 768 px (phones)** | 1 | stacked in this order: Title, Hero (shorter), Card, CTA, Text, Media, Body, then the work area |

```
xl (12 cols)
"title title title title hero hero hero hero hero card card card"
"title title title title hero hero hero hero hero card card card"
"media media media .     hero hero hero hero hero text text text"
"body  body  body  .     hero hero hero hero hero text text text"
"body  body  body  .     hero hero hero hero hero cta  cta  cta "

md / lg (6 cols)
"title title title hero hero hero"
"media media media hero hero hero"
"card  card  card  text text text"
"body  body  body  cta  cta  cta "

phones (1 col)
"title" "hero" "card" "cta" "text" "media" "body"
```

On phones the **CTA becomes a sticky bottom bar** (above the safe area) whenever the primary action matters during the demo (approve, scan, upload). Hero height: 56 vh on `xl`, 44 vh on `md`, 34 vh on phones. 3D scenes render at reduced detail on phones (section 6).

Spacing: tile gap 16 px (`xl`), 12 px (`md`), 10 px (phones). Page padding 24 / 16 / 12 px. Tile radius 20 px, tile padding 24 / 20 / 16 px.

---

## 3. Colour

### Palette

| Token | Hex | Name | Use |
|---|---|---|---|
| `ink` | `#290907` | Ink | Primary text, dark tiles, **red** severity fill |
| `umber` | `#57473A` | Umber | Secondary text, borders, **amber** severity |
| `moss` | `#6E8658` | Moss | OK / verified / signed (as a fill) |
| `steel` | `#73A1B2` | Steel | Info, in transit, processing, focus ring (as a fill) |
| `mist` | `#D0D5CE` | Mist | Tile surfaces, dividers, neutral chips |
| `paper` | `#EFE9E1` | Paper | Page background |

Tints and transparency of these six are allowed (`ink/10` for hairlines, `paper` lightened for raised tiles). **No other hues.**

### Contrast rules (WCAG AA, measured)

| Pair | Ratio | Allowed |
|---|---|---|
| ink on paper / mist | 15.3 / 12.4 | all text |
| umber on paper / mist | 7.4 / 6.0 | all text |
| paper on ink / umber | 15.3 / 7.4 | all text |
| ink on moss / steel | 4.6 / 6.6 | all text (chip text) |
| moss on paper | 3.3 | large text only (≥ 24 px), e.g. a big "100%" |
| steel on paper | 2.3 | **never as text**; fills and lines only |

So: **text is ink or umber** on light backgrounds and **paper** on dark ones. Moss and steel are fills with ink text on top.

### Status colours

Every chip is colour **plus a shape mark plus words** (`StatusChip`). The words come from the API's `status_label` / `severity_label`. The marks are drawn in CSS (`.mark-*` in `index.css`), not taken from an icon set.

| Meaning | Style | Mark | Example label |
|---|---|---|---|
| OK / verified / signed / not our paper | moss fill, ink text | filled dot | "Chain verified", "Signed" |
| Info / in transit / processing | steel fill, ink text | ring | "In transit", "Processing" |
| Neutral / draft / inconclusive / not our paper | mist fill, umber text | dashed ring | "Draft: needs 2 approvals", "Inconclusive" |
| **Amber** severity | paper fill, 2 px umber outline, umber text | triangle | "Amber: check now" |
| **Red** severity, and a leak verdict of *real* (about the paper, never a person) | ink fill, paper text | filled square | "Red: urgent", "Real: matches our paper" |
| Attribution **lead** | paper fill, 1 px ink outline, ink text, *never red* | diamond | "Lead: needs second evidence" |

Amber and red differ in **shape** (outline vs solid chip, triangle vs square mark) and **words**, not just hue. The code → tone maps live in `frontend/src/lib/status.ts`; use them rather than choosing tones per page.

### Charts and maps

- Chart series order: steel, moss, umber, ink, mist. "Ours vs baseline" charts: **ours = moss**, baselines = umber and mist. Simulation charts are captioned "From our Red Team runs" with the run count.
- Leaflet uses OpenStreetMap tiles with a CSS filter (`grayscale(1) sepia(.25) contrast(.9)`) so the map sits inside the palette. Markers are shapes plus text labels: circle = OK, triangle = amber, octagon = red, each with the packet ID beside it.

---

## 4. Typography

| Role | Font | Notes |
|---|---|---|
| Display (page titles, big numbers) | **Instrument Serif** | Editorial serif, sentence case, one italic word (`.display em`) in umber. Fluid `display-xl/lg/md` and `stat` sizes. |
| Wordmark and Scanner label only | **Michroma** | Wide geometric, uppercase (`.brand`). Not used for headings. |
| Body and UI | **DM Sans** (variable) | 400 / 500 / 700 |
| Codes, hashes, IDs, times | **JetBrains Mono** (variable) | `T-07`, `E-4471`, `7731`, SHA-256, `12:52 IST` |

All three are self-hosted with `@fontsource` packages, so the demo works offline. (Instrument Serif and Michroma replace Fraunces from the first draft.)

**Numbers:** Big numbers use Instrument Serif at 28 px and up (`StatTile`, `text-stat`). Small counts, table figures and percentages use DM Sans with `tabular-nums`.

Scale (desktop / phone): display-xl 56/32, display-lg 40/28, display-md 28/22, body 16/15, small 14/13, micro 12/12. Line height 1.1 for display, 1.5 for body. Hashes are shown shortened (`3fe0…c7a2`) with a copy button (`HashText`), never wrapped mid-word.

Times are stored UTC and **shown in IST** with the suffix: `12:52 IST`.

---

## 5. Navigation and layout shell

- **Top navigation bar** (the format's Navigation strip):
  - left: `PAPERTRAIL` wordmark (`.brand`) + tagline on `xl`
  - centre: groups following the pipeline: **Setting** (Question Workspace, Exposure Graph) · **Assembly** (Risk Compiler, Phoenix) · **Custody** (SealChain map, Scanner) · **Forensics** (LeakWatch, Forensic Lab, Red Team Lab) · **Ledger** (Ledger Explorer)
  - right: `DemoClock` (IST, mono, shows "+50 min" when fast-forwarded), `RoleBadge` (code + role), "Privacy notice" and "Log out" as words
- **Phones:** the bar shows the wordmark, the clock and a menu button that opens a full-screen sheet with the same groups.
- **Role-based:** the nav only shows screens the logged-in role can open (matching the API roles in PLAN.md section 4). The Command Centre is home for `official`, `investigator` and `admin`; insiders land on their Question Workspace.
- **`/scan`** has its own shell: no nav groups, full-screen camera, a big Scan button, the GPS accuracy readout and the offline queue indicator ("3 scans waiting to sync"). No 3D.

---

## 6. Motion and 3D

**Isometric style.** Every scene uses an orthographic camera along (1, 0.82, 1), rounded-box props, soft shadows and contact shadows (`scenes/iso/`). Still WebP renders of each scene live in `public/illustrations/` and serve as the reduced-motion fallback and landing art. Motion follows Emil Kowalski's rules: ease `cubic-bezier(0.23,1,0.32,1)`, press scale 0.97, durations under 300 ms, hover effects only under `(hover: hover)`, no scale-from-zero entrances.

### Stack

- **three.js** through **@react-three/fiber** (React renderer for three) and **@react-three/drei** (helpers).
- **framer-motion** for 2D motion (tile entrances, hover, page transitions).

### Where 3D goes

3D lives only in the **Hero tile** (and the login backdrop). One scene per screen:

| Screen | Scene | What it reinforces (always also shown in text) |
|---|---|---|
| Login | Question papers leave the setter's stack one by one and travel along a drawn trail into a sealed container | The idea: every hand-off leaves a record |
| Command Centre | **Live custody chain**: press, warehouse and centres placed as on the map; containers move along their routes (estimated between scans, labelled "est."); envelopes stack at their centre, moss when opened, ink with a pulse and their code when an urgent alert is open | Where every packet is and which ones need attention |
| Ledger Explorer | A chain of blocks; on a failed verify the bad block cracks and every later link dims | Hash chain and `first_bad_seq` |
| Risk Compiler | One tower per insider; towers drop below a translucent cap plane after Compile | Worst exposure vs the cap |
| Forensic Lab | A paper sheet with a helix of variant positions; matched positions light up | Matches and variants |
| Red Team Lab | The insider copy deforms as the chosen attack is applied (warp, blur, crumple) | Which layers survived |
| Phoenix | Question tiles lift out of a paper and new ones settle in | Quarantine and rebuild diff |
| SealChain map, Exposure Graph, LeakWatch | No 3D: the map, the graph and the feed are the information | |

### Rules

1. **Never the only signal.** Every state a scene shows is also in a chip or text next to it.
2. **Lazy and isolated.** Each scene is its own chunk (`React.lazy`) inside `Scene3D`, which shows a static fallback while loading, when WebGL is unavailable, and on `/scan`.
3. **Reduced motion.** With `prefers-reduced-motion: reduce`, scenes render one still frame and framer-motion animations are off.
4. **Cheap by default.** `frameloop="demand"` unless animating; `dpr={[1, 1.5]}` (`[1, 1]` on phones); pause when the tab is hidden or the tile is off screen; under 50k triangles per scene.
5. **Offline.** Procedural geometry or local `.glb` files under 500 KB in `frontend/public/models/`. **No remote assets:** do not use drei `<Environment preset=...>` (it downloads HDRs from a CDN); use local lights or a local `.hdr`.
6. **Monochrome materials.** `MeshStandardMaterial` in paper, mist and umber tones, soft contact shadows, one accent colour from the palette at most. This matches the reference's quiet, photographic look.

### Building a scene

- Scenes live in `frontend/src/scenes/<Name>Scene.tsx` (default export) and are registered by name in `scenes/registry.ts`. Pages render them with `<Scene3D scene="chain" props={...} label="..." fallback={<ChainFallback />} />` inside a `bleed` Hero tile, with a `StatusChip` overlaid so the state is also in words.
- Call `useFitCamera(width, height)` (from `scenes/fit.ts`) so the object fits the tile whether it is portrait (desktop) or landscape (phone).
- Every scene gets `still` (reduced motion: skip `useFrame` animation) and `lowDetail` (phones: fewer objects).
- Colours come from `scenes/materials.ts`.
- `vite.config.ts` puts three.js and its helpers in one lazy chunk; the main bundle stays around 80 KB gzipped.

### 2D motion

Tiles fade and rise in with a 40 ms stagger (300 ms, ease-out). New alerts slide into the Card tile. Hover raises a tile by 2 px with a softer shadow. Nothing loops forever except a scene's idle rotation.

---

## 7. Shared components (P1 builds these first)

Everything lives in `frontend/src/components/`. P2 and P3 use these rather than building their own.

| Component | What it is |
|---|---|
| `AppShell`, `TopNav`, `MobileNav` | Layout shell, role-based navigation |
| `BentoGrid`, `Tile` | The grid and its tiles (`title`, `hero`, `card`, `text`, `media`, `body`, `cta` areas) plus `WorkArea` |
| `StatTile` | Big number + label + unit; prop `illustrative` adds the "illustrative" tag (rule 7) |
| `StatusChip`, `StatusMark` | Colour + shape mark + text from a status code and its label |
| `SeverityBadge`, `AlertCard`, `AlertFeed` | Alert display; feed polls through `src/api/` hooks |
| `NoticeBanner` | The attribution notice. Not dismissible. Required on every attribution view |
| `IllustrativeTag` | Small "illustrative" marker for numbers not computed from our data |
| `HashText`, `CodeText` | Mono, shortened hashes with copy; user/packet/booklet codes |
| `DemoClock`, `RoleBadge` | Top bar pieces |
| `DataTable`, `EmptyState`, `ErrorState`, `LoadingTile` | Work-area table and states |
| `Scene3D` | Lazy three.js canvas wrapper with fallback, reduced-motion and visibility handling |
| `chartTheme` | Recharts colours and axis styles |
| `Button`, `ButtonLink` | Primary, secondary, ghost and `danger` (demo-only destructive actions; umber outline, never red) |
| `TileLabel` | The small uppercase label at the top of a tile |
| `PlaceholderPage` | Blueprint shown until a screen's owner builds it; lists what goes in each tile |

---

## 8. Screen map

Which tile holds what. Owners from PLAN.md section 1.

| Screen (owner, template) | Title | Hero | Card | Text | Media | Body | CTA | Work area |
|---|---|---|---|---|---|---|---|---|
| Login (P1, poster) | "PaperTrail" + tagline | Paper-stack scene | DPDP notice | What the demo is | | | Role picker | |
| Command Centre (P1, hub) | Exam + **Leak Clock** | Live custody scene | Live alerts | Counts | Needs attention | Latest ledger events | Open the custody map | |
| SealChain map (P1, atlas) | Packets in transit / opened | **Leaflet map** | Alert feed | Selected packet route | | Handlers | Demo-clock slider | Scan list |
| Scanner `/scan` (P1) | own mobile shell (section 5) | | | | | | | |
| Ledger Explorer (P1, ledger) | Events + verify status | Chain scene | Verify result | Checkpoints and witness | | | Verify / Tamper (demo) | Event timeline |
| Question Workspace (P2, ledger) | Assigned block + window | | Rough sheets | Overlay notice | | | Request sheet | Questions |
| Exposure Graph (P2, atlas) | Person selected | **Cytoscape graph** | At-risk questions | Legend | | | Clear selection | |
| Risk Compiler (P2, hub) | Worst exposure % | Towers scene | Approvals (n of 2) | Blueprint check | Exposure chart | | Compile / Approve | Chosen questions |
| Phoenix (P2, ledger) | Quarantined count | Rebuild scene | Advisor recommendation | Blueprint check | | Approvals | Rebuild / Approve | Old vs new diff |
| LeakWatch (P3, ledger) | Items today | | Latest verdicts | Source status | Latest image | | Run now | Feed table |
| Forensic Lab (P3, hub) | Verdict | Helix scene | **Leads + NoticeBanner** | Decoded booklet chain | Leak preview | OCR text | Upload / Send to Phoenix / Export evidence | Matches table |
| Red Team Lab (P3, atlas) | Attack chosen | Attack scene | Layers survived | Attribution held? | Before / after | | Run attack / Monte Carlo | Monte Carlo charts |

---

## 9. Words

- Plain language. Short sentences. Sentence case except display titles.
- **Never** in UI, reports or variable names: *guilty, culprit, criminal, suspect, accused, leaker*. Say **lead**, **source candidate**, **needs second evidence**.
- Alerts describe what happened to a packet or event: "E-4471 opened 50 min early by one official", not "O-02 tampered".
- Unmeasured numbers carry `IllustrativeTag`. Simulation results say "from our synthetic Red Team runs".
- No event or competition names, and no "synthetic data" / "demo data" labels in the interface. (The data is synthetic; the docs and slides say so, the product does not.)
- **Icons:** only functional ones (menu, close, chevrons). Actions are named in words ("Record scan", "Checkpoint now"); statuses use the shape marks. No decorative icon sets.

---

## 10. Accessibility checklist (every PR with UI)

- Contrast follows section 3; status = colour + icon + words.
- Keyboard: every action reachable; visible focus ring (2 px steel with ink offset).
- Tap targets at least 44 × 44 px on phones.
- `prefers-reduced-motion` respected (section 6).
- 3D canvases have `aria-hidden="true"`; the meaning is in the text beside them.
- Charts have a text summary line.
