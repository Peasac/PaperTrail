# CLAUDE.md: PaperTrail

This file tells Claude (and any new teammate) how this repository works: what we are building, the tech stack and why each piece was chosen, how to run things, and the rules every change must follow. Read `docs/PAPERTRAIL_PROJECT_GUIDE.md` for the full design, `PLAN.md` for who builds what and the API contracts, and `docs/DESIGN.md` for the design system. This file is the short, practical version.

## What PaperTrail is

A tamper-evident exam paper management system with forensic traceability, built for Datanyx 2026 (problem ED-03). It follows a question paper from the setter's desk to the exam hall and, when a leak appears, works out what leaked, which copy it came from and what to do next. Tagline: "Every paper leaves a trail."

Ten modules:
1. ExposureGuard
2. Risk Compiler
3. PaperDNA
4. Witness Ledger
5. LeakRadar
6. Attribution Engine
7. Phoenix
8. Red Team Lab and Evidence Desk
9. SealChain
10. LeakWatch

Each one lives in its own package under `backend/app/`.

## Non-negotiable rules

1. **Synthetic data only.** Never add real names, phone numbers, Aadhaar or ID numbers, or real exam questions. Our question bank is written by us in NCERT style. Do not copy NCERT or past-paper text.
2. **Never accuse.**
   - Attribution returns ranked leads with likelihood ratios, or "inconclusive".
   - Never write UI text, report text or variable names that call someone guilty.
   - Every attribution view must show: "Lead only. Acting on a person needs a second, independent piece of evidence."
3. **Every state change writes a ledger event** via `ledger.append(db, actor_id, type, object_type, object_id, payload)` in the same database transaction. No exceptions. `ledger_events` is append-only: never write UPDATE or DELETE against it in application code (only the explicit tamper-demo endpoint does, and it is disabled unless `DEMO_MODE=true`).
4. **Secrets come from environment variables** (`.env`, never committed). Use `app.core.config.settings`.
5. **LeakWatch reads only our own test Telegram channel, the simulated feed and the tipline.** Never add code that joins or reads private groups or scrapes real platforms.
6. **Candidates never get different questions.** Content variants are for insiders only. Booklets differ only in hidden ID layers and set order.
7. **Label illustrative numbers.** Any number shown in the UI that is not computed from our data must be labelled "illustrative".
8. **Colour is never the only signal.** Every status chip, alert and map marker also carries text.

## Tech stack, with explanations

### Backend

- **Python 3.11** (3.12 also works). One language for the web API and all the data science, so the forensic code and the API share models and tests.
- **FastAPI.** A modern Python web framework. It gives automatic request validation and interactive API docs at `/docs`, which is handy for the demo and for teammates testing endpoints. It is async, so the background scheduler and API run in one process.
- **Pydantic v2.** Defines request and response shapes. If a field is wrong, the request is rejected before it reaches our logic.
- **SQLAlchemy 2.0 + Alembic.** SQLAlchemy maps Python classes to database tables; Alembic manages schema changes (migrations) so everyone's database matches. Portable column types (`Uuid`, JSON/JSONB) so the same models run on PostgreSQL and SQLite.
- **psycopg 3.** The PostgreSQL driver (`postgresql+psycopg://`).
- **pydantic-settings.** Loads `.env` into `app.core.config.settings`.
- **httpx.** Backend → witness calls.
- **PostgreSQL 16.** The main database. Reliable, handles JSON columns (for event payloads and variant data). SQLite is the default for the local demo (`scripts/run_local.*` sets `DATABASE_URL=sqlite:///.../dev.db`); every feature and test also runs on PostgreSQL.
- **APScheduler.** Runs background jobs inside the backend:
  - the SealChain alert engine every 30 seconds (a safety net: alerts are also evaluated immediately after every `POST /scans` and `POST /demo/clock`)
  - ledger checkpoints every 5 minutes
  - LeakWatch scans on a configurable interval (hourly normally, 5 minutes in "exam day" mode)
- **PyJWT.** Simple login tokens for demo roles (setter, translator, official, investigator, HQ). Role checks happen in FastAPI dependencies.
- **cryptography (Python library).** All the security primitives:
  - **AES-GCM:** encrypts each question at rest, one random key per question, wrapped by a master key from the environment.
  - **HMAC-SHA256:** signs QR payloads on envelopes and booklets, so a forged or retyped QR fails verification.
  - **Ed25519:** signs ledger entries and checkpoints. Fast, small signatures that prove a record came from our server.
  - **SHA-256** (hashlib): the hash chain, file evidence hashes and Merkle roots.

### Optimisation and data science

- **Google OR-Tools (CP-SAT solver).** Powers the Risk Compiler. We give it the rules for a fair paper (syllabus counts, difficulty band, one question per family, no quarantined items) and the goal (minimise the most that any insider has seen), and it finds the best selection. Free, fast and well documented.
- **NetworkX.** Builds the Exposure Graph (people → questions → sessions → devices → rooms). Used to answer "what could this person have leaked?" and to export nodes and edges to the frontend.
- **scikit-learn.**
  - `IsolationForest` gives a behaviour anomaly score per insider: an algorithm that spots unusual behaviour by how easily a point separates from the crowd.
  - Plus basic metrics for the Red Team Lab (precision, recall, false-accusation rate).
- **NumPy / pandas.** Data generation, feature tables and Monte Carlo results.

### Leak forensics (LeakRadar)

- **sentence-transformers** with the model `paraphrase-multilingual-MiniLM-L12-v2`. Turns each question into a vector, so we can find matches even when wording changes. It supports Hindi and English. Small enough to run on a laptop CPU. Optional: used only when installed and its weights are in `MODELS_DIR/paraphrase-multilingual-MiniLM-L12-v2`. Otherwise `radar/match.py` uses a local character n-gram TF-IDF model (scikit-learn) with numbers masked, which needs no download; each engine has its own thresholds there.
- **rapidfuzz.** Fast fuzzy string matching to confirm candidate matches and compare answer options.
- **PaddleOCR** (English + Hindi models). Reads text from leaked photos and scans. **pytesseract** (Tesseract with `eng+hin`) is the lighter fallback when PaddleOCR is hard to install.
- **OpenCV (opencv-python-headless).**
  - image clean-up: deskew, crop, contrast
  - QR decoding (`QRCodeDetector`)
  - the Red Team "phone photo" attack: perspective warp, blur, JPEG compression
- **imagehash.** Perceptual hashes, so a resized or recompressed copy of an already-seen leak is recognised as a duplicate.
- **datasketch (MinHash)** (optional). Near-duplicate detection across many text posts in LeakWatch.
- **TrustMark (Adobe, MIT licence)** (nice to have). Hides a 100-bit invisible watermark in booklet page images that survives screenshots and phone photos. It needs PyTorch, so it is an optional extra: `pip install -e ".[watermark]"`. Check its README for the current encode and decode API before using it.

### Documents and codes

- **PyMuPDF (fitz)** and **ReportLab.** Generate insider copies, candidate booklets, QR label sheets and the evidence pack PDF. PyMuPDF is also used to rasterise PDFs for OCR and watermarking.
- **qrcode** (Python). Generates QR images for envelopes, containers and booklets.

### Monitoring (LeakWatch)

- **Telethon.** A Python client for Telegram's API. We log in once with a team member's account and read only our own test channel (listed in `TELEGRAM_CHANNELS`). It needs `TELEGRAM_API_ID` and `TELEGRAM_API_HASH` from my.telegram.org. A user session (not a bot) is required to read channel history. The session file goes in `.secrets/` and is never committed.
- **Simulated feed:** JSON plus images in `data/feed/`, standing in for YouTube, X and forums.
- **Tipline:** a public upload form (`POST /api/tipline`).

### Frontend

Versions are pinned together because they must agree (React 18 is the line that react-three-fiber 8, drei 9 and react-leaflet 4 support).

- **React 18.3 + TypeScript 5 (strict) + Vite 5.** React builds the screens, TypeScript catches mistakes early, and Vite gives fast reloads during development.
- **Tailwind CSS 3.4.** Utility classes for quick, consistent styling. Palette, fonts, radii and the bento grid areas are defined once in `tailwind.config.ts` (v3 config file; do not upgrade to v4, which drops it). `clsx` + `tailwind-merge` for class composition.
- **React Router 6.** Page routing, including the mobile `/scan` route.
- **TanStack Query 5.** Fetches and caches API data. **Live updates use polling, not WebSockets or SSE:**
  - the HQ map (`GET /packets/status`) and alert feed (`GET /alerts`) use `refetchInterval` of 2 seconds (1 second when `DEMO_MODE=true`)
  - the LeakWatch feed and Command Centre counts poll every 5 seconds
  - polling pauses when the tab is hidden (`refetchIntervalInBackground: false`)
  - after a mutation (scan, approval, quarantine, leak upload), call `invalidateQueries` so the change shows at once
  - on localhost a poll takes milliseconds, so this looks instant in the demo; do not add WebSocket code
- **openapi-typescript.** `npm run gen:api` turns the backend's `/openapi.json` into `src/api/schema.ts`. Never hand-write response types.
- **three.js + @react-three/fiber 8 + @react-three/drei 9.** The 3D hero scenes (one per screen, see `docs/DESIGN.md` section 6). fiber is React's renderer for three.js; drei adds helpers (cameras, controls, text, shadows). Scenes are lazy-loaded, respect `prefers-reduced-motion`, and never fetch remote assets.
- **framer-motion 11.** 2D motion: tile entrances, hover, page transitions.
- **lucide-react.** Icons; every status chip has one (colour is never the only signal).
- **@fontsource** packages. Self-hosted fonts so the demo works offline.
- **react-leaflet 4 + Leaflet + OpenStreetMap tiles.** The SealChain HQ map with packet markers, route lines and alert pins. Free, with no API key.
- **html5-qrcode.** Uses the phone camera to scan QR codes on the `/scan` page.
- **Browser Geolocation API.** Captures GPS position and accuracy at each scan.
- **Recharts 2.** Charts for the Risk Compiler exposure comparison and Red Team Monte Carlo results.
- **Cytoscape.js (react-cytoscapejs).** Draws the interactive Exposure Graph.
- **localStorage queue.** Holds scans while the phone is offline and syncs them later; late syncs are flagged.
- **Vitest + Testing Library.** Small component tests for shared components.

Design (full system in `docs/DESIGN.md`):
- **Layout:** a bento grid of rounded tiles under a top navigation bar (Title, Hero, Card, Text, Media, Body, CTA), 12 columns on desktop, 6 on tablets, 1 on phones with a sticky CTA. Every screen works on desktop and phone.
- **Palette** (no other hues; text is only ink or umber on light backgrounds):
  - `#290907` ink: text, dark tiles, red severity
  - `#57473A` umber: secondary text, borders, amber severity
  - `#6E8658` moss: OK / verified (fill)
  - `#73A1B2` steel: info / in transit (fill)
  - `#D0D5CE` mist: tile surfaces, neutral chips
  - `#EFE9E1` paper: page background
- **Fonts:** Instrument Serif for display headings and big numbers (Michroma only for the wordmark), DM Sans for body text, JetBrains Mono for codes, hashes and times.

### Infrastructure

- **Local only.** No Docker and no server: `scripts/run_local.ps1` (Windows) or `scripts/run_local.sh` starts the witness, the API and the UI on one laptop.
- **Witness service** (`witness/`). A tiny separate FastAPI app with its own storage that receives signed ledger checkpoints. It stands in for an outside auditor, so even our own admin cannot quietly rewrite history.
- **HTTPS tunnel for phones** (cloudflared, `scripts/tunnel.ps1`). Phone browsers only allow camera and GPS on secure (HTTPS) pages, so the `/scan` page must be opened through a tunnel URL during testing and the demo. Vite accepts the tunnel hosts (`server.allowedHosts`).

### Quality tools

- **Backend:** ruff (lint + format; the `DTZ` rule bans `datetime.now()` outside `core/clock.py`), mypy (types, where practical), pytest (tests run on SQLite by default, on PostgreSQL with `TEST_DATABASE_URL`).
- **Frontend:** ESLint + Prettier, and the TypeScript compiler in strict mode.

## Repository layout

```
backend/app/
  main.py          app factory, routers, scheduler start
  cli.py           keys, seed, checkpoint, verify
  core/            config (settings), security (jwt, hmac, ed25519, aes-gcm), clock (demo time), schemas (shared models)
  db/              models, session, migrations (alembic)
  platform/        users, demo login, demo clock, Command Centre summary
  ledger/          append, verify, checkpoint, merkle
  exposure/        ExposureGuard: rules, matrix, graph, rough sheets, behaviour
  compiler/        Risk Compiler: CP-SAT model, baselines
  dna/             PaperDNA: codebook, insider copies, decoys, booklets, qr, trustmark (optional)
  seals/           SealChain: packets, routes, scans, press packing, driver trips, alert engine, geo
  handoff/         signed handoff receipts (setter -> translator -> approver)
  radar/           LeakRadar: preprocess, ocr, split, match, variants, guessability, verdict
  attribution/     likelihood ratios, coverage, prior, threshold
  phoenix/         quarantine, rebuild, cancellation advisor
  privacy/         name reveal (two officials), encrypted synthetic identities
  watch/           LeakWatch: sources/telegram.py, sources/feed.py, sources/tipline.py, jobs
  redteam/         attacks/*.py, montecarlo.py
  evidence/        evidence pack PDF, s.63 certificate template
  api/             one router per module
backend/tests/
witness/           checkpoint receiver
frontend/src/      routes.tsx (every screen: path, roles, owner), pages/, components/, scenes/ (3D), api/, auth/, lib/
data/              cast.json (shared demo users + sites), generate.py, qbank.py, hindi.py, public_corpus/, feed/, seeds/
scripts/           print_labels.py, demo_reset.sh
docs/              PAPERTRAIL_PROJECT_GUIDE.md, DESIGN.md
```

## Commands

```bash
# everything, first time or any time (Windows; use scripts/run_local.sh elsewhere)
powershell -ExecutionPolicy Bypass -File scripts\run_local.ps1 -Reset   # fresh data
powershell -ExecutionPolicy Bypass -File scripts\run_local.ps1          # keep data

# by hand
cd backend && pip install -e ".[dev]"     # add ,forensics,watch for LeakRadar / LeakWatch extras
python -m app.cli keys --write            # fills the blank keys in .env
alembic upgrade head
python -m app.cli seed                    # cast, physical chain, question bank, papers, booklets...
python -m app.cli models --check          # which matching / OCR engines are active (--download fetches the embedding model)
uvicorn app.main:app --reload             # API on :8000, docs at /docs
cd ../witness && uvicorn app:app --port 8100
cd ../frontend && npm install && npm run dev   # UI on :5173

# tests and checks
cd backend && pytest -q && ruff check . && ruff format --check .
TEST_DATABASE_URL=postgresql+psycopg://papertrail:papertrail@localhost:5432/papertrail_test pytest -q
cd frontend && npm run lint && npm run typecheck && npm run test

# demo helpers
python scripts/scan.py E-4471 --as O-02 --at C212   # real seal scan from a laptop
python scripts/drive.py --scenario stop             # a driver's van on an open trip (normal|stop|detour|dark)
python scripts/print_labels.py --out labels.pdf     # QR labels for envelopes
bash scripts/demo_reset.sh                          # reset DB + witness + reseed
powershell -File scripts\tunnel.ps1                 # HTTPS URL for the phone scanner
```

## Environment variables (`.env.example`)

`.env.example` in the repo root is the reference. Key settings:

```
DATABASE_URL=postgresql+psycopg://papertrail:papertrail@localhost:5432/papertrail
JWT_SECRET=change-me             # cli keys --write replaces it
MASTER_KEY_B64=                  # 32 random bytes, base64 (wraps per-question AES keys)
QR_HMAC_KEY_B64=                 # 32 random bytes, base64
LEDGER_ED25519_PRIVATE_B64=      # 32-byte Ed25519 seed, base64
WITNESS_URL=http://localhost:8100
CHECKPOINT_MINUTES=5
EXPOSURE_CAP_PCT=35              # 4 translators share every block
PAPER_APPROVERS=O-01,O-02        # the two officials who approve papers
ATTRIBUTION_EPSILON=0.05
ATTRIBUTION_TAU_LOG10=           # set from Red Team calibration
TELEGRAM_API_ID=
TELEGRAM_API_HASH=
TELEGRAM_CHANNELS=@our_test_channel
WATCH_INTERVAL_MINUTES=60
EXAM_DAY_MODE=false              # true -> watch interval 5 min
DEMO_MODE=true                   # enables demo clock + tamper endpoint
RUN_SCHEDULER=true               # false in tests; one uvicorn worker only
CORS_ORIGINS=http://localhost:5173
STORAGE_DIR=./storage            # uploads, scan photos, generated PDFs
MODELS_DIR=./models              # ML model weights
OCR_ENGINE=paddle                # paddle | tesseract
TIPLINE_MAX_MB=10
TIPLINE_RATE_PER_HOUR=10
DEPLOY_ENV=local                 # local | hosted (PLAN.md section 11)
DEMO_PASSWORDS=                  # hosted only: role:password pairs
LOGIN_FAILURES_PER_MINUTE=5
VITE_API_URL=/api                # frontend build time
```

Generate the three keys with `python -m app.cli keys --write` (from `backend/`). It only fills blank values, so it never orphans encrypted data.

## Coding conventions

- **Backend:**
  - type hints everywhere
  - Pydantic schemas in `schemas.py` per module
  - business logic in `service.py`, not in routers
  - routers stay thin
- **Transactions and ledger writes:**
  - routes depend on `get_db` (`app.db.session`): **one transaction per request**, committed at the end, rolled back on any exception
  - services make their changes and call `ledger.append(db, actor_id, type, object_type, object_id, payload)` next to them; they never call `db.commit()`
  - background jobs and scripts use `with session_scope() as db:` (same behaviour)
  - event `type` names are `module.verb` from PLAN.md section 6, for example `seals.scan`, `compiler.sign`, `radar.match`
  - payloads hold IDs and numbers, never question text or names
- **Auth:** protect routes with `user: models.User = require_role("admin", "official")` (from `app.core.security`); `require_role()` with no roles means any logged-in user.
- **Heavy imports:** forensics libraries (sentence-transformers, OpenCV, PaddleOCR, Telethon, TrustMark) are optional extras. Import them inside functions, not at module top, so the API boots without them.
- **Time:** always use `app.core.clock.now()` (it supports the demo fast-forward), never `datetime.now()` directly. Store UTC; display IST in the UI.
- **IDs:**
  - UUIDs internally
  - human codes for display (T-07, E-4471, booklet 7731)
  - booklet IDs are 32-bit integers
- **Randomness:** pass a seeded `random.Random` or `numpy.random.Generator`; never use global random state. Tests and Monte Carlo must be reproducible.
- **Attribution output:** always include `log10_lr`, per-layer contributions, `coverage`, `prior_mult` and `status` (`lead` or `inconclusive`).
- **Frontend:**
  - one folder per page
  - add or change a screen in `src/routes.tsx` first (path, roles, owner); the nav and guards follow
  - API calls only through `src/api/` hooks (ESLint blocks `fetch` elsewhere); types come from `npm run gen:api`
  - palette, fonts and components from `docs/DESIGN.md` (use the shared components; don't restyle per page)
  - text labels on every status
  - every screen built mobile-first and checked at phone, tablet and desktop widths
  - 3D only in the Hero tile, lazy-loaded, with a static fallback
- **Tests:** every module gets unit tests for its core function, plus at least one end-to-end test:
  - ledger: an edited row fails verify
  - compiler: constraints hold and the exposure cap is met
  - radar: a known leak matches the right questions
  - attribution: the planted leaker ranks first on a clean leak and the result is inconclusive on a generic one
  - seals: each alert type fires on a crafted scenario

## Key algorithms (where to look)

- **Risk Compiler:** `compiler/model.py`. Binary `x_i`; blueprint, difficulty, family and quarantine constraints; for each insider `Σ w_i·E[a][i]·x_i ≤ T`; minimise T.
- **Codewords:** `dna/codebook.py`. A random codeword per insider over variant positions, with a minimum Hamming distance check.
- **Likelihood ratio:** `attribution/lr.py`.
  - per observed position: a match adds `log10((1-ε)·k)` and a mismatch adds `log10(ε·k/(k-1))`
  - a unique decoy hit adds a capped bonus
  - positions are weighted by `1 - guessability`
  - the prior multiplier is clipped to [0.5, 2]
- **Guessability:** `radar/match.py`. The highest cosine similarity to `data/public_corpus/corpus.json`.
- **Verdict:** `radar/verdict.py`. "real", "not our paper" or "inconclusive" (thresholds in the guide, section 8.5).
- **SealChain checks:** `seals/alerts.py`.
  - haversine distance vs `radius_m + accuracy_m`
  - implied speed > 120 km/h, or a scan after opening, counts as a duplicate
  - fewer distinct scanners than required at opening
  - HMAC verification with constant-time compare
- **Ledger:** `ledger/chain.py`. `hash_n = SHA256(hash_{n-1} || canonical_json)`, Ed25519 signature, Merkle checkpoint to the witness.

## When adding things

- **New Red Team attack:** add `redteam/attacks/<name>.py` with `apply(artifact, rng) -> artifact`, register it in `redteam/registry.py`, and add it to the Monte Carlo default list and the UI buttons.
- **New LeakWatch source:** add `watch/sources/<name>.py` implementing `fetch_since(cursor) -> list[LeakItemIn]`, and register it in `watch/registry.py`. It must only read sources we own or that are public and allowed.
- **New alert type:** add a rule in `seals/alerts.py` with a severity, a plain-language message, a test scenario and a ledger event.

## What not to do

- Do not add blockchain, smart contracts or IPFS. The hash-chained ledger with an outside witness gives us tamper evidence without them, and judges have seen blockchain many times.
- Do not call paid APIs or send question content to third-party AI services. Everything runs locally.
- Do not add features that give candidates different questions.
- Do not claim accuracy numbers that did not come from our own Red Team runs.
