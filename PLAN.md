# PLAN.md: PaperTrail build plan (3 people)

This file splits the build between three people and fixes every **contract** between them up front: HTTP routes with inputs and outputs, the Python functions one person's module calls in another's, and the ledger event names. If everyone builds to these contracts, each person can work alone and integration is mostly wiring.

Read with: [`docs/PAPERTRAIL_PROJECT_GUIDE.md`](docs/PAPERTRAIL_PROJECT_GUIDE.md) (full design), [`docs/DESIGN.md`](docs/DESIGN.md) (design system: bento layout, palette, 3D rules, shared components) and [`CLAUDE.md`](CLAUDE.md) (rules). The rules in CLAUDE.md apply to every task here.

---

## Contents

1. Who owns what
2. Working agreement (how we avoid stepping on each other)
3. Shared conventions for every route
4. HTTP route contracts
5. Python cross-module contracts
6. Ledger event catalogue
7. Per-person task lists
8. Timeline and integration checkpoints
9. Demo script ownership
10. Definition of done
11. Deployment
12. Changes since the first draft

---

## 1. Who owns what

Each person owns a **vertical slice**: backend package, its routes, its tests **and** its frontend screens. That way nobody waits on a separate frontend person.

| | **P1: Platform & Custody** | **P2: Paper & DNA** | **P3: Forensics & Watch** |
|---|---|---|---|
| Modules | Witness Ledger (4), SealChain (9) | ExposureGuard (1), Risk Compiler (2), PaperDNA (3), Phoenix (7) | LeakRadar (5), Attribution (6), Red Team Lab & Evidence Desk (8), LeakWatch (10) |
| Backend packages | `core/`, `db/`, `ledger/`, `seals/`, `main.py`, `witness/` | `exposure/`, `compiler/`, `dna/`, `phoenix/` | `radar/`, `attribution/`, `redteam/`, `evidence/`, `watch/` |
| Also owns | Docker Compose, `.env.example`, auth, demo clock, DB models + migrations, CI checks, `scripts/`, `data/cast.json`, the **physical-chain data** (packets, routes, pre-recorded scans: `seals/generator.py`), `docs/DESIGN.md` and the shared frontend components | `data/generate.py`, seeds, `python -m app.cli seed`, public corpus | `data/feed/`, our test Telegram channel, Monte Carlo + τ calibration |
| Frontend | App shell, router, theme, shared components (DESIGN.md section 7), `src/api/` client, Login, Command Centre (HQ), SealChain HQ map, `/scan`, Ledger Explorer | Question Workspace, Exposure Graph, Risk Compiler, Phoenix | Forensic Lab, LeakWatch feed, Red Team Lab, evidence export button |
| Demo steps | 1, 7, 9 | 2, 3, 4, 6 | 5, 8, 10 |

---

## 2. Working agreement

1. **Contracts first (H0–2).** This file is the contract. Changing a route or function signature after H2 needs a message in the team chat and an edit to this file in the same PR.
2. **Stubs by H6.** Every route in section 4 exists by H6 and returns realistic **fixture JSON** with the final shape, even if the logic is fake. Frontends build against stubs, so nobody waits for real logic.
3. **Types from OpenAPI.** P1 adds `npm run gen:api`, which runs `openapi-typescript http://localhost:8000/openapi.json -o src/api/schema.ts`. Rerun it after any schema change. Never hand-write response types.
4. **Shared files have one owner.**
   - `db/models.py` and migrations: **P1**. Others ask for a column and P1 adds it (fast turnaround, same hour).
   - `core/*`, `main.py` router registration, `frontend/src/api/client.ts`, theme, router, `frontend/src/components/` (shared components): **P1**.
   - `docs/DESIGN.md`: **P1**. Every screen follows it; propose changes in a PR that edits it.
   - Each person adds their own hooks in `frontend/src/api/<module>.ts`.
5. **Branches and PRs.** `p1/<topic>`, `p2/<topic>`, `p3/<topic>`. Small PRs into `main`. Each PR is reviewed by one other person (P1→P2, P2→P3, P3→P1). `pytest -q`, `ruff check .`, `npm run lint` and `npm run typecheck` pass before merge.
6. **No cross-package imports except section 5.** If you need something from another person's module, it goes through a function listed in section 5 (or you add one there first).

---

## 3. Shared conventions for every route

- Prefix: `/api`. JSON in and out unless marked *multipart* or *PDF*.
- Auth: `Authorization: Bearer <jwt>` on every route except `POST /auth/login`, `POST /tipline` and `GET /health`. The **Roles** column below is enforced with a FastAPI dependency `require_role(...)` from `core/security.py`.
- Roles: `setter`, `moderator`, `translator`, `printer`, `controller`, `official`, `investigator`, `admin` (shown as **HQ** in the UI).
- Times: ISO 8601 UTC strings (`"2026-12-05T06:30:00Z"`). The UI converts to IST.
- IDs: UUID strings internally. People are shown by `user_code` (`T-07`), packets by `packet_id` (`E-4471`), booklets by `booklet_id` (32-bit int).
- Errors: FastAPI default `{"detail": "..."}`, or `{"detail": {"rule": "...", "message": "..."}}` for rule violations. Codes: `400` bad input, `401` no token, `403` wrong role or `DEMO_MODE` off, `404` not found, `409` rule blocked.
- Every status the UI shows comes with a text label (`status` + `status_label`), so colour is never the only signal.
- Every write route appends a ledger event (section 6) in the same transaction. `get_db` gives one transaction per request; services never commit.
- Long-running work (leak processing) returns `202` and the client **polls** the GET route (we use polling everywhere, no WebSockets).

---

## 4. HTTP route contracts

Shapes are written as compact JSON-like sketches. `?` marks optional fields. `[...]` means a list of the shape shown.

### 4.1 Platform (P1)

| Method & path | Roles | Input | Output |
|---|---|---|---|
| `GET /health` | none | | `{ok: true, db: true, witness: true, demo_mode: bool, password_required: bool}` |
| `POST /auth/login` | none | `{role, user_code?, password?}` (no `user_code`: first user with that role; `password` required when `DEPLOY_ENV=hosted`, see section 11) | `{access_token, token_type: "bearer", user: User}`, or `401` on a wrong password, `429` after 5 failures per minute per IP |
| `GET /users` | any | `?role` | `[User]` |
| `GET /users/{code}` | any | | `User` |
| `GET /demo/clock` | any | | `{now, offset_minutes, demo_mode}` |
| `POST /demo/clock` | admin | `{action: "advance"\|"set"\|"reset", minutes?, at?}` | `{now, offset_minutes, alerts_raised: [Alert]}` (runs the alert engine immediately) |
| `GET /summary` | official, investigator, admin | | `{now, leak_clock: {first_seen_at?, first_lead_at?, rebuilt_at?, minutes?}, counts: {alerts_red, alerts_amber, packets_in_transit, packets_opened, leaks_today}, worst_exposure_pct?, latest_alerts: [Alert]}` |

`User = {id, code, display_name, role, subject?, active}`

### 4.2 Witness Ledger (P1)

| Method & path | Roles | Input | Output |
|---|---|---|---|
| `GET /ledger` | investigator, admin | `?from_seq&to_seq&type&object_id&limit=100&order=asc\|desc` | `{events: [LedgerEvent], next_seq?}` (`desc`: newest first; page back with `to_seq=next_seq`) |
| `GET /ledger/verify` | investigator, admin | | `{ok, checked, first_bad_seq?, reason?, checkpoints: {ok, total, last?: Checkpoint}}` |
| `POST /ledger/checkpoint` | admin | | `Checkpoint` (also sent to witness) |
| `GET /ledger/checkpoints` | investigator, admin | | `[Checkpoint]` |
| `GET /ledger/holds` | investigator, admin | | `[LegalHold]` newest first: `{id, object_type: packet\|scan\|alert\|leak_item\|cctv_window, object_id, reason, alert_id?, created_at}` |
| `POST /demo/tamper` | admin, `DEMO_MODE` only | `{seq, field: "payload"\|"actor_id"\|"at", value}` | `{ok, seq, note: "row edited directly; run verify"}` |

`LedgerEvent = {seq, at, actor_code, type, object_type, object_id, payload, prev_hash, hash, signature}`
`Checkpoint = {id, from_seq, to_seq, merkle_root, signature, sent_to_witness_at?, witness_ack?}`

**Witness service** (separate app, port 8100, P1):
- `POST /checkpoints`: input `{from_seq, to_seq, merkle_root, signature, public_key}`, output `{id, received_at}`
- `GET /checkpoints`: output `[{id, from_seq, to_seq, merkle_root, signature, received_at}]`

### 4.3 SealChain (P1)

| Method & path | Roles | Input | Output |
|---|---|---|---|
| `POST /packets/generate` | admin, printer | `{paper_id, envelopes_per_container?: 5}` | `{packets: [{packet_id, type, parent_id?, centre_id}], labels_pdf_url}` |
| `GET /packets/labels.pdf` | admin, printer | `?paper_id` | PDF of QR labels |
| `GET /packets/status` | official, investigator, admin | | `{now, packets: [PacketStatus]}` (HQ map polls this every 1–2 s) |
| `GET /packets/{packet_id}` | official, investigator, admin | | `PacketStatus + {scans: [Scan], handlers: [Handler]}` |
| `POST /scans` | official, controller, printer | *multipart*: `qr_payload, lat, lng, accuracy_m, device_time, device_id, photo?, queued_offline?: bool` | `{scan_id, packet_id?, sig_valid, checkpoint_name?, late_sync, alerts_raised: [Alert]}` |
| `GET /scans` | official, investigator, admin | `?limit=50` | `[Scan + {packet_id}]` newest first (HQ map scan list) |
| `GET /scans/{id}/photo` | official, investigator, admin | | seal photo (image only, never served as HTML) |
| `GET /alerts` | official, investigator, admin | `?since&severity&packet_id&open_only` | `[Alert]` (polled every 1–2 s) |
| `POST /alerts/{id}/ack` | official, admin | `{note?}` | `Alert` |

```
PacketStatus = {packet_id, type: "envelope"|"container", parent_id?, centre_id, centre_name,
                status: "at_press"|"in_transit"|"at_centre"|"opened"|"alert", status_label,
                last_scan?: {lat, lng, at, checkpoint_name, user_code},
                next_checkpoint?: {name, window_start, window_end},
                route: [{seq, name, lat, lng, radius_m, window_start, window_end, kind: "handoff"|"open", required_scanners, done}]}
Scan    = {id, checkpoint_name?, user_code, device_id, lat, lng, accuracy_m, device_time, server_time, sig_valid, late_sync, photo_url?}
Handler = {user_code, role, first_scan_at, last_scan_at, checkpoint_names: [str]}
Alert   = {id, kind: "missed_scan"|"opening_not_scanned"|"opened_early"|"wrong_place"|"duplicate_qr"|"single_official"|"invalid_signature"|"rough_sheet_mismatch"|"leak_match",
           severity: "amber"|"red", severity_label, packet_id?, user_code?, leak_id?, message, created_at, acknowledged_by?}
```

`Alert` is shared: P2 raises `rough_sheet_mismatch` and P3 raises `leak_match` through `seals.alerts.raise_alert(...)` (section 5).

### 4.4 ExposureGuard (P2)

| Method & path | Roles | Input | Output |
|---|---|---|---|
| `POST /assignments` | admin | `{user_code, stage: "set"\|"moderate"\|"translate"\|"print", subject, block_id, window_start, window_end}` | `201 {assignment: Assignment, projected_exposure_pct}` or `409 {detail: {rule: "exposure_cap"\|"role_separation"\|"window_overlap", message, projected_exposure_pct?}}` |
| `GET /assignments` | admin, investigator | `?user_code` | `[Assignment]` |
| `POST /sessions/start` | insider roles | `{device_label, room_id}` | `{session_id, token}` |
| `POST /access` | insider roles | `{session_id, question_id, action: "view"\|"edit"\|"approve"\|"translate"\|"export_attempt", dwell_ms?}` | `{allowed, event_id, reason?}` |
| `GET /exposure/matrix` | investigator, admin | `?paper_id` | `{seen: {user_code: [question_id]}, paper_share?: {user_code: pct}}` |
| `GET /exposure/graph` | investigator, admin | `?user_code` | `{nodes: [{id, type: "person"\|"question"\|"session"\|"device"\|"room", label}], edges: [{source, target, type}]}` (Cytoscape-ready) |
| `POST /rough-sheets/issue` | admin, official | `{user_code, count}` | `{serials: [str]}` |
| `POST /rough-sheets/return` | admin, official | `{user_code, serials: [str]}` | `{returned: int, missing: [str], alert?: Alert}` |
| `GET /behaviour/scores` | investigator, admin | | `[{user_code, score_0_1, features: {dwell_ratio, off_hours_share, new_devices, out_of_scope, export_attempts}}]` |

`Assignment = {id, user_code, stage, subject, block_id, window_start, window_end, status}`

### 4.5 Risk Compiler and Phoenix (P2)

| Method & path | Roles | Input | Output |
|---|---|---|---|
| `POST /papers/compile` | admin | `{exam_id, n_questions: 45, blueprint: {subject: {min, max}}, difficulty: {min, max}, cap_pct?: 20, exclusions?: [question_id], time_limit_s?: 10}` | `{paper: Paper, per_user: [{user_code, exposure_pct}], baselines: {random: {worst_exposure_pct}, normal: {worst_exposure_pct}}, solve_ms}` |
| `GET /papers` | official, admin | `?exam_id` | `[Paper]` |
| `GET /papers/{id}` | official, admin | | `Paper + {questions: [{question_id, subject, topic, difficulty, marks}]}` |
| `POST /papers/{id}/approve` | official | `{decision: "approve"\|"reject", note?}` | `{paper: Paper, approvals: [{approver_code, decision, at}], approvals_needed: 2}` (status flips to `signed` at 2) |
| `POST /phoenix/quarantine` | investigator, admin | `{question_ids: [id], include_family: true, reason, leak_id?}` | `{quarantined: [question_id], families: [family_id]}` |
| `GET /phoenix/quarantine` | investigator, admin | | `[{question_id, family_id, reason, leak_id?, at}]` |
| `POST /phoenix/rebuild/{paper_id}` | admin | `{advisor_inputs?: {spread: "one_centre"\|"several_centres"\|"national", beneficiaries_identifiable: bool, days_to_admission: int}}` | `{new_paper: Paper, diff: {removed: [question_id], added: [question_id]}, blueprint_check: {ok, details: [{rule, ok, value}]}, advisor: Advisor}` |

```
Paper   = {id, exam_id, version, status: "draft"|"signed"|"revoked", status_label, question_ids: [id],
           worst_exposure_pct, worst_user_code, signed_hash?, created_at}
Advisor = {recommendation: "score_out"|"retest_centre"|"full_cancellation"|"postpone", recommendation_label,
           scores: {exposed_share, spread, source_position, beneficiaries, calendar_cost}, explanation}
```

### 4.6 PaperDNA (P2)

| Method & path | Roles | Input | Output |
|---|---|---|---|
| `POST /codebook/generate` | admin | `{seed: 42, min_hamming: 8, decoys_per_user: 2}` | `{users, positions, min_distance_achieved, decoys_assigned}` |
| `GET /copies/{user_code}` | that user, admin | | `{user_code, session_token, overlay_text, questions: [{question_id, number, text, options: [str]}]}` (never reveals which items are decoys or which variant this is) |
| `GET /copies/{user_code}.pdf` | admin | | PDF of the insider copy |
| `POST /booklets/generate/{paper_id}` | admin, printer | `{seed: 42}` | `{count, sets: ["A","B","C","D"], pdf_url, sample_booklet_ids: [int]}` |
| `GET /booklets/{booklet_id}` | investigator, admin | | `Booklet` |
| `POST /booklets/verify-qr` | investigator, admin | `{qr_payload}` | `{valid, booklet_id?}` |

`Booklet = {booklet_id, paper_id, set_code, centre_id, centre_name, room, envelope_id, printed_at}`

### 4.7 LeakRadar and Attribution (P3)

| Method & path | Roles | Input | Output |
|---|---|---|---|
| `POST /leaks` | investigator, admin | *multipart*: `file?` (image/pdf) or `text?`, `source: "upload"`, `source_ref?` | `202 {leak_id, sha256, duplicate_of?, status: "processing"}` |
| `GET /leaks` | investigator, admin | `?limit=50` | `[LeakSummary]` |
| `GET /leaks/{id}` | investigator, admin | | `Leak` (client polls until `status` is `done` or `failed`) |
| `GET /leaks/{id}/attribution` | investigator, admin | | `Attribution` |

```
LeakSummary = {leak_id, source, source_ref?, first_seen_at, status, verdict?: {label, label_text}, matched_count}
Leak = LeakSummary + {sha256, phash, file_url?, ocr_text,
       decoded: {qr_valid?, booklet_id?, trustmark_payload?},
       booklet?: Booklet,
       matches: [{leak_q_index, leak_text, question_id, family_id, variant_index?, option_perm?, similarity, guessability, is_decoy_hit}],
       verdict: {label: "real"|"not_our_paper"|"inconclusive", label_text, reason}}
Attribution = {leak_id, status: "lead"|"inconclusive", status_label, tau_log10,
       notice: "Lead only. Acting on a person needs a second, independent piece of evidence.",
       ranked: [{rank, user_code, log10_lr, coverage, prior_mult, coalition_flag,
                 contributions: {variants_log10, option_order_log10, decoy_log10, prior_log10}}],
       booklet_chain?: {booklet: Booklet, envelope: PacketStatus, handlers: [Handler]}}
```

Status `lead` only when the top entry has `log10_lr ≥ tau_log10` and `coverage ≥ 0.8`; otherwise `inconclusive` with the top 3.

### 4.8 LeakWatch (P3)

| Method & path | Roles | Input | Output |
|---|---|---|---|
| `POST /watch/run` | admin | `{sources?: ["telegram","feed","tipline"]}` | `{fetched, new_items, leak_ids: [id], errors: [{source, message}]}` |
| `GET /watch/feed` | investigator, admin | `?since` | `[LeakSummary]` (polled every 5 s) |
| `GET /watch/status` | admin | | `{interval_minutes, exam_day_mode, last_run_at?, sources: [{name, ok, cursor?, last_error?}]}` |
| `POST /tipline` | none (public) | *multipart*: `file` (JPEG, PNG, PDF only; max `TIPLINE_MAX_MB`, default 10), `note?` (max 1,000 chars) | `{receipt_id, message: "Thank you. Your tip was received."}`, or `413` too large, `415` wrong type, `429` over `TIPLINE_RATE_PER_HOUR` per IP |

### 4.9 Red Team Lab and Evidence Desk (P3)

| Method & path | Roles | Input | Output |
|---|---|---|---|
| `GET /redteam/attacks` | investigator, admin | | `[{name, label, description, targets: ["insider_copy","booklet"]}]` |
| `POST /redteam/attack` | investigator, admin | `{attack, target: {kind: "insider_copy", user_code} \| {kind: "booklet", booklet_id}, seed: 1}` | `{artifact_url, preview_text?, leak_id, layers_survived: {variants, option_order, decoy, qr, trustmark, order_set}, attribution_held, top?: {user_code, log10_lr, status}}` |
| `POST /redteam/montecarlo` | investigator, admin | `{attack, n: 200, seed: 1}` | `{attack, n, top1_accuracy, false_lead_rate, inconclusive_rate, tau_log10, distributions: {planted_source: [log10_lr], others: [log10_lr]}}` |
| `POST /redteam/calibrate` | admin | `{n: 1000, target_false_lead_rate: 0.001, seed: 1}` | `{tau_log10, achieved_false_lead_rate}` |
| `GET /evidence/{leak_id}.pdf` | investigator | | PDF evidence pack (hash, matches, ranked leads + notice, ledger entries, verify result, s.63 template) |

The "edit the log" attack calls P1's `POST /demo/tamper`, then `GET /ledger/verify`.

---

## 5. Python cross-module contracts

These are the **only** functions one person's package calls in another's. Signatures are fixed at H2. All take a SQLAlchemy `Session` as `db`. Owners provide a working stub with this signature by H6.

### Provided by P1

```python
# app/core/clock.py
def now() -> datetime: ...                                   # demo-aware UTC time

# app/core/security.py
def require_role(*roles: str) -> Depends: ...                # usage: user: models.User = require_role("admin")
def current_user(...) -> User: ...
def encrypt_question(plaintext: bytes) -> tuple[bytes, bytes, bytes]: ...   # (ciphertext, nonce, wrapped_key)
def decrypt_question(ciphertext: bytes, nonce: bytes, wrapped_key: bytes) -> bytes: ...
def sign_qr(object_id: str) -> str: ...                      # base64url(id) + "." + base64url(hmac[:10])
def verify_qr(payload: str) -> str | None: ...               # returns id if valid, constant-time compare

# app/ledger/__init__.py
def append(db: Session, actor_id: UUID | None, type: str, object_type: str,
           object_id: str, payload: dict | None = None) -> models.LedgerEvent: ...  # caller's transaction
def events_for(db: Session, object_ids: list[str]) -> list[models.LedgerEvent]: ...
def verify(db: Session) -> schemas.VerifyResult: ...
def is_on_hold(db: Session, object_type: str, object_id: str) -> bool: ...   # check before deleting or expiring anything

# app/seals/alerts.py
def raise_alert(db: Session, kind: str, severity: str, message: str,
                packet_id: str | None = None, user_id: UUID | None = None,
                leak_id: UUID | None = None,
                dedupe_key: str | None = None) -> models.Alert: ...  # also writes ledger event seals.alert;
                                                                      # same dedupe_key -> existing alert returned
# app/seals/service.py
def handlers_for_packet(db: Session, packet_id: str) -> list[Handler]: ...
def packet_status(db: Session, packet_id: str) -> PacketStatus: ...
```

### Provided by P2

```python
# app/exposure/service.py
def exposure_sets(db: Session) -> dict[str, set[UUID]]: ...           # user_code -> question_ids seen
def behaviour_scores(db: Session) -> dict[str, float]: ...            # user_code -> 0..1
def worst_exposure_pct(db: Session, paper_id: UUID) -> float: ...     # for /summary

# app/dna/codebook.py
def codebook(db: Session) -> dict[str, dict[UUID, tuple[int, list[int]]]]: ...
    # user_code -> {question_id: (variant_index, option_perm)}
def variants_for(db: Session, question_id: UUID) -> list[VariantContent]: ...  # k = len(...); dna/schemas.py
def decoy_owner(db: Session, question_id: UUID) -> str | None: ...      # user_code or None

# app/dna/copies.py
def render_copy(db: Session, user_code: str, fmt: Literal["text", "png", "pdf"]) -> bytes | str: ...
# app/dna/booklets.py
def lookup_booklet(db: Session, booklet_id: int) -> Booklet | None: ...
def render_booklet_page(db: Session, booklet_id: int, page: int = 1) -> bytes: ...  # PNG

# app/dna/bank.py
def match_corpus(db: Session) -> list[MatchTarget]: ...      # MatchTarget in dna/schemas.py
    # every real question, every variant and every decoy as plain text:
    # {question_id, family_id, variant_index, text, options, numbers, is_decoy}

# app/phoenix/service.py
def quarantine(db: Session, question_ids: list[UUID], reason: str, leak_id: UUID | None) -> list[UUID]: ...
```

### Provided by P3

```python
# app/radar/service.py
def process_leak(db: Session, leak_id: UUID) -> Leak: ...      # used by LeakWatch and Red Team
def ingest(db: Session, source: str, data: bytes | str, source_ref: str | None) -> UUID: ...

# app/attribution/service.py
def attribute(db: Session, leak_id: UUID) -> Attribution: ...

# app/radar/service.py (for /summary)
def leak_clock(db: Session) -> dict: ...                       # first_seen_at, first_lead_at
```

### Shared Pydantic models

Shared response models live in `app/core/schemas.py` (**done**): `User`, `Alert`, `Booklet`, `PacketStatus` (+ `RouteStop`, `LastScan`, `NextCheckpoint`), `Scan`, `Handler`, `Paper`, `LedgerEvent`, `Checkpoint`, `VerifyResult`, `RuleViolation`, plus the label maps (`SEVERITY_LABELS`, `PACKET_STATUS_LABELS`, `PAPER_STATUS_LABELS`) and `UtcDatetime` (serialises as `2026-12-05T06:30:00Z`). Module-only models stay in each module's `schemas.py`.

Every function in this section already exists with its final signature. P1's are implemented; P2's and P3's are stubs that raise `NotImplementedError("STUB(P2): ...")`, with their return models already defined (`dna/schemas.py`, `radar/schemas.py`, `attribution/schemas.py`). Owners replace the bodies, never the signatures. Callers that can run without a module (like `/summary`) treat `NotImplementedError` as "not available yet".

---

## 6. Ledger event catalogue

Every write emits exactly one of these (more may be added; tell the team). `object_type` in brackets.

| Owner | Event types |
|---|---|
| P1 | `auth.login` [user], `platform.seed` [cast], `ledger.legal_hold` [alert], `demo.clock` [clock], `demo.tamper` [ledger_event], `ledger.checkpoint` [checkpoint], `seals.packet_create` [packet], `seals.scan` [packet], `seals.alert` [alert], `seals.alert_ack` [alert] |
| P2 | `exposure.assign` [assignment], `exposure.assign_blocked` [assignment], `exposure.session_start` [session], `exposure.access` [question], `exposure.rough_issue` [rough_sheet], `exposure.rough_return` [rough_sheet], `compiler.compile` [paper], `compiler.approve` [paper], `compiler.sign` [paper], `compiler.revoke` [paper], `dna.codebook` [codebook], `dna.booklets` [paper], `phoenix.quarantine` [question], `phoenix.rebuild` [paper] |
| P3 | `radar.ingest` [leak_item], `radar.match` [leak_item], `radar.verdict` [leak_item], `attribution.rank` [leak_item], `watch.run` [watch], `watch.tip` [leak_item], `redteam.attack` [leak_item], `redteam.montecarlo` [redteam], `redteam.calibrate` [redteam], `evidence.export` [leak_item] |

Payloads hold IDs and numbers, never question text or names.

---

## 7. Per-person task lists

### P1: Platform & Custody

**Foundation (H0–6, others depend on this, do it first)**
- [x] Repo skeleton from CLAUDE.md layout; `backend/pyproject.toml` with `[dev]`, `[forensics]`, `[ocr-paddle]`, `[watch]`, `[watermark]` extras
- [x] `data/cast.json`: the shared synthetic users and sites, loaded by `python -m app.cli seed`; P2's generator reads it
- [x] Contract stubs for every P2/P3 function in section 5, with their return models
- [x] `frontend/` Vite + TS + Tailwind with palette, fonts, shared components and 3D wrapper (DESIGN.md)
- [x] `docker-compose.yml` (db, backend, witness; frontend joins with the shell PR), `.env.example`, `python -m app.cli keys --write`
- [x] `core/config.py`, `core/clock.py`, `core/security.py` (JWT, roles, AES-GCM, HMAC QR, Ed25519)
- [x] `db/models.py` with **all** tables from guide section 7 + first Alembic migration
- [x] `core/schemas.py` with the shared models in section 5
- [x] `ledger.append` working (hash chain + signature) so everyone can call it from day one
- [x] `main.py`: register every router (stub routers created for P2/P3 so their files exist), start APScheduler
- [x] Frontend shell: router, layout, role switcher login, `src/api/client.ts` (JWT header, base URL), `npm run gen:api`
- [x] `/health`, `/auth/login`, `/users`, `/demo/clock`

**Witness Ledger**
- [x] `ledger/verify`, Merkle root, checkpoint job every `CHECKPOINT_MINUTES`, send to witness
- [x] `witness/` service with its own SQLite file
- [x] `POST /demo/tamper` guarded by `DEMO_MODE`
- [x] Ledger Explorer screen: timeline, filters, verify button ("Chain verified" / "Broken at seq N"), tamper button, checkpoints and witness
- [x] Tests: edited row fails verify; checkpoint mismatch detected

**SealChain**
- [x] Packets + containers, route plans, QR label PDF (`scripts/print_labels.py`)
- [x] `POST /scans` with HMAC check, geofence, late sync; runs the alert engine immediately
- [x] Alert engine with all 7 rules + 30 s safety-net job; `raise_alert` for other modules
- [x] `/scan` mobile page: html5-qrcode, geolocation, photo, localStorage offline queue, "N scans waiting" indicator
- [x] SealChain HQ map: Leaflet markers with text labels, route lines, alert feed, demo-clock slider (polls every 1–2 s)
- [x] Command Centre (HQ): `/summary`, Leak Clock, alert list, counts, live 3D custody view
- [x] Tests: each alert type fires on a crafted scenario
- [x] `scripts/demo_reset.sh` (also clears the demo witness), `scripts/run_local.ps1` / `.sh` (one-command local run on SQLite), `scripts/scan.py` (real API scan from a laptop)
- [ ] cloudflared tunnel tested on a real phone (setup done: Vite allows tunnel hosts, `scripts/tunnel.ps1`; needs a real phone on the team laptop)

**Deployment (H24–30, see section 11)**
- [x] `DEPLOY_ENV` switch: per-role demo passwords, login rate limit, demo endpoints locked down (`core/ratelimit.py` is reusable for the tipline)
- [x] `docker-compose.prod.yml` with Caddy (HTTPS), one backend worker, named volumes for Postgres and `storage/` (+ models, nightly backup); `deploy/Caddyfile`, `frontend/Dockerfile.prod`, `docs/DEPLOY.md`
- [x] Witness as a separate service with its own storage: `witness/docker-compose.yml` (own Caddy, pinned backend key via `python -m app.cli pubkey`)
- [x] `VITE_API_URL` in the frontend, CORS allow-list in the backend
- [ ] Hosted smoke test: login, scan from a phone over the real URL, alert appears, verify passes after redeploy (passed locally through the production Caddyfile in hosted mode, 14/14; the real-URL run needs a VM and domain)

### P2: Paper & DNA

**Data (H0–8, P3 needs the bank early)**
- [ ] `data/generate.py --seed 42`: 300 questions in families, ~120 numeric variants marked "expert sign-off required", 24 decoys, 14 days of access logs for the insiders in `data/cast.json` (T-07 planted pattern), 900 booklets mapped onto P1's envelopes (booklet 7731 in E-4471, set C, room 4). The physical chain itself (packets, routes, pre-recorded scans) is P1's, in `seals/generator.py`
- [ ] `data/public_corpus/`: ~80 generic NCERT-style questions written by us
- [ ] `python -m app.cli seed` loads everything (questions encrypted via `encrypt_question`)
- [ ] Hand P3 `match_corpus()` working by **H8**

**ExposureGuard**
- [ ] Assignment rules: role separation, exposure cap (worst case before the paper exists), window checks; `409` with the rule name
- [ ] Sessions, access logging, exposure matrix, NetworkX graph export
- [ ] Rough-sheet issue/return with mismatch → `raise_alert`
- [ ] IsolationForest behaviour score (fallback: simple z-score if time is short)
- [ ] Screens: Question Workspace (assigned block, overlay, rough-sheet panel), Exposure Graph (Cytoscape, click person to highlight)
- [ ] Tests: cap blocks the 4th Chemistry block for T-07; role separation holds

**Risk Compiler**
- [ ] CP-SAT model in `compiler/model.py` + random and normal baselines
- [ ] Compile, approve (two officials), sign, revoke
- [ ] Screen: blueprint form, Compile button, Recharts bar chart (ours vs random vs normal), approve buttons with approval count
- [ ] Tests: constraints hold, cap met, solves 300-question bank in under 10 s

**PaperDNA**
- [ ] Codebook with min Hamming distance; decoy assignment
- [ ] Insider copy screen view + PDF; `render_copy` for the Red Team
- [ ] Booklets: QR (via `sign_qr`), set order A–D, PDF; `lookup_booklet`, `render_booklet_page`
- [ ] (Nice to have) TrustMark on booklet pages
- [ ] Tests: codewords meet min distance; booklet QR round-trips

**Phoenix**
- [ ] Quarantine with families; rebuild via compiler; diff; blueprint check; two approvals; revoke old version
- [ ] Rule-based cancellation advisor
- [ ] Screen: quarantined list, old/new diff, blueprint check, approvals, advisor card
- [ ] Tests: quarantined items never reappear; postpone when no fair rebuild exists

### P3: Forensics & Watch

**LeakRadar (start on fixtures until P2's `match_corpus` lands at H8)**
- [ ] Intake: store file + SHA-256 + perceptual hash, duplicate detection, `202` + background processing
- [ ] OpenCV preprocessing, QR decode via P1's `verify_qr`, PaddleOCR with Tesseract fallback
- [ ] Question splitter, embeddings (cache corpus vectors on startup), rapidfuzz confirmation
- [ ] Variant detection (numbers + option order), guessability vs public corpus, verdict
- [ ] Forensic Lab screen: upload, OCR text, matches table (variant, guessability, decoy flag), decoded booklet, verdict chip with text
- [ ] Tests: a known leak matches the right questions; a guess paper gets "not our paper"

**Attribution**
- [ ] `attribution/lr.py` per guide section 8.3, coverage, coalition flag, capped prior from `behaviour_scores`
- [ ] Booklet path: `lookup_booklet` → `packet_status` + `handlers_for_packet`
- [ ] Ranked leads panel in the Forensic Lab with per-layer contributions and the **notice text always visible**; "Send to Phoenix" button → `POST /phoenix/quarantine`
- [ ] Tests: T-07 ranks first on a clean leak; generic leak is inconclusive

**Red Team Lab**
- [ ] Attacks (registry): phone photo, screenshot, retype, handwrite from memory, paraphrase (rule set), mix two copies, answer key only, dilute, edit the log (via `/demo/tamper`). Minimum 5 for must-have.
- [ ] Monte Carlo runner + τ calibration (target false-lead rate under 0.1%); write τ to `.env` as `ATTRIBUTION_TAU_LOG10`
- [ ] Screen: attack buttons, before/after preview, layers-survived checklist, Recharts results (label: "from our synthetic Red Team runs")

**LeakWatch**
- [ ] Sources: `feed.py` (data/feed JSON + images), `telegram.py` (Telethon, our channel only), `tipline.py`
- [ ] Scheduler interval (60 min, 5 min in exam-day mode), dedupe, `process_leak`, `raise_alert(kind="leak_match")`
- [ ] `data/feed/`: ~20 posts (2 real leaks, 1 fake guess paper, noise), images made from P2's renderers
- [ ] LeakWatch feed screen (polls every 5 s), public tipline page
- [ ] Tipline limits: file type check by content (not just extension), size cap, per-IP rate limit

**Evidence Desk**
- [ ] Evidence pack PDF (ReportLab) with hash, matches, ranked leads + notice, `events_for(...)` ledger rows, verify result, s.63 Part A/B template, "template, not legal advice" line

---

## 8. Timeline and integration checkpoints

Hours from start. **Bold** rows are whole-team integration checkpoints (15 minutes, everyone on `main`).

| Hours | P1 | P2 | P3 |
|---|---|---|---|
| H0–2 | **All three: read this file, agree contracts, freeze signatures** | | |
| H2–6 | Skeleton, Docker, models + migration, security, `ledger.append`, login, app shell | Data generator v1 (bank + users), stub routers | Stub routers with fixture JSON, OCR + embedding spike on sample images |
| **H6** | **Checkpoint 1: `docker compose up` works for all; every route returns stub JSON; `gen:api` types shared** | | |
| H6–12 | Ledger verify + witness, packets, QR labels, `/scans` | Seed loader, ExposureGuard rules, compiler v1, `match_corpus()` by H8 | Intake, preprocessing, matching v1 on real bank, verdict |
| **H12** | **Checkpoint 2: seeded DB on every laptop; compile a real paper; match a clean leak to real questions** | | |
| H12–18 | Alert engine, HQ map, `/scan` page, Ledger Explorer | Codebook, insider copies, booklets, compiler screen, approvals | Variant detection, attribution v1, Forensic Lab screen |
| H18–24 | Command Centre, phone test via tunnel, offline queue | Phoenix + advisor, Exposure Graph, Question Workspace | LeakWatch (feed + Telegram + tipline), Red Team attacks |
| **H24** | **Checkpoint 3: Story A (T-07 handwritten leak → lead → Phoenix rebuild) and Story B (E-4471 opened early → booklet photo → booklet 7731 → envelope) run end to end** | | |
| H24–30 | `demo_reset.sh`, polish, error states, **hosted deployment** (section 11) | Polish, TrustMark if time, seed the hosted DB | Monte Carlo + τ calibration, Evidence PDF, tipline limits |
| H30 | **Feature freeze. Only bug fixes after this.** | | |
| H30+ | **Three full rehearsals, record backup video** | | |

If someone falls behind, the **nice-to-haves** (TrustMark, typography shifts, IsolationForest, Hindi OCR, advisor polish, tipline) are dropped first, never the contracts.

---

## 9. Demo script ownership

From guide section 14. The owner prepares the data, practises the step and drives it on stage.

| Step | What | Owner |
|---|---|---|
| 1 | HQ Command Centre | P1 |
| 2 | ExposureGuard blocks T-07's fourth Chemistry block | P2 |
| 3 | Risk Compiler vs random selection | P2 |
| 4 | Two insider copies side by side | P2 |
| 5 | Red Team "handwrite" → Forensic Lab → "lead, needs second evidence" | P3 |
| 6 | Phoenix rebuild, two approvals, advisor | P2 |
| 7 | SealChain live scan + fast-forward → E-4471 red alert | P1 |
| 8 | Telegram booklet photo → booklet 7731 → envelope E-4471 | P3 |
| 9 | Edit a ledger row → verify fails | P1 |
| 10 | Guess paper → "not our paper", close on the Leak Clock | P3 |

---

## 10. Definition of done (per module)

A module is done when:
- every route in section 4 for it returns real data with the agreed shape
- every write emits its ledger event from section 6
- its tests from CLAUDE.md pass, plus `ruff` and the TypeScript checks
- its screens show text labels on every status, mark illustrative numbers, and (for attribution) show the notice
- it runs from a fresh `bash scripts/demo_reset.sh`
- it works on the hosted deployment as well as on localhost

---

## 11. Deployment

Everything above works unchanged on a hosted server. This section lists what is **different** when PaperTrail runs on the public internet instead of a laptop. Owner: **P1**, with help from P2 (seeding) and P3 (model downloads, tipline).

### 11.1 Where to run it

| Piece | Where | Why |
|---|---|---|
| Backend + Postgres + frontend | One VM with **at least 4 GB RAM** (2 vCPU), running `docker compose -f docker-compose.prod.yml up -d` | sentence-transformers and PaddleOCR need about 2–4 GB. Free tiers with 512 MB will not run them. If RAM is short, set `OCR_ENGINE=tesseract`. |
| Witness | A **separate** host or service with its own storage (a second small VM, or a free-tier app with a persistent disk) | If the witness shares the backend's server and database, it is not an outside auditor. |
| HTTPS | **Caddy** in front of the frontend and backend (automatic Let's Encrypt certificates) | The phone `/scan` page needs HTTPS for camera and GPS. No cloudflared tunnel needed once hosted. |

The frontend is built (`npm run build`) and served as static files by Caddy. Caddy routes `/api/*` to the backend, so frontend and API share one origin and CORS stays simple.

### 11.2 Security changes (must do before sharing the URL)

1. **Passwords on login.** With `DEPLOY_ENV=hosted`, `POST /auth/login` requires `password`, checked against `DEMO_PASSWORDS` (one per role, set in the host's environment, shared only with the team and judges). Rate-limit to 5 failures per minute per IP. On `DEPLOY_ENV=local` the password is not required, so development stays quick.
2. **Demo endpoints.** `POST /demo/tamper` and `POST /demo/clock` stay admin-only and work only when `DEMO_MODE=true`. For a public link left running after the event, set `DEMO_MODE=false`.
3. **Tipline limits.** File type checked by content, size cap, note length cap and a per-IP rate limit (section 4.8).
4. **Uploads are never executed or served raw from the API origin as HTML.** Serve stored files with `Content-Disposition: attachment` or a fixed image/PDF content type.
5. **Secrets** live only in the host's environment settings, never in the repo or the image.
6. **Telethon session**: copy the `.secrets/` session file to the server once, mounted as a read-only volume. It is not baked into the Docker image.

### 11.3 Infrastructure changes

- **One backend worker.** APScheduler runs inside the API process; several uvicorn workers would run every job several times. Run `uvicorn app.main:app --workers 1` (enough for demo traffic). If we ever need more workers, move the jobs to a separate `scheduler` container and set `RUN_SCHEDULER=false` on the API.
- **Persistent volumes.**
  - `pgdata` for Postgres
  - `storage/` for leak files, seal photos, generated PDFs and booklet images (all file paths in the code go through `settings.STORAGE_DIR`)
  - `models/` for the downloaded sentence-transformers and PaddleOCR weights, so restarts do not re-download them
- **Keep the ledger key stable.** `LEDGER_ED25519_PRIVATE_B64` must stay the same across redeploys, or the existing chain and checkpoints can no longer be verified.
- **Frontend API URL.** `src/api/client.ts` reads `import.meta.env.VITE_API_URL` (default `/api`). Backend CORS allows only `CORS_ORIGINS`.
- **Polling is unchanged.** Requests take tens of milliseconds instead of a few, which is not noticeable at 1–2 s intervals.
- **Map tiles.** OpenStreetMap's public tiles are fine for demo traffic. Keep the attribution line on the map.
- **Backups.** Nightly `pg_dump` to the `storage/backups/` volume. For the hackathon, `scripts/demo_reset.sh` against the hosted DB is the recovery plan.

### 11.4 Extra environment variables

```
DEPLOY_ENV=local                # local | hosted
DEMO_PASSWORDS=                 # hosted only: role:password pairs, e.g. admin:...,official:...,investigator:...
CORS_ORIGINS=http://localhost:5173
STORAGE_DIR=./storage
MODELS_DIR=./models
OCR_ENGINE=paddle               # paddle | tesseract
RUN_SCHEDULER=true
TIPLINE_MAX_MB=10
TIPLINE_RATE_PER_HOUR=10
VITE_API_URL=/api               # frontend build-time
```

P1 adds these to `.env.example` and `core/config.py` at H2, so the code reads them from the start even though they only matter once hosted. **Done** in the foundation PR (`settings.hosted`, `settings.demo_passwords`).

### 11.5 Deploy checklist

- [ ] VM up with Docker; DNS name pointing at it; Caddy issuing a certificate
- [ ] Witness deployed separately; `WITNESS_URL` points at it
- [ ] Host environment has every secret, `DEPLOY_ENV=hosted` and `DEMO_PASSWORDS`
- [ ] `docker compose -f docker-compose.prod.yml up -d`, then `alembic upgrade head` and `python -m app.cli seed` in the backend container
- [ ] Log in as each role with its password; a wrong password is rejected
- [ ] Phone opens `https://<domain>/scan`, scans a printed label, alert shows on the HQ map within 2 s
- [ ] Post to our test Telegram channel; LeakWatch picks it up
- [ ] Redeploy once, then `GET /ledger/verify` still passes and earlier uploads are still there
- [ ] Tipline rejects a 50 MB file and a `.exe`

---

## 12. Changes since the first draft

Made in the P1 foundation PR, so everyone builds on the same baseline. All are reflected above and in the guide.

**Database (guide section 7).** Added tables:
- `sites` (press, warehouse, centres, HQ), because `PacketStatus` and `Booklet` need `centre_id` / `centre_name`
- `exams`, so `papers.exam_id` points at something
- `quarantines`, behind `GET /phoenix/quarantine`
- `tips` for tipline receipts, `watch_sources` for LeakWatch cursors and health
- `redteam_runs` for stored results, `app_state` for the demo-clock offset

Added columns:
- `questions.code` and `questions.wrapped_key`
- `variants` content is now **encrypted** like questions (`ciphertext`, `nonce`, `wrapped_key`, `sign_off_required`) instead of plaintext `text` / `options_json` / `numbers_json`
- `alerts.leak_id`, `alerts.dedupe_key`, `alerts.acknowledged_at`, `alerts.ack_note`
- `leak_items.status`, `error`, `duplicate_of`, `decoded`, `booklet_id`, `verdict`, `verdict_reason`, `text_input`
- `attributions.contributions`, `attributions.coalition_flag`, `created_at`
- `scans.qr_payload`, `scans.queued_offline`; `papers.worst_user_id`, `papers.parent_paper_id`
- `checkpoints.witness_ack`, `checkpoints.created_at`; `access_events.allowed`, `access_events.reason`

**Contracts.** `ledger.append` uses the PLAN signature (CLAUDE.md updated to match). `raise_alert` gained an optional `dedupe_key`. `variants_for` returns `VariantContent`.

**Conventions.** One transaction per request through `get_db` (no `with db.begin()` in routes). `require_role(...)` is used as a parameter default. Ledger event `platform.seed` added.

**Cast.** Translators are T-01, T-02 and T-07 (3 people; T-07 is the planted source in the synthetic data). Officials O-01..O-04, controllers CT-01..CT-02, investigator I-01, HQ admin HQ-01. Containers are `C-01..C-06`, envelopes `E-xxxx`, centres `C212`, `C214`, `C219`.

**Design.** New palette, bento layout, responsive rules, Michroma / DM Sans / JetBrains Mono, three.js hero scenes: all in `docs/DESIGN.md`.

**Frontend shell (P1, second foundation commit).** How P2 and P3 add their screens:
- Every screen is listed once in `frontend/src/routes.tsx` (path, nav group, roles, owner). The nav, the role guard and the home redirect come from that list. Each P2/P3 screen already has a placeholder in `src/pages/<Screen>/index.tsx` showing what goes in each tile: replace its body, keep the file.
- Hooks go in `src/api/<module>.ts` and use `apiFetch` and the generated `Schemas` types (`npm run gen:api` after backend changes). ESLint blocks `fetch` outside `src/api/`.
- 3D: add a scene to `src/scenes/registry.ts` (DESIGN.md section 6, "Building a scene").
- Contract additions: `GET /health` returns `password_required`; `GET /ledger` accepts `order=asc|desc`.

**SealChain backend (P1).** Physical-chain data moved from P2 to P1 (`seals/generator.py`, loaded by `python -m app.cli seed`): 6 containers `C-01..C-06` (2 per centre), 30 envelopes `E-4467..E-4496` (E-4471 is in C-01 for centre C212), five-step route timed from the exam start, and pre-recorded scans for the journey so far. A container scan covers its envelopes for the first three checkpoints; opening needs two officials within 10 minutes. New routes: `GET /scans`, `GET /scans/{id}/photo`.

**Design pass (P1).** Four bento templates (`hub`, `atlas`, `ledger`, `poster`; DESIGN.md section 2), status shown with CSS shape marks instead of stock icons, no event names or "synthetic data" labels in the UI (DESIGN.md section 9). Each P2/P3 placeholder already uses its template. Test photos of seal labels: `data/test_images/make_seal_photos.py` (regenerate per environment: the QR is signed with that environment's key).

**Finishing P1.** Legal hold (guide module 4): every red alert marks its packet, the scans of it and its container, the alert, a linked leak item and the CCTV window at that place (one hour either side) as "do not delete" (`legal_holds` table, migration 0002, `GET /ledger/holds`, `ledger.is_on_hold(...)` for other modules, shown in Ledger Explorer). CI: `.github/workflows/ci.yml` runs the backend checks on SQLite and PostgreSQL plus migration drift, and the frontend lint, types, tests and build. Deployment files and `docs/DEPLOY.md` added; Vite accepts tunnel hosts (it refused them before, which would have broken the phone demo).

