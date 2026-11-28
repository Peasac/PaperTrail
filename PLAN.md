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
| Also owns | Local run scripts, `.env.example`, auth, demo clock, DB models + migrations, CI checks, `scripts/`, `data/cast.json`, the **physical-chain data** (packets, routes, pre-recorded scans: `seals/generator.py`), `docs/DESIGN.md` and the shared frontend components | `data/generate.py`, seeds, `python -m app.cli seed`, public corpus | `data/feed/`, our test Telegram channel, Monte Carlo + τ calibration |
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
- Roles: `setter`, `translator`, `printer`, `controller` (shown as **Driver**), `official`, `investigator`, `admin` (shown as **HQ** in the UI). `moderator` still exists in the schema but the demo cast has none (section 12, Physics demo cast).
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
| `POST /scans` | official, controller, printer | *multipart*: `qr_payload, lat, lng, accuracy_m, device_time, device_id, photo?, queued_offline?: bool` | `{scan_id, packet_id?, sig_valid, checkpoint_name?, late_sync, device_time_trusted, alerts_raised: [Alert]}` |
| `GET /scans` | official, investigator, admin | `?limit=50` | `[Scan + {packet_id}]` newest first (HQ map scan list) |
| `GET /scans/{id}/photo` | official, investigator, admin | | seal photo (image only, never served as HTML) |
| `GET /alerts` | official, investigator, admin | `?since&severity&packet_id&open_only` | `[Alert]` (polled every 1–2 s) |
| `POST /alerts/{id}/ack` | official, admin | `{note?}` | `Alert` |
| `GET /press/envelopes` | printer, admin, investigator | | `[{envelope_id, status, planned, packed, sealed}]` unsealed first |
| `GET /press/envelopes/{id}` | printer, admin, investigator | | `{envelope_id, status, planned, packed, sealed, packed_at?, missing: [int], recent: [PackScanRow]}` |
| `POST /press/envelopes/{id}/pack` | printer, admin | `{qr_payload}` | `{scan: PackScanRow, message, packed, planned}`; result `packed`, `wrong_envelope`, `duplicate`, `bad_qr` or `not_planned` (every scan recorded) |
| `POST /press/envelopes/{id}/demo-scan` | printer, admin | `{kind: "next"|"other"|"again"|"forged"|"rest"}` | `PackOut` (DEMO_MODE only) |
| `POST /press/envelopes/{id}/seal` | printer, admin | | station; 409 until every planned booklet is packed |
| `POST /press/reserve` | printer, admin | | a reserve envelope of 30 booklets for the story centre, at the press |
| `GET /trips` | official, investigator, admin, controller | `?active_only` | `[TripOut]` with trail (drivers see their own) |
| `POST /trips/pings` | controller | `{fixes: [{lat, lng, accuracy_m, at?}], packet_ids?}` | `{trips: [packet_id], alerts_raised: [Alert]}` |

```
PacketStatus = {packet_id, type: "envelope"|"container", parent_id?, centre_id, centre_name,
                status: "at_press"|"in_transit"|"at_centre"|"opened"|"alert", status_label,
                last_scan?: {lat, lng, at, checkpoint_name, user_code},
                next_checkpoint?: {name, window_start, window_end},
                route: [{seq, name, lat, lng, radius_m, window_start, window_end, kind: "handoff"|"open", required_scanners, done}]}
Scan    = {id, checkpoint_name?, user_code, device_id, lat, lng, accuracy_m, device_time, server_time, scanned_at, device_time_trusted, sig_valid, late_sync, photo_url?}
          # server_time = received at. scanned_at = when the scan happened: server time for live scans; for
          # offline-queued scans device_time + the demo offset, if not after receipt (2 min drift allowed) and at
          # most 12 h before it, else server time with device_time_trusted = false. Every SealChain rule, the
          # route matching, the scan order and the map use scanned_at (migration 0006).
Handler = {user_code, role, first_scan_at, last_scan_at, checkpoint_names: [str]}
Alert   = {id, kind: "missed_scan"|"opening_not_scanned"|"opened_early"|"wrong_place"|"duplicate_qr"|"single_official"|"invalid_signature"|"rough_sheet_mismatch"|"leak_match"|"unpacked_dispatch"|"vehicle_stopped"|"off_route"|"tracking_lost",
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
| P1 | `auth.login` [user], `platform.seed` [cast], `ledger.legal_hold` [alert], `demo.clock` [clock], `demo.tamper` [ledger_event], `ledger.checkpoint` [checkpoint], `seals.packet_create` [packet], `seals.scan` [packet], `seals.alert` [alert], `seals.alert_ack` [alert], `handoff.send` [handoff], `handoff.receive` [handoff], `handoff.return` [handoff], `seals.reserve` [packet], `seals.pack` [packet], `seals.seal` [packet], `seals.trip_start` [packet], `seals.trip_end` [packet], `seals.track` [packet] |
| P2 | `exposure.assign` [assignment], `exposure.assign_blocked` [assignment], `exposure.session_start` [session], `exposure.access` [question], `exposure.rough_issue` [rough_sheet], `exposure.rough_return` [rough_sheet], `compiler.compile` [paper], `compiler.approve` [paper], `compiler.sign` [paper], `compiler.revoke` [paper], `dna.codebook` [codebook], `dna.booklets` [paper], `phoenix.quarantine` [question], `phoenix.rebuild` [paper], `dna.signoff` [variant], `dna.translate` [question], `privacy.reveal_request` [name_reveal], `privacy.reveal_decide` [name_reveal], `privacy.reveal_granted` [name_reveal], `privacy.reveal_view` [name_reveal] |
| P3 | `radar.ingest` [leak_item], `radar.match` [leak_item], `radar.verdict` [leak_item], `attribution.rank` [leak_item], `watch.run` [watch], `watch.tip` [leak_item], `redteam.attack` [leak_item], `redteam.montecarlo` [redteam], `redteam.calibrate` [redteam], `redteam.results` [redteam], `evidence.export` [leak_item] |

Payloads hold IDs and numbers, never question text or names.

---

## 7. Per-person task lists

### P1: Platform & Custody

**Foundation (H0–6, others depend on this, do it first)**
- [x] Repo skeleton from CLAUDE.md layout; `backend/pyproject.toml` with `[dev]`, `[forensics]`, `[ocr-paddle]`, `[watch]`, `[watermark]` extras
- [x] `data/cast.json`: the shared synthetic users and sites, loaded by `python -m app.cli seed`; P2's generator reads it
- [x] Contract stubs for every P2/P3 function in section 5, with their return models
- [x] `frontend/` Vite + TS + Tailwind with palette, fonts, shared components and 3D wrapper (DESIGN.md)
- [x] Local run scripts (`scripts/run_local.ps1` / `.sh`), `.env.example`, `python -m app.cli keys --write`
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
- [ ] cloudflared tunnel tested on a real phone (setup done: Vite allows tunnel hosts, `scripts/tunnel.ps1`; step-by-step Android guide in `docs/PHONE_SCANNER.md`; the offline queue and sync were checked in an emulated mobile browser, which found and fixed a bug that sent queued scans more than once; still needs a real phone on the team laptop)

**Running it (section 11)**
- [x] Local only: `scripts/run_local.ps1` / `.sh`, `scripts/demo_reset.sh`, `scripts/tunnel.ps1`; Docker and server deployment dropped
- [x] `DEPLOY_ENV` switch kept: per-role passwords, login rate limit (`core/ratelimit.py`)
- [x] CI on GitHub (`.github/workflows/ci.yml`)

### P2: Paper & DNA

**Data (H0–8, P3 needs the bank early)**
- [x] `data/generate.py --seed 42`: 300 questions in families, ~120 numeric variants marked "expert sign-off required", 24 decoys, 14 days of access logs for the insiders in `data/cast.json` (T-07 planted pattern), 900 booklets mapped onto P1's envelopes (booklet 7731 in E-4471, set C, room 4). The physical chain itself (packets, routes, pre-recorded scans) is P1's, in `seals/generator.py`
- [x] `data/public_corpus/`: ~80 generic NCERT-style questions written by us
- [x] `python -m app.cli seed` loads everything (questions encrypted via `encrypt_question`)
- [x] Hand P3 `match_corpus()` working by **H8**

**ExposureGuard**
- [x] Assignment rules: role separation, exposure cap (worst case before the paper exists), window checks; `409` with the rule name
- [x] Sessions, access logging, exposure matrix, NetworkX graph export
- [x] Rough-sheet issue/return with mismatch → `raise_alert`
- [x] IsolationForest behaviour score (fallback: simple z-score if time is short)
- [x] Screens: Question Workspace (assigned block, overlay, rough-sheet panel), Exposure Graph (Cytoscape, click person to highlight)
- [x] Tests: cap blocks the 4th Chemistry block for T-07; role separation holds

**Risk Compiler**
- [x] CP-SAT model in `compiler/model.py` + random and normal baselines
- [x] Compile, approve (two officials), sign, revoke
- [x] Screen: blueprint form, Compile button, Recharts bar chart (ours vs random vs normal), approve buttons with approval count
- [x] Tests: constraints hold, cap met, solves 300-question bank in under 10 s

**PaperDNA**
- [x] Codebook with min Hamming distance; decoy assignment
- [x] Insider copy screen view + PDF; `render_copy` for the Red Team
- [x] Booklets: QR (via `sign_qr`), set order A–D, PDF; `lookup_booklet`, `render_booklet_page`
- [ ] (Nice to have) TrustMark on booklet pages
- [x] Tests: codewords meet min distance; booklet QR round-trips

**Phoenix**
- [x] Quarantine with families; rebuild via compiler; diff; blueprint check; two approvals; revoke old version
- [x] Rule-based cancellation advisor
- [x] Screen: quarantined list, old/new diff, blueprint check, approvals, advisor card
- [x] Tests: quarantined items never reappear; postpone when no fair rebuild exists

### P3: Forensics & Watch

**LeakRadar (start on fixtures until P2's `match_corpus` lands at H8)**
- [x] Intake: store file + SHA-256 + perceptual hash, duplicate detection, `202` + background processing
- [x] OpenCV preprocessing, QR decode via P1's `verify_qr`, PaddleOCR with Tesseract fallback
- [x] Question splitter, embeddings (cache corpus vectors on startup), rapidfuzz confirmation
- [x] Variant detection (numbers + option order), guessability vs public corpus, verdict
- [x] Forensic Lab screen: upload, OCR text, matches table (variant, guessability, decoy flag), decoded booklet, verdict chip with text
- [x] Tests: a known leak matches the right questions; a guess paper gets "not our paper"

**Attribution**
- [x] `attribution/lr.py` per guide section 8.3, coverage, coalition flag, capped prior from `behaviour_scores`
- [x] Booklet path: `lookup_booklet` → `packet_status` + `handlers_for_packet`
- [x] Ranked leads panel in the Forensic Lab with per-layer contributions and the **notice text always visible**; "Send to Phoenix" button → `POST /phoenix/quarantine`
- [x] Tests: T-07 ranks first on a clean leak; generic leak is inconclusive

**Red Team Lab**
- [x] Attacks (registry): phone photo, screenshot, retype, handwrite from memory, paraphrase (rule set), mix two copies, answer key only, dilute, edit the log (via `/demo/tamper`). Minimum 5 for must-have.
- [x] Monte Carlo runner + τ calibration (target false-lead rate under 0.1%); write τ to `.env` as `ATTRIBUTION_TAU_LOG10`
- [x] Screen: attack buttons, before/after preview, layers-survived checklist, Recharts results (label: "from our synthetic Red Team runs")

**LeakWatch**
- [x] Sources: `feed.py` (data/feed JSON + images), `telegram.py` (Telethon, our channel only), `tipline.py` (Telegram needs the team's API id, hash and a one-time session file; not exercised in CI)
- [x] Scheduler interval (60 min, 5 min in exam-day mode), dedupe, `process_leak`, `raise_alert(kind="leak_match")`
- [x] `data/feed/`: ~20 posts (2 real leaks, 1 fake guess paper, noise), images made from P2's renderers
- [x] LeakWatch feed screen (polls every 5 s), public tipline page
- [x] Tipline limits: file type check by content (not just extension), size cap, per-IP rate limit

**Evidence Desk**
- [x] Evidence pack PDF (ReportLab) with hash, matches, ranked leads + notice, `events_for(...)` ledger rows, verify result, s.63 Part A/B template, "template, not legal advice" line

---

## 8. Timeline and integration checkpoints

Hours from start. **Bold** rows are whole-team integration checkpoints (15 minutes, everyone on `main`).

| Hours | P1 | P2 | P3 |
|---|---|---|---|
| H0–2 | **All three: read this file, agree contracts, freeze signatures** | | |
| H2–6 | Skeleton, run scripts, models + migration, security, `ledger.append`, login, app shell | Data generator v1 (bank + users), stub routers | Stub routers with fixture JSON, OCR + embedding spike on sample images |
| **H6** | **Checkpoint 1: `scripts/run_local` works for all; every route returns stub JSON; `gen:api` types shared** | | |
| H6–12 | Ledger verify + witness, packets, QR labels, `/scans` | Seed loader, ExposureGuard rules, compiler v1, `match_corpus()` by H8 | Intake, preprocessing, matching v1 on real bank, verdict |
| **H12** | **Checkpoint 2: seeded DB on every laptop; compile a real paper; match a clean leak to real questions** | | |
| H12–18 | Alert engine, HQ map, `/scan` page, Ledger Explorer | Codebook, insider copies, booklets, compiler screen, approvals | Variant detection, attribution v1, Forensic Lab screen |
| H18–24 | Command Centre, phone test via tunnel, offline queue | Phoenix + advisor, Exposure Graph, Question Workspace | LeakWatch (feed + Telegram + tipline), Red Team attacks |
| **H24** | **Checkpoint 3: Story A (T-07 handwritten leak → lead → Phoenix rebuild) and Story B (E-4471 opened early → booklet photo → booklet 7731 → envelope) run end to end** | | |
| H24–30 | `demo_reset.sh`, polish, error states | Polish, TrustMark if time | Monte Carlo + τ calibration, Evidence PDF, tipline limits |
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
- it runs from `scripts/run_local.ps1 -Reset`

---

## 11. Running it (local only)

Decision (team lead): **no Docker and no server.** PaperTrail runs on one laptop:

- `scripts/run_local.ps1 -Reset` (Windows) or `scripts/run_local.sh --reset`: installs, makes fresh demo data, starts the witness (:8100), API (:8000) and UI (:5173).
- SQLite by default; PostgreSQL works too (set `DATABASE_URL`; CI tests both).
- Phones reach the scanner through `scripts/tunnel.ps1` (cloudflared quick tunnel, HTTPS for camera and GPS).
- `DEPLOY_ENV=hosted` still exists (role passwords and a login rate limit) for a laptop shared on a network, but nothing is deployed to a server.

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

**Finishing P1.** Legal hold (guide module 4): every red alert marks its packet, the scans of it and its container, the alert, a linked leak item and the CCTV window at that place (one hour either side) as "do not delete" (`legal_holds` table, migration 0002, `GET /ledger/holds`, `ledger.is_on_hold(...)` for other modules, shown in Ledger Explorer). CI: `.github/workflows/ci.yml` runs the backend checks on SQLite and PostgreSQL plus migration drift, and the frontend lint, types, tests and build. Vite accepts tunnel hosts (it refused them before, which would have broken the phone demo).

**Local only (team lead decision).** Docker, the production compose file, Caddy and the server deployment guide were removed. One person (P1) now builds P2 and P3 as well, in that order.

**P2 built (dataset, ExposureGuard, Risk Compiler, PaperDNA, Phoenix).**
- `data/generate.py --seed 42` (templates in `data/qbank.py`) writes `data/seeds/` (gitignored; the loader generates it on first use): 300 questions in 150 families, 148 with 2–3 numeric versions marked "expert sign-off required" (the versions of one question always differ), 24 decoys, 30 block assignments, 87 sessions, 647 access events, 40 rough sheets. `data/hindi.py` adds our own Hindi versions of everything in the translators' Chemistry and Biology blocks and their decoys (36 questions, 4 decoys); it runs after all random draws, so the English bank is unchanged. Plus `data/public_corpus/corpus.json` (80 generic questions) for guessability.
- Blocks hold 3 families (6 questions; 17 blocks per subject). Most of the bank was set in earlier cycles by people who are no longer insiders; today's insiders hold at most 3 blocks. The exposure cap's worst case is "every family they have seen ends up on the paper": T-07 is at 20.0%, and a 4th Chemistry block (CHE-B08) is refused at 26.7%. New column `questions.block_id` (migration 0003).
- Risk Compiler adds a syllabus rule to the guide's model: at least 30% of the paper must be questions written this cycle (old items may already circulate). Without it the bank has enough unseen families for a 0% paper. Default difficulty band 2.0–2.6 (the bank's mean is about 2.2). Baselines: "random" is the mean of 200 random papers meeting the same rules, "normal" takes the newest questions first. Seeded result: ours 8.9%, random 11.5%, newest-first 20.0%.
- `python -m app.cli seed` now also compiles paper v1, signs it with O-01 and O-02, builds the codebook (about 140 positions: only questions whose versions a moderator has signed off) and 900 booklets (7731 in E-4471, set C, room 4), raises the rough-sheet alert for T-07, and calibrates the attribution threshold.
- Signing a new version revokes the previous signed one (`compiler.revoke`). A refused assignment is kept with status `blocked` and an `exposure.assign_blocked` event (the route returns 409 without rolling back).
- Extra routes: `GET /blocks`, `GET /assignments/projection`, `GET /exposure/projections`, `GET /workspace`, `GET /rough-sheets`, `GET /copies/compare`, `GET /booklets/sample/{paper_id}.pdf`, `GET /booklets/{id}/page/{n}.png`. `PaperDetail` carries `approvals`, `per_user`, `baselines`, `new_share_pct`. Phoenix's advisor adds `replace` (exam not started and a fair rebuild exists) to the four recommendations, and officials can open `/phoenix` to approve.

**P3 built (LeakRadar, Attribution, LeakWatch, Red Team, Evidence).**
- Matching runs offline: a character n-gram TF-IDF model with numbers masked (the guide's sentence-transformer is used automatically when installed with its weights in `MODELS_DIR`; it cannot be downloaded from the workspace). Thresholds per engine live in `radar/match.py`. Near-ties are settled by the numbers, and a decoy hit must be specific (close wording, its own numbers, not generic), so a sibling question never counts as someone's decoy.
- OCR is Tesseract (`eng+hin`) unless PaddleOCR is installed. `opencv-python-headless`, `imagehash`, `rapidfuzz` and `pytesseract` moved into the core dependencies; CI installs `tesseract-ocr`.
- `Leak` adds `question_code` on matches, `error`, `leak_questions`, `engine`, `order_set`, and the summary adds `posted_at` / `post_text` for LeakWatch items. `first_seen_at` is when we saw an item (the Leak Clock); `posted_at` is when the source posted it.
- LeakWatch's simulated feed (`data/feed/posts.json`, 20 posts) follows the demo clock: the centre-212 booklet photo appears 38 minutes before the exam. Attachments are rendered from our own renderers. Telegram reads only `TELEGRAM_CHANNELS` and reports "not configured" without credentials.
- Red Team: 10 attacks (phone photo, screenshot, retype, handwrite from memory through OCR, paraphrase, Hindi copy, mix, answer key, dilute, edit the log). Monte Carlo runs in memory; image attacks are capped at 40 runs (OCR is slow). `python -m app.cli calibrate [--write]` recalibrates tau (stored in `app_state`, optionally written to `.env`). From our own Red Team runs: tau = 2.0, no innocent insider crossed it in 2,150 simulated cases.
- Extra routes: `GET /leaks/{id}/file`, `GET /redteam/runs`, `GET /redteam/defaults`, `GET /redteam/artifacts/{name}`. Public tipline page at `/tip`.

**Closing the gaps (after P1–P3).**
- Name reveal (guide module 1): screens show codes only. `POST /reveals` (investigator, admin; written reason), `POST /reveals/{id}/decide` (officials; the requester cannot approve, one rejection closes it, two approvals grant it), `GET /reveals`, `GET /reveals/{id}/identity` (logged as `privacy.reveal_view`). Identities are synthetic and encrypted at rest (`identities`, `name_reveals`; migration 0004). Shown on the Command Centre and next to each lead in the Forensic Lab.
- Expert sign-off: `GET /signoff`, `GET /signoff/counts`, `POST /signoff/{question_id}` (`approve` or `revise` with a note). Since the Physics cast, setters sign off the versions of questions they wrote (no moderators). The seed leaves one version per setter pending. Unsigned versions are not codebook positions and carry no weight in attribution until signed; "Rebuild codebook" picks up new sign-offs.
- Hindi: translators' Hindi versions are stored encrypted in `translations` (migration 0005) and written by the translator of the block (`dna.translate`). LeakRadar matches them as extra targets for the same question and version (the split understands `प्रश्न 1.`, `(क)` options and Devanagari digits); guessability is scored on the English version, since the public corpus is English. Leak matches carry `lang`. Translators see their Hindi version under each item. OCR uses Tesseract `eng+hin` (PaddleOCR's path is English only).
- Results (guide section 15): `GET /results`, `POST /results/run` (background, about a minute). Exposure, attribution per channel, false leads at the threshold, feed verdicts against each post's known answer, Phoenix rebuilds, ledger tamper detection, every SealChain alert type, booklet QR decoding, LeakWatch latency and the Leak Clock, all from our own runs. Screen at `/results`.
- PDF buttons: insider copies (admin compare view), sample booklets and "Print 900 booklets" on the Risk Compiler.
- Engines: `GET /engines` (investigator, admin, official) returns `{matching, ocr}`, each `{engine, label, detail}` in plain words ("Matching: local text model" or "Matching: multilingual embeddings"; "OCR: Tesseract (English + Hindi)"). `python -m app.cli models --check` prints the same; `--download` fetches the embedding model once into `MODELS_DIR` (needs internet and the `forensics` extra). `run_local` prints it at start, the Forensic Lab shows it, and each Results run records which engines produced it (`engines` in the result).
- Offline scans: see the `Scan` contract in section 4 (`scanned_at`, `device_time_trusted`).
- Typography fingerprint (booklets): every option line is indented 14 pt ± 0.75 pt by a keyed pattern of the booklet number (`dna/typography.py`, restarting on each page; layout is done twice so the pattern follows the page breaks). Candidates get identical words and order within a set. `radar/typography.py` reads it from a page image (left edge of each option line to a fraction of a pixel, slant removed, correlated with every booklet's code; a booklet is named only if it clearly beats all others). LeakRadar uses it when the QR is missing or cropped: `decoded.booklet_source` is `qr` or `typography`, `decoded.typography_booklet_id` is what it read, and the verdict says the typography matched. Red Team layers add `typography`; TrustMark shows "not installed in this build". Results measure it (`typography`: clean, screenshot, phone photo, QR cut off, wrong IDs). From our runs: clean 100%, screenshot 100%, QR cut off 100%, phone photo 75% (15 of 20), wrong booklet 0.
- Results' ledger measure reports `already_broken_at` when the live chain was already broken by the tamper demo, and tests on the intact rows before it.

**Physics demo cast (Nov 29).** At the team lead's request the data was cut to demo scale and one subject.
- Cast: setters S-01..S-10 (two blocks each), Hindi translators T-01, T-02, T-05, T-07 sharing all 20 blocks, approvers O-01/O-02, centre officials O-03/O-04, printers P-01/P-02, drivers CT-01/CT-02, investigator I-01, HQ-01. No moderators: setters sign off their own versions. Exam: "National Entrance Test 2026: Physics".
- Bank: 57 families (every Physics question type in `data/qbank.py`) x 2 questions = 114, 274 numeric versions, 32 decoys (never a repeat of a bank question), 20 blocks (17 of 3 families, 3 of 2). `data/hindi.py` now holds a Hindi twin of each Physics question type; every question and translator decoy has a Hindi version, rendered from the same numbers.
- `EXPOSURE_CAP_PCT=35` (four translators each see about a quarter of the bank; `run_local` lifts an old 20 in an existing `.env`; `/health` reports the cap). T-07 is at 31.1%; one more block (PHY-B01) is refused at 37.8%. Compiler blueprint: 45 Physics questions, at most 3 per topic. Seeded result: ours 26.7%, random 29.1%, newest-first 33.3%. Calibration: tau 2.0, 0 of 2,950 innocent samples above it.
- Approvers judge by numbers: `PaperDetail.card` = `{checks: [{key, label, ok, value}], all_ok, cap_pct, approvers, question_text_shown: false, content}` (length, topic balance, difficulty band, one per family, no quarantined questions, worst exposure; `content` says the paper is sealed per question, or when the print job opened it). Only `PAPER_APPROVERS` (default O-01,O-02) may approve, and not while a check fails. Booklet print and sample PDFs are admin/printer only.
- Handoff receipts (migration 0007, `app/handoff`): setter -> translator -> approver per block. The sender records a SHA-256 over the block's ciphertexts (questions and versions, plus Hindi on the second step); the addressee confirms it, or the receipt is refused and returned if the block changed. `GET /handoffs`, `POST /handoffs/send`, `POST /handoffs/{id}/receive`. The compile pool takes only blocks an approver has received. Seed: all handed on except PHY-B20, waiting for O-02. Screen `/handoffs`.
- Press packing (migration 0008, `seals/packing.py`): routes above; alert `unpacked_dispatch` when an envelope is scanned on its route without a seal. Seed: all 30 envelopes packed and sealed an hour before their first scan. Screen `/press`.
- Driver tracking (migration 0009, `seals/tracking.py`): a trip opens when a driver scans a packet out towards another site and closes at its next scan. Alerts `vehicle_stopped` (amber, 200 m for 15 min away from the destination, one per stop), `off_route` (red, 2.5 km from the straight line between the checkpoints), `tracking_lost` (amber, a reporting phone silent 10 min). HQ map shows trails and van markers; the scanner has a trip mode for drivers; `scripts/drive.py` simulates normal, stop, detour and dark drives with the demo clock. Seed: four finished trails; C-04 and C-06 on the road, not yet reporting. Results add five crafted drives per check and five normal drives (false alarms).
- Results' Phoenix trials never leak more questions than the pool has spare families (`max_leak`).
- Demo script: 13 steps in `docs/PRESENT_NOW.md` (adds the receipt, the approval card, packing and the driver).
