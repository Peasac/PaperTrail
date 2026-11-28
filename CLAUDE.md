# CLAUDE.md: PaperTrail

This file tells Claude (and any new teammate) how this repository works: what we are building, the tech stack and why each piece was chosen, how to run things, and the rules every change must follow. Read `docs/PAPERTRAIL_PROJECT_GUIDE.md` for the full design. This file is the short, practical version.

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
3. **Every state change writes a ledger event** via `app.ledger.append(...)` in the same database transaction. No exceptions. `ledger_events` is append-only: never write UPDATE or DELETE against it in application code (only the explicit tamper-demo endpoint does, and it is disabled unless `DEMO_MODE=true`).
4. **Secrets come from environment variables** (`.env`, never committed). Use `app.core.config.settings`.
5. **LeakWatch reads only our own test Telegram channel, the simulated feed and the tipline.** Never add code that joins or reads private groups or scrapes real platforms.
6. **Candidates never get different questions.** Content variants are for insiders only. Booklets differ only in hidden ID layers and set order.
7. **Label illustrative numbers.** Any number shown in the UI that is not computed from our data must be labelled "illustrative".
8. **Colour is never the only signal.** Every status chip, alert and map marker also carries text.

## Tech stack, with explanations

### Backend

- **Python 3.11.** One language for the web API and all the data science, so the forensic code and the API share models and tests.
- **FastAPI.** A modern Python web framework. It gives automatic request validation and interactive API docs at `/docs`, which is handy for the demo and for teammates testing endpoints. It is async, so the background scheduler and API run in one process.
- **Pydantic v2.** Defines request and response shapes. If a field is wrong, the request is rejected before it reaches our logic.
- **SQLAlchemy 2.0 + Alembic.** SQLAlchemy maps Python classes to database tables; Alembic manages schema changes (migrations) so everyone's database matches.
- **PostgreSQL 16.** The main database. Reliable, handles JSON columns (for event payloads and variant data) and runs easily in Docker. SQLite is allowed for quick local tests only (`DATABASE_URL=sqlite:///./dev.db`).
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

- **sentence-transformers** with the model `paraphrase-multilingual-MiniLM-L12-v2`. Turns each question into a vector, so we can find matches even when wording changes. It supports Hindi and English. Small enough to run on a laptop CPU.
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

- **React 18 + TypeScript + Vite.** React builds the screens, TypeScript catches mistakes early, and Vite gives fast reloads during development.
- **Tailwind CSS.** Utility classes for quick, consistent styling. Our palette and fonts are defined once in `tailwind.config.ts`.
- **React Router.** Page routing, including the mobile `/scan` route.
- **TanStack Query.** Fetches and caches API data. **Live updates use polling, not WebSockets or SSE:**
  - the HQ map (`GET /packets/status`) and alert feed (`GET /alerts`) use `refetchInterval` of 2 seconds (1 second when `DEMO_MODE=true`)
  - the LeakWatch feed and Command Centre counts poll every 5 seconds
  - polling pauses when the tab is hidden (`refetchIntervalInBackground: false`)
  - after a mutation (scan, approval, quarantine, leak upload), call `invalidateQueries` so the change shows at once
  - on localhost a poll takes milliseconds, so this looks instant in the demo; do not add WebSocket code
- **react-leaflet + Leaflet + OpenStreetMap tiles.** The SealChain HQ map with packet markers, route lines and alert pins. Free, with no API key.
- **html5-qrcode.** Uses the phone camera to scan QR codes on the `/scan` page.
- **Browser Geolocation API.** Captures GPS position and accuracy at each scan.
- **Recharts.** Charts for the Risk Compiler exposure comparison and Red Team Monte Carlo results.
- **Cytoscape.js (react-cytoscapejs).** Draws the interactive Exposure Graph.
- **localStorage queue.** Holds scans while the phone is offline and syncs them later; late syncs are flagged.

Design palette:
- `#0c0a08` near-black
- `#2a3723` forest green
- `#b9bba8` sage
- `#e8e5dd` paper
- `#dcbc98` sand
- `#7a4f25` rust, for alerts on light backgrounds

Fonts: Fraunces for headings, DM Sans for body text.

### Infrastructure

- **Docker Compose.** One command starts PostgreSQL, the backend, the witness service and the frontend, so every teammate has the same setup.
- **Witness service** (`witness/`). A tiny separate FastAPI app with its own storage that receives signed ledger checkpoints. It stands in for an outside auditor, so even our own admin cannot quietly rewrite history.
- **HTTPS tunnel for phones** (cloudflared or ngrok). Phone browsers only allow camera and GPS on secure (HTTPS) pages, so the `/scan` page must be opened through a tunnel URL during testing and the demo.

### Quality tools

- **Backend:** ruff (lint + format), mypy (types, where practical), pytest (tests).
- **Frontend:** ESLint + Prettier, and the TypeScript compiler in strict mode.

## Repository layout

```
backend/app/
  main.py          app factory, routers, scheduler start
  core/            config (settings), security (jwt, hmac, ed25519, aes-gcm), clock (demo time)
  db/              models, session, migrations (alembic)
  ledger/          append, verify, checkpoint, merkle
  exposure/        ExposureGuard: rules, matrix, graph, rough sheets, behaviour
  compiler/        Risk Compiler: CP-SAT model, baselines
  dna/             PaperDNA: codebook, insider copies, decoys, booklets, qr, trustmark (optional)
  seals/           SealChain: packets, routes, scans, alert engine, geo
  radar/           LeakRadar: preprocess, ocr, split, match, variants, guessability, verdict
  attribution/     likelihood ratios, coverage, prior, threshold
  phoenix/         quarantine, rebuild, cancellation advisor
  watch/           LeakWatch: sources/telegram.py, sources/feed.py, sources/tipline.py, jobs
  redteam/         attacks/*.py, montecarlo.py
  evidence/        evidence pack PDF, s.63 certificate template
  api/             one router per module
backend/tests/
witness/           checkpoint receiver
frontend/src/      pages/, components/, api/, theme/
data/              generate.py, public_corpus/, feed/, seeds/
scripts/           print_labels.py, demo_reset.sh
docs/              PAPERTRAIL_PROJECT_GUIDE.md
```

## Commands

```bash
# first time
cp .env.example .env                 # fill in keys (see below)
docker compose up -d db witness
cd backend && pip install -e ".[dev]" && alembic upgrade head
python ../data/generate.py --seed 42 # writes data/seeds/
python -m app.cli seed               # loads seeds into the database
uvicorn app.main:app --reload        # API on :8000, docs at /docs

cd frontend && npm install && npm run dev   # UI on :5173

# everything at once
docker compose up --build

# tests and checks
cd backend && pytest -q && ruff check . && ruff format --check .
cd frontend && npm run lint && npm run typecheck

# demo helpers
python scripts/print_labels.py --out labels.pdf     # QR labels for envelopes
bash scripts/demo_reset.sh                          # reset DB + reseed + reset demo clock
cloudflared tunnel --url http://localhost:5173      # HTTPS URL for the phone scanner
```

## Environment variables (`.env.example`)

```
DATABASE_URL=postgresql+psycopg://papertrail:papertrail@localhost:5432/papertrail
JWT_SECRET=change-me
MASTER_KEY_B64=                 # 32 random bytes, base64 (wraps per-question AES keys)
QR_HMAC_KEY_B64=                # 32 random bytes, base64
LEDGER_ED25519_PRIVATE_B64=     # generate with: python -m app.cli keys
WITNESS_URL=http://localhost:8100
CHECKPOINT_MINUTES=5
EXPOSURE_CAP_PCT=20
ATTRIBUTION_EPSILON=0.05
ATTRIBUTION_TAU_LOG10=          # set from Red Team calibration
TELEGRAM_API_ID=
TELEGRAM_API_HASH=
TELEGRAM_CHANNELS=@our_test_channel
WATCH_INTERVAL_MINUTES=60
EXAM_DAY_MODE=false             # true -> WATCH_INTERVAL 5 min
DEMO_MODE=true                  # enables demo clock + tamper endpoint
```

## Coding conventions

- **Backend:**
  - type hints everywhere
  - Pydantic schemas in `schemas.py` per module
  - business logic in `service.py`, not in routers
  - routers stay thin
- **Ledger writes:**
  - use `with db.begin(): ...; ledger.append(db, actor, type, obj, payload)`
  - event `type` names are `module.verb`, for example `seals.scan`, `compiler.sign`, `radar.match`
- **Time:** always use `app.core.clock.now()` (it supports the demo fast-forward), never `datetime.now()` directly. Store UTC; display IST in the UI.
- **IDs:**
  - UUIDs internally
  - human codes for display (T-07, E-4471, booklet 7731)
  - booklet IDs are 32-bit integers
- **Randomness:** pass a seeded `random.Random` or `numpy.random.Generator`; never use global random state. Tests and Monte Carlo must be reproducible.
- **Attribution output:** always include `log10_lr`, per-layer contributions, `coverage`, `prior_mult` and `status` (`lead` or `inconclusive`).
- **Frontend:**
  - one folder per page
  - API calls only through `src/api/` hooks
  - palette and fonts from the theme
  - text labels on every status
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
- **Guessability:** `radar/guessability.py`. The highest cosine similarity to `data/public_corpus/`.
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
