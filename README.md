# PaperTrail

**Every paper leaves a trail.**

PaperTrail is a tamper-evident exam paper management system with forensic traceability. It follows a question paper from the setter's desk to the exam hall and, when a leak appears, works out what leaked, which copy it came from and what to do next.

Built for **Datanyx 2026 · EdTech · Problem ED-03 (PS ID 1603)**: *Tamper-Evident Question Paper Management System with Forensic Traceability.*

> **All data in this repository is synthetic.** No real names, ID numbers or exam questions. All results come from our own simulated runs.

---

## Why

Recent exam leaks (NEET-UG 2024 and 2026, UP Police Constable and UPPSC RO/ARO in February 2024, UGC-NET 2024) share a pattern: the paper escapes through **people who are allowed to touch it**, not outsiders breaking locks. In our team's sample of 31 verified leaks, an insider took part in at least 74%, and none was traced by a watermark or serial number.

Most existing approaches guard the container (encryption, time locks, CCTV). PaperTrail targets three gaps:

1. a fingerprint that survives retyping or memorisation
2. one custody record from setter to exam hall
3. a tested tool that turns a leak into a ranked list of leads

## The idea: four rules

| Rule | What it means |
|---|---|
| **Cap** | Nobody sees enough of the final paper to be worth bribing. |
| **Mark** | Every insider copy and every printed booklet quietly names its holder. |
| **Record** | Every hand-off goes into a log nobody can secretly edit. |
| **Recover** | A leak triggers a rebuild of the paper, not a national cancellation. |

Candidates always sit the same questions. Only insiders' pre-exam copies and hidden booklet IDs differ.

Headline metric, the **Leak Clock**: minutes from first sighting of a leak to a ranked list of likely sources and a rebuilt paper.

## Architecture

```
 SETTING            ASSEMBLY           PRINTING         TRANSPORT & CENTRE       ONLINE
 ExposureGuard  ->  Risk Compiler  ->  Booklet IDs  ->  SealChain           ->  LeakWatch
 PaperDNA (insider variants, decoys)                                              |
                                                                                  v
                                          LeakRadar  ->  Attribution  ->  Phoenix + Evidence Desk
 ---------------------------------------------------------------------------------------------
 Witness Ledger (hash-chained log underneath everything)      Red Team Lab (attacks our own system)
```

## Modules

| # | Module | What it does |
|---|---|---|
| 1 | **ExposureGuard** | Per-question encryption, role separation, an exposure budget (no insider sees more than K% of the paper), an exposure graph, rough-sheet control, behaviour signals, and signed handoff receipts (setter to translator to approver: both sides confirm a hash of the sealed block; only received blocks enter the paper). |
| 2 | **Risk Compiler** | Picks the final paper with OR-Tools CP-SAT to minimise the worst insider exposure while meeting syllabus, difficulty and family constraints. Two approvers sign it from an approval card of numbers (topic balance, difficulty, exposure) without reading a question; the full paper is assembled only inside the print job. |
| 3 | **PaperDNA** | Gives each insider a unique codeword of expert-approved question variants and option orders, plus decoy questions. Booklets carry hidden IDs (signed QR, set order, and a typography pattern in the option indents that names the booklet even with the QR cut off); an invisible watermark (TrustMark) is planned but not in this build. |
| 4 | **Witness Ledger** | Append-only, SHA-256 hash-chained, Ed25519-signed event log with Merkle checkpoints sent to an outside witness service. |
| 5 | **LeakRadar** | Takes a suspected leak (image, PDF, text): OCR, question splitting, multilingual embedding match, variant detection, guessability score, and a verdict of "real", "not our paper" or "inconclusive". |
| 6 | **Attribution Engine** | Ranks insiders by likelihood ratio with per-layer contributions, coverage and a capped behaviour prior. Returns a **lead** only above a calibrated threshold, otherwise **inconclusive**. |
| 7 | **Phoenix** | Quarantines leaked questions and their families, rebuilds the paper, requires two approvals, and advises on cancellation scope. |
| 8 | **Red Team Lab & Evidence Desk** | Attacks our own system (phone photo, retype, handwrite, paraphrase, a translator's Hindi copy, mixed copies, log edits) with Monte Carlo metrics, a Results screen that re-measures everything we report, and exports an evidence pack PDF with a BSA s.63 certificate template. |
| 9 | **SealChain** | A press packing station (every booklet QR scanned into its envelope before the seal), HMAC-signed QR seals on envelopes and containers, route plans with geofenced checkpoints, a mobile `/scan` page with a driver trip mode (location between scans), and an alert engine (missed, early, wrong place, duplicate QR, single official, invalid signature, left the press unsealed, van stopped, off route, tracking lost). |
| 10 | **LeakWatch** | Watches our own test Telegram channel, a simulated social feed and a public tipline, and pipes items into LeakRadar. |

> **Lead only. Acting on a person needs a second, independent piece of evidence.**
> PaperTrail never outputs a verdict about a person.

## Tech stack

**Backend:** Python 3.11, FastAPI, Pydantic v2, SQLAlchemy 2.0 + Alembic, PostgreSQL 16, APScheduler, PyJWT, `cryptography` (AES-GCM, HMAC-SHA256, Ed25519, SHA-256).

**Optimisation & data science:** Google OR-Tools (CP-SAT), NetworkX, scikit-learn (IsolationForest), NumPy, pandas.

**Leak forensics:** a local character n-gram matcher (scikit-learn), or sentence-transformers (`paraphrase-multilingual-MiniLM-L12-v2`) once downloaded with `python -m app.cli models --download`; rapidfuzz; Tesseract (`eng+hin`) or PaddleOCR (optional, English); OpenCV; imagehash; datasketch (optional). TrustMark is not in this build.

**Documents:** PyMuPDF, ReportLab, qrcode.

**Monitoring:** Telethon (own test channel only), simulated JSON feed, tipline form.

**Frontend:** React 18, TypeScript, Vite, Tailwind CSS, React Router, TanStack Query, three.js (react-three-fiber + drei) for the 3D hero scenes, framer-motion, react-leaflet + OpenStreetMap, html5-qrcode, Recharts, Cytoscape.js. Responsive bento layout for desktop and phones (see [`docs/DESIGN.md`](docs/DESIGN.md)).

**Live updates:** polling via TanStack Query (1–2 s on the HQ map and alert feed), not WebSockets. The SealChain alert engine runs immediately after each scan and demo-clock change, with a 30-second background job as a safety net.

**Runs locally:** one script starts the witness, the API and the UI on a laptop (SQLite by default, PostgreSQL optional). No Docker, no server. A cloudflared tunnel gives phones HTTPS for the scanner.

Everything runs locally. No paid APIs and no third-party AI services.

## Getting started

Needs Python 3.11 or 3.12 and Node 20+. Everything runs on your laptop.

```powershell
# Windows
powershell -ExecutionPolicy Bypass -File scripts\run_local.ps1 -Reset
```

```bash
# macOS / Linux
bash scripts/run_local.sh --reset
```

This installs everything on first run, creates fresh demo data, starts the witness (:8100), the API (:8000, docs at /docs) and the UI (:5173), and opens the browser. Leave out `-Reset` / `--reset` to keep the current data.

### Tests and checks

```bash
cd backend && pytest -q && ruff check . && ruff format --check . && mypy app
cd frontend && npm run lint && npm run typecheck && npm run test
```

### Demo helpers

```bash
python scripts/scan.py E-4471 --as O-02 --at C212   # a real seal scan from the laptop
python scripts/print_labels.py --out labels.pdf      # QR labels for envelopes
powershell -File scripts\tunnel.ps1                  # HTTPS address for the phone scanner
cd backend && python -m app.cli calibrate --write    # re-run the Red Team threshold calibration
# public tipline: http://localhost:5173/tip (no login)
```

### Environment variables

See `.env.example`. Key settings: `DATABASE_URL`, `JWT_SECRET`, `MASTER_KEY_B64`, `QR_HMAC_KEY_B64`, `LEDGER_ED25519_PRIVATE_B64`, `WITNESS_URL`, `EXPOSURE_CAP_PCT`, `ATTRIBUTION_EPSILON`, `ATTRIBUTION_TAU_LOG10`, `TELEGRAM_*`, `EXAM_DAY_MODE`, `DEMO_MODE`. Secrets are never committed.

## Repository layout

```
backend/app/       one package per module (ledger, exposure, compiler, dna, seals,
                   radar, attribution, phoenix, watch, redteam, evidence, api, core, db)
backend/tests/
witness/           checkpoint receiver (stands in for an outside auditor)
frontend/src/      pages/, components/, api/, theme/
data/              cast.json, generate.py, public_corpus/, feed/, seeds/
scripts/           print_labels.py, demo_reset.sh
```

## Synthetic dataset

Generated by `data/generate.py --seed 42` (question templates in `data/qbank.py`; the seed command runs it on first use), at demo scale: one Physics paper, 114 NCERT-style questions written by us in 57 families (every Physics question type, two questions each) and 20 blocks, 274 numeric versions, 32 decoys, Hindi versions of every question and translator decoy (`data/hindi.py`, written by us), 10 setters (two blocks each) and 4 Hindi translators who share all blocks, 2 approvers, 14 days of sessions and access events (T-07 is the planted source; S-05's night work and T-01's new laptop are harmless noise), 40 handoff receipts with one block waiting for its approver, a physical chain of 1 press, 1 warehouse, 3 centres, 6 containers, 30 envelopes and 900 booklets, a public corpus of 80 generic questions (`data/public_corpus/`) and 20 simulated social posts (`data/feed/posts.json`).

What the seed produces, from our own runs: the compiled paper's worst insider exposure is 26.7% against a 35% cap (random papers meeting the same rules average 29.1%; taking the newest questions first gives 33.3%). With four translators sharing every block, each sees about a quarter of the bank, so the gap is small at demo scale. The attribution threshold calibrates to log10 LR 2.0 with no innocent insider crossing it in 2,950 simulated cases.

## Honest limits

- Software cannot stop an expert memorising what they are allowed to see; the exposure cap limits how much that matters.
- LeakWatch covers public sources and voluntary tips only, never private groups.
- QR seals make tampering visible, not impossible.
- Variants need sign-off for equal difficulty. Setters sign off the versions of questions they wrote (there are no moderators in this cast), and unsigned versions carry no weight; the seeded sign-offs stand in for real subject experts.
- Driver tracking has no road map: the off-route check is a 2.5 km corridor around the straight line between two checkpoints. The phone trip mode has not been tested on a real drive.
- All results come from synthetic data. Attribution outputs are leads with error bounds, not findings about people.
- Matching runs on a local n-gram model unless the multilingual embedding model is installed (`python -m app.cli models --check` says which; the screens say it too). The embedding path's thresholds have not been tuned on our bank yet. OCR is Tesseract unless PaddleOCR is. Hindi covers every question in the Physics bank. Handwriting in the demo is rendered, not real.
- Telegram monitoring needs the team's own API credentials and reads only our own test channel, never public or private groups.
- The typography booklet ID survives clean scans, screenshots and a cut-off QR in our runs, and about three in four simulated phone photos; it is never trusted unless it clearly beats every other booklet.
- The phone scanner's offline queue was checked in an emulated mobile browser; the real-phone run over the tunnel is still to do (`docs/PHONE_SCANNER.md`).
- Staff monitoring must follow the DPDP Act; dashboards are pseudonymised and a name is revealed only with two officials' approval.

## Documentation

- [`docs/PAPERTRAIL_PROJECT_GUIDE.md`](docs/PAPERTRAIL_PROJECT_GUIDE.md): the full design (modules, data model, algorithms, API, screens, demo script, success metrics).
- [`docs/DESIGN.md`](docs/DESIGN.md): the design system (bento layout, palette, type, 3D rules, shared components, screen map).
- [`PLAN.md`](PLAN.md): the 3-person build plan, API route contracts (inputs and outputs), cross-module function contracts and timeline.
- [`CLAUDE.md`](CLAUDE.md): the short practical guide and the non-negotiable rules for every change.
- [`docs/CHECK_EVERYTHING.md`](docs/CHECK_EVERYTHING.md): a tick-list to run it on a Windows laptop and check every part yourself.
- [`docs/PRESENT_NOW.md`](docs/PRESENT_NOW.md): the 10-step stage demo, with clicks, commands and lines.
- [`docs/PHONE_SCANNER.md`](docs/PHONE_SCANNER.md): the phone scanner over an HTTPS tunnel, including offline scans.
