# PaperTrail: Project Guide

**Every paper leaves a trail.**

Datanyx 2026 · EdTech · Problem ED-03 (PS ID 1603): Tamper-Evident Question Paper Management System with Forensic Traceability

This is the single document every teammate should read before writing code. It explains the problem, the idea, every module, how the pieces fit, the data, the algorithms, the demo, who builds what, and what we must never claim.

---

## Contents

1. The problem we are solving
2. Our idea in one page
3. Ground rules (read these twice)
4. System overview
5. The 10 modules, in detail
6. How a leak flows through the system
7. Data model
8. Algorithms, explained simply
9. Synthetic dataset
10. API surface
11. Frontend screens
12. Repository layout
13. Team split and timeline
14. Demo script
15. How we measure success
16. Honest limits
17. Glossary
18. Sources and evidence

---

## 1. The problem we are solving

### What the organisers asked for

Build a website or mobile app that works as a secure exam paper tracking system. It must:

- record activity across the paper's creation, access and distribution
- capture identity, location, device, timestamps and session activity
- give each paper or access session a unique, hidden digital fingerprint
- help authorities detect unauthorised access, trace the origin of leaked papers, and identify the people and places linked to a breach

### What actually goes wrong (from our team's research)

- **NEET-UG 2026** (exam 3 May, about 22.8 lakh registered) was cancelled on 12 May. NTA already had GPS-tracked trucks, watermarks, AI CCTV, biometrics and 5G jammers. According to the CBI chargesheet, three NTA subject experts carried questions out of the setting room by memory, on hidden slips of rough paper and by marking NCERT textbooks. The same teachers both set and translated questions. CCTV was kept for 20 to 25 days, but the case was registered 35 days after setting ended. 14 people are accused; the trial is pending.
- **NEET-UG 2024** (exam 5 May 2024): a trunk was allegedly opened at a school in Hazaribagh on exam morning; the paper was solved and sold. The CBI says 144 candidates paid. The Supreme Court let the exam stand on 23 July 2024.
- **Assam Class 11 board exams, March 2025**: some schools opened sealed Maths packets on 20 March, a day before the exam. All remaining papers (24 to 29 March) were cancelled and 15 private schools lost affiliation.
- **UGC-NET, June 2024**: cancelled on 19 June over a Telegram screenshot that the CBI later found was doctored. Fake leaks cancel exams too.
- In our team's coded sample of 31 verified leaks: 52% began in the physical chain (printing, transport, storage, centre), an insider took part in at least 74%, none was traced by a watermark or serial number, and statistics caught none of them first.
- One media tally finds 1 conviction in 148 leak cases (The Wire).

**The core insight:** leaks come from people who are allowed to touch the paper, not from outsiders breaking locks. Most existing projects guard the container (blockchain, encryption, time locks, CCTV). Nobody we found offers:

1. a fingerprint that survives retyping or memorisation
2. one custody record from setter to exam hall
3. a tested tool that turns a leak into a ranked list of leads

Those three gaps are PaperTrail's job.

---

## 2. Our idea in one page

Four rules:

1. **Cap.** Nobody sees enough of the final paper to be worth bribing.
2. **Mark.** Every insider copy and every printed booklet quietly names its holder.
3. **Record.** Every hand-off goes into a log nobody can secretly edit.
4. **Recover.** A leak triggers a rebuild of the paper, not a national cancellation.

Students always sit the same questions. Only insiders' copies (before the exam) and hidden booklet IDs (on exam day) differ. This keeps the exam fair.

Our headline metric is the **Leak Clock**: in 2026 it took 9 days from exam to cancellation. Our target is minutes from first sighting of a leak to a ranked list of likely sources and a rebuilt paper.

---

## 3. Ground rules (read these twice)

1. **Synthetic data only.** No real names, phone numbers, Aadhaar numbers or real exam questions anywhere in the repo. Our question bank is written by us in NCERT style, not copied.
2. **Never accuse.** The system outputs leads with odds, not verdicts. It says "inconclusive" when evidence is weak. Acting on a person always needs a second independent piece of evidence. Every screen and report must say this.
3. **No private chats.** LeakWatch reads public sources and voluntary tips only. In the demo we use a Telegram channel we own.
4. **Every state change writes a ledger event.** If it isn't in the Witness Ledger, it didn't happen.
5. **Keys live in environment variables**, never in code or Git.
6. **Say what is illustrative.** Any number on a slide or screen that is not measured from our own runs is labelled "illustrative".
7. **Fairness first.** Candidates never get different questions. Insider variants must be marked "expert sign-off required" in the UI.

---

## 4. System overview

Think of PaperTrail as a pipeline that follows the paper from the setter's desk to the exam hall, with a detective desk on the side.

```
 SETTING            ASSEMBLY           PRINTING         TRANSPORT & CENTRE       ONLINE
 ExposureGuard  ->  Risk Compiler  ->  Booklet IDs  ->  SealChain           ->  LeakWatch
 PaperDNA (insider variants, decoys)                                              |
                                                                                  v
                                          LeakRadar  ->  Attribution  ->  Phoenix + Evidence Desk
 ---------------------------------------------------------------------------------------------
 Witness Ledger (hash-chained log underneath everything)      Red Team Lab (attacks our own system)
```

**Backend:** one FastAPI service with one Python package per module, sharing a PostgreSQL database.

**Frontend:** one React app with role-based screens, plus a mobile-friendly `/scan` page for SealChain.

**Background jobs:** a scheduler runs the SealChain alert engine every 30 seconds and LeakWatch scans on an interval. The alert engine also runs immediately after every scan and every demo-clock change, so alerts never wait for the next tick.

**Live updates:** the frontend polls the API with TanStack Query (`refetchInterval` 1–2 seconds on the HQ map and alert feed). We deliberately do not use WebSockets or SSE: on localhost a poll takes milliseconds, so polling looks instant in the demo and has fewer things that can break.

---

## 5. The 10 modules, in detail

Each module lists its purpose, what it does, its inputs and outputs, and what "done" means for the hackathon.

### Module 1: ExposureGuard (who has seen what)

**Purpose:** stop any one insider from knowing too much, and keep an exact record of who has seen which question.

**What it does:**
- Stores every question as its own object, encrypted at rest (AES-GCM per question), not as one PDF.
- Assigns each insider one **stage** (set, moderate, translate, print), one **subject block** and a **time window**.
- **Role separation:** a person who set a question cannot translate or moderate it.
- **Exposure budget:** blocks any assignment that would let one person's exposed items exceed K% of the final paper (default K = 20). Before the final paper exists, this uses the worst case: every item they have seen gets selected.
- **Exposure Graph:** a graph of person → question → session → device → room. After a breach it shows exactly which questions are at risk.
- **Rough-sheet control:** rough sheets are serial-numbered, issued and returned. A count mismatch raises an alert.
- **Behaviour signals** for the Attribution prior: dwell time against peers in the same role, off-hours access, out-of-scope access attempts, a new device.

**Inputs:** user roles, assignments, access events.
**Outputs:** allow/deny decisions, the exposure matrix E (person × question), alerts, a behaviour score per person.

**Done means:**
- assignment API with rule checks
- an access log
- the exposure matrix
- a graph view
- rough-sheet issue/return with a mismatch alert
- a behaviour score

### Module 2: Risk Compiler (builds the paper so no insider knows much of it)

**Purpose:** pick the final questions so the most any one insider (or small group) has seen is as low as possible.

**What it does:** solves a constraint optimisation problem with Google OR-Tools CP-SAT (details in section 8). It must meet:
- syllabus counts per subject and topic
- difficulty band
- total marks
- at most one question per "family" (variants of the same idea)
- no quarantined questions

It minimises the worst insider exposure share.

**Outputs:** a signed paper version with:
- the chosen question IDs
- the worst-case insider exposure %
- a comparison against random selection and normal (difficulty-only) assembly

**Done means:**
- solver working on the 300-question bank in under 10 seconds
- an exposure comparison chart
- the paper version written to the ledger

### Module 3: PaperDNA (every copy names its holder)

**Purpose:** make a leaked copy point back to its source, even after photos, retyping or handwriting.

**Two kinds of marks:**

**A. Insider copies (before the exam):**
- **Content variants:** each "variant-able" question has 2 or 3 expert-approved versions of equal difficulty. Example: "A car covers 100 m in 20 s" against "120 m in 24 s".
- **Option order:** permuting answer options is another variant position.
- Each insider gets a unique combination of versions, their **codeword**. Think of a barcode made of question versions.
- **Decoys (ShadowBank):** each insider or workspace also sees 1 or 2 questions that will never enter a real paper. A decoy found outside is strong evidence.
- **Visible overlay:** name, time and session ID faintly across the screen view (deterrent).
- **Session DNA:** every view session gets a random token; the token → identity mapping is stored separately and never printed.

**B. Candidate booklets (exam day):**
- Every booklet gets a short **booklet ID**, like a vehicle number plate. On its own it means nothing; HQ looks it up to get the set, centre, room, envelope and print time.
- The same ID is hidden in several layers:
  - visible QR, signed with HMAC
  - invisible image watermark (TrustMark, 100-bit payload)
  - question and option order per set/centre
  - typography micro-shifts (stretch goal)
- Students' questions never change; only the ID layers vary.

**Done means:**
- the codebook generator
- per-insider copy rendering (screen view + PDF)
- decoys
- booklet PDF generation with QR + question-order set
- TrustMark as a nice-to-have

### Module 4: Witness Ledger (the flight recorder)

**Purpose:** a tamper-evident record of everything. Think of a notebook where every new page carries a stamp copied from the page before; edit any old page and the stamps stop matching.

**What it does:**
- Every event (create, view, approve, translate, assemble, print, seal scan, open, alert, leak match, approval) is stored with:
  - `prev_hash`
  - `hash = SHA-256(prev_hash + canonical JSON of the event)`
  - an Ed25519 signature from the server key
- **Checkpoints:** every 5 minutes (configurable), compute a Merkle root of the new events, sign it and send it to an **outside witness**. In the hackathon the witness is a separate small service or a separate database or file, standing in for an auditor, ministry or CBI.
- **Verify endpoint:** recomputes the whole chain and compares it with the checkpoints. Any edited row is caught.
- **Legal hold:** a red alert marks related records and CCTV references as "do not delete".

**Done means:**
- append-only events table
- hash chain plus signatures
- a checkpoint job
- a verify endpoint
- a tamper demo button (edits a row directly in the database, then verify fails)

### Module 5: LeakRadar (reads any leak in minutes)

**Purpose:** take any suspected leak and work out what it contains and which copy it came from.

**What it does:**
1. **Intake:** image, PDF or pasted text. Store the original file and its SHA-256 (evidence).
2. **Image pre-processing:** OpenCV deskew, crop, contrast. A perceptual hash checks for duplicates of earlier leaks.
3. **ID decoding:** try QR (OpenCV QRCodeDetector) and TrustMark on images.
4. **OCR:** PaddleOCR (English + Hindi) or Tesseract fallback.
5. **Split into questions** by numbering patterns.
6. **Match:** embed each leaked question with a multilingual sentence-transformer and compare against every real question, every variant and every decoy (cosine similarity). Confirm with fuzzy string and number matching.
7. **Identify the variant** of each matched question (which numbers, which option order).
8. **Guessability score:** compare each leaked question with a public corpus of NCERT-style and past-paper questions. If it is very close to something public, it is weak evidence.
9. **Real-or-fake verdict:**
   - "real": several strong, low-guessability matches, or any decoy hit
   - "not our paper": generic questions only
   - "inconclusive": everything else

**Done means:**
- the upload screen
- OCR on clean photos
- matching with scores
- variant detection for numeric and option-order variants
- the guessability score
- the verdict

### Module 6: Attribution Engine (ranked leads, never a verdict)

**Purpose:** combine all evidence into a ranked list with honest odds.

**What it does (details in section 8):**
- For each insider, compute a **likelihood ratio (LR)** from the content variants, option orders and decoys: how much more likely is this leak if it came from their copy than by chance?
- Check **coverage:** could this person even have seen all the leaked questions? If not, flag a possible coalition (several people).
- Add a **behaviour prior** from ExposureGuard, capped so it can only nudge the order (between ×0.5 and ×2), never decide.
- For booklet leaks, a decoded booklet ID maps straight to the envelope, centre and room. Then SealChain shows who handled that envelope.
- **Decision rule:** name a top lead only if log10(LR) ≥ τ, where τ is calibrated on simulated innocent cases so the false-accusation rate is under 1 in 1,000. Otherwise show "inconclusive" with the top 3.
- Show each layer's contribution, for example "variant matches: ×40; decoy: none; behaviour prior: ×1.3".

**Done means:**
- the per-insider LR
- the ranked list UI
- inconclusive handling
- the threshold calibrated by the Red Team Lab simulation

### Module 7: Phoenix (rebuild instead of cancel)

**Purpose:** when questions leak before the exam, swap them out instead of cancelling.

**What it does:**
- Quarantines the leaked questions and their whole family (all variants).
- Reruns the Risk Compiler with those excluded.
- Shows a side-by-side diff with the blueprint check.
- Requires **two officials' approvals** before issuing a new signed version and revoking the old one, all in the ledger.
- If no fair replacement exists, recommends postponement.
- **Cancellation-scope advisor:** scores five tests, drawn from the Supreme Court's 2024 reasoning:
  - share of questions exposed
  - how far the leak spread
  - where the source sat (a centre insider affects one centre; a setter affects every form)
  - whether beneficiaries can be identified
  - cost to the admission calendar

  It recommends one of: score out the affected items, re-test one centre or shift, or full cancellation.

**Done means:**
- quarantine, regenerate, diff, two approvals, new version
- the advisor as a simple rule-based scorer

### Module 8: Red Team Lab and Evidence Desk

**Red Team Lab:** like a car crash test; we attack our own system and publish what survived.

Attack buttons, each transforming one insider copy or booklet:

1. **Phone photo:** perspective warp, blur, brightness change, JPEG quality 60, resize to 1280 px on the long side (what WhatsApp does)
2. **Screenshot:** resize plus JPEG
3. **Retype:** text only, all formatting and image marks lost
4. **Handwrite from memory:** keep numbers, drop and reword about 20% of words, drop some questions, shuffle the order
5. **Paraphrase:** synonym and sentence rewrites (a small local rule set; a local LLM is optional)
6. **Two insiders mix copies:** take questions alternately from two codewords
7. **Answer key only:** question numbers plus answers
8. **Dilute:** hide the leaked questions among 300 generic ones
9. **Edit the log:** change one ledger row in the database

Each run shows which layers survived and whether attribution held. **Monte Carlo mode** runs each attack N times with random insiders and reports accuracy and false-accusation rate. These numbers go on our results slide.

**Evidence Desk:**
- one-click export of a PDF evidence pack:
  - leak file SHA-256
  - matched questions
  - ranked list with layer contributions
  - relevant ledger entries with their hashes
  - the verify result
  - a **Bharatiya Sakshya Adhiniyam section 63 certificate template** (Part A: hash values; Part B: left for an expert to sign)
- **Privacy:**
  - dashboards show codes (T-07), not names
  - revealing a name needs two approvals
  - a DPDP notice is shown at login
- This is a template, not legal advice; say so in the UI.

**Done means:** at least 5 attacks, a Monte Carlo runner with a results chart, and the evidence PDF.

### Module 9: SealChain (QR seals on envelopes and containers)

**Purpose:** track physical packets from press to exam hall and raise an alarm when a scan is missing, early, in the wrong place or duplicated. Think of airport baggage tags.

**What it does:**
- **Two levels:** envelopes and containers (trunks). An envelope has a `parent_id` pointing to its container. Scanning a container covers its children; at the centre each envelope is scanned again as it comes out.
- **QR payload:** `packet_id` plus an HMAC signature, so a forged or retyped QR fails. It is printed on a tamper-evident label across the seal (in the demo, plain printed labels).
- **Route plan per packet:** an ordered list of checkpoints. Each has a place (lat, lng, radius in metres), a time window and a required scanner count. Typical route:
  - leave press
  - arrive warehouse
  - leave warehouse
  - arrive centre
  - open at centre (two officials, 30 minutes before the exam)
- **Each scan records:**
  - scanner user and device ID
  - GPS position and accuracy
  - device time and server time
  - a photo of the seal
  - signature validity

  It writes to the ledger and appears on the HQ map within about 2 seconds (the map polls the API).
- **Alert engine** (runs right after each scan and each demo-clock change, plus every 30 seconds as a safety net):
  - **Missed scan:** a checkpoint window has passed with no scan. Amber.
  - **Opening not scanned:** the exam starts within X minutes and there is no opening scan. Red, "possible tampering".
  - **Opened early:** an opening scan before its window. Red.
  - **Wrong place:** scan distance from the checkpoint is greater than its radius plus GPS accuracy. Red.
  - **Duplicate QR:** the same packet scanned at two places too far apart for the time between them, or after it was opened. Red, "possible copied QR".
  - **One official:** fewer than the required distinct scanners at opening. Red.
  - **Invalid signature:** red.
- **Offline mode:** the scanner page queues scans locally and syncs later. Late syncs are flagged "late sync". Missed-scan alerts say "unverified, check now", not "tampered".

**Done means:**
- QR label PDF generation
- the `/scan` page working on a phone (camera + GPS)
- route plans
- the alert engine
- the HQ map with live packet status and an alert feed
- a fast-forward clock for the demo

### Module 10: LeakWatch (watching for the paper online)

**Purpose:** find leaks in public places early.

**What it does:**
- **Sources:**
  - **Telegram:** Telethon reads the public channels on our watchlist. In the demo, a test channel we own.
  - **Simulated feed:** a JSON file of about 20 posts mixing real leaks, a fake guess paper and noise. It stands in for YouTube, X and forums.
  - **Tipline:** a web form where anyone can upload a suspicious paper. In production this would also be a WhatsApp Business number.
- **Keywords** in English and Hindi, for example "NEET paper", "leak", "guess paper", "पेपर लीक".
- **Schedule:** hourly in the weeks before, every 5 minutes on exam day (configurable).
- **Pipeline per item:**
  - dedupe by SHA-256 and perceptual hash
  - send to LeakRadar
  - decode the booklet ID if present
  - create an alert on HQ, for example "Real match, 14 questions, Set C, centre 212, first seen 12:52 on channel X"
- **Ethics:** public content and voluntary tips only, platform terms followed, store only what is needed.

**Done means:**
- the Telethon source working on our own channel
- the simulated feed
- the tipline form
- the scheduler
- alerts on HQ

---

## 6. How a leak flows through the system

**Story A: setting-stage leak (the 2026 pattern)**
1. Translator T-07 sees their copy, with their codeword of variants and two decoys.
2. T-07 handwrites 12 questions from memory; a phone photo circulates.
3. LeakWatch (or a tip) brings the photo in, and LeakRadar finds:
   - 12 matches
   - 3 flagged as generic NCERT-style
   - 5 carrying T-07's variants
   - 1 decoy hit
4. Attribution ranks T-07 first with an LR. The ledger shows a rough-sheet mismatch and dwell time 4 times that of peers.
5. Status: "lead, needs second evidence".
6. Phoenix quarantines the 12 items and their families, rebuilds the paper and gets two approvals.
7. The advisor says "replace items, do not cancel".
8. The Evidence Desk exports the pack.

**Story B: centre leak (the 2024 and 2025 pattern)**
1. Envelope E-4471 arrives at centre 212 at 11:05 and is scanned.
2. At 12:40 it is opened by one official, 50 minutes before its window. SealChain raises a red alert.
3. At 12:52 a photo of a booklet page appears in our test Telegram channel. LeakWatch catches it.
4. LeakRadar decodes booklet ID 7731, which maps to envelope E-4471, set C, room 4.
5. HQ sees place, time and person, and the questions are swapped before the next shift.

---

## 7. Data model

Main tables (PostgreSQL, SQLAlchemy models in `backend/app/db/models.py`, which is the source of truth). `id` columns are UUIDs unless noted. All timestamps are UTC. Tables and columns marked `+` were added in the foundation PR (see PLAN.md section 12).

```
users            id, code (e.g. T-07), display_name (synthetic), role [setter|moderator|translator|printer|controller|official|investigator|admin], subject, active
sites +          id, code (PRESS-1, WH-1, C212, HQ-1), name (fictional), kind [press|warehouse|centre|hq], lat, lng
rooms            id, site_id +, name, lat, lng
devices          id, user_id, label, fingerprint_hash, registered_at
sessions         id, user_id, device_id, room_id, token (opaque), started_at, ended_at, ip_hash
exams +          id, code (DEMO-2026), name, starts_at
assignments      id, user_id, stage, subject, block_id, window_start, window_end, status
questions        id, code + (PHY-017), family_id, subject, topic, difficulty (1-5), marks, is_decoy, decoy_owner_user_id (nullable), ciphertext, nonce, wrapped_key +, created_by, created_at
variants         id, question_id, variant_index, ciphertext, nonce, wrapped_key, sign_off_required, approved_by, approved_at
                 -- content {text, options, answer, numbers} is encrypted like questions (no plaintext columns)
codebook         id, user_id, question_id, variant_index, option_perm      -- one row per insider per variant-able question
access_events    id, session_id, user_id, question_id, action [view|edit|approve|translate|export_attempt], allowed +, reason +, dwell_ms, at
rough_sheets     id, serial, issued_to, issued_at, returned_at
papers           id, exam_id, version, status [draft|signed|revoked], question_ids, worst_exposure_pct, worst_user_id +, parent_paper_id +, signed_hash, created_at
approvals        id, object_type, object_id, approver_id, decision, note +, at
quarantines +    id, question_id, family_id, reason, leak_id, by_user_id, at
booklets         id (booklet_id, 32-bit int), paper_id, set_code, centre_site_id, room, envelope_id, printed_at, qr_payload
packets          id (e.g. E-4471, C-01), type [envelope|container], parent_id, paper_id, centre_site_id, qr_payload, status [at_press|in_transit|at_centre|opened], created_at
route_checkpoints id, packet_id, seq, name, site_id +, lat, lng, radius_m, window_start, window_end, required_scanners, kind [handoff|open]
scans            id, packet_id, checkpoint_id, user_id, device_id, qr_payload +, lat, lng, accuracy_m, device_time, server_time, photo_path, sig_valid, late_sync, queued_offline +
alerts           id, kind, severity [amber|red], packet_id, user_id, leak_id +, message, dedupe_key +, created_at, acknowledged_by, acknowledged_at +, ack_note +
leak_items       id, source [telegram|feed|tipline|upload|redteam], source_ref, file_path, text_input +, sha256, phash, ocr_text, status + [processing|done|failed], error +, duplicate_of +, decoded +, booklet_id +, verdict +, verdict_reason +, first_seen_at
leak_matches     id, leak_item_id, leak_q_index +, leak_text +, question_id, variant_index (nullable), option_perm (nullable), similarity, guessability, is_decoy_hit
attributions     id, leak_item_id, user_id, log10_lr, coverage, prior_mult, contributions +, coalition_flag +, rank, status [lead|inconclusive], created_at +
tips +           id, receipt_id, leak_item_id, note, received_at
watch_sources +  name (PK), cursor, ok, last_run_at, last_error
redteam_runs +   id, kind [attack|montecarlo|calibrate], params, result, created_at
ledger_events    seq (bigint), at, actor_id, type, object_type, object_id, payload, prev_hash, hash, signature
checkpoints      id, from_seq, to_seq, merkle_root, signature, created_at +, sent_to_witness_at, witness_ack +
app_state +      key (PK), value              -- demo clock offset and similar
```

Rules:
- `ledger_events` is append-only: no UPDATE or DELETE in application code. The tamper demo does it directly in SQL on purpose.
- Every write through the API calls `ledger.append(...)` in the same database transaction.

---

## 8. Algorithms, explained simply

### 8.1 Risk Compiler (CP-SAT model)

Variables:
- `x_i ∈ {0,1}` for each eligible question i (1 = chosen)
- `T` = an integer, the worst exposure in marks

Constraints:
- `Σ x_i = N`: paper length (for example 45 in the demo, 180 at NEET scale)
- for each subject or topic s: `Σ_{i∈s} x_i` within its blueprint range
- difficulty band: `L ≤ Σ d_i x_i ≤ U` (integers)
- for each family f: `Σ_{i∈f} x_i ≤ 1`
- quarantined or decoy questions: `x_i = 0`
- for each insider a: `Σ_i w_i · E[a][i] · x_i ≤ T`, where E[a][i] = 1 if a has seen question i and w_i is its marks
- optional coalitions: for chosen pairs (a, b), use the union of their exposure

Objective: minimise `T`. Report the worst exposure as `T / Σ w_i x_i`.

Baselines to compare:
- random selection meeting the blueprint
- normal assembly (difficulty and syllabus only)

### 8.2 Codewords for insider variants

- Variant positions: the variant-able questions and option-order positions an insider sees.
- Generate a random codeword per insider. Reject and redraw any codeword that is closer than a minimum Hamming distance (for example 8 positions) to an existing one, so no two insiders' copies are near-identical.
- **Rule of thumb from our research:** about 26 two-version questions can single out one leaker among 50 insiders. Resisting two people mixing their copies needs far more positions, which is why we use several versions per question plus option order, and keep compartments small so any colluding group is small.
- Collusion-resistant Tardos codes are a stretch goal and a research extension. They are also patented in the US, so for a product we would check licensing.

### 8.3 Likelihood ratio for one insider

For each matched leak position q, where we could read which version appears:

- k_q = number of possible versions at that position
- ε = chance a true leaker's copy shows the wrong version anyway (memory slip or OCR error), default 0.05
- if the leak shows **insider a's version**: add `log10((1-ε) · k_q)`
- if it shows **a different version**: add `log10(ε · k_q / (k_q - 1))`

In plain words: a chance match happens 1 time in k_q, so each agreement multiplies the evidence by about k_q, and each disagreement divides it.

- **Decoy hit:** if the leak contains a decoy that only insider a saw, add a large fixed weight (for example +4), capped so one hit cannot carry everything.
- **Coverage:** the share of matched questions insider a actually had access to. If coverage is below 1, a alone cannot explain the leak; flag a possible coalition.
- **Guessability weight:** positions on questions with high guessability count less (multiply that position's log-LR by `1 - guessability`).
- **Behaviour prior:** `prior_mult = clip(0.5 + 1.5 · anomaly_score, 0.5, 2.0)`, added as `log10(prior_mult)`.
- **Decision:**
  - if the top insider's `log10_LR ≥ τ` and coverage ≥ 0.8, they become a "lead"
  - otherwise the result is "inconclusive" with the top 3
  - τ is set by Red Team Lab simulation so innocent insiders cross it fewer than 1 time in 1,000

### 8.4 Behaviour anomaly score

Features per person per day:
- sessions
- total dwell
- dwell per question relative to the median of others in the same role
- share of off-hours activity
- number of new devices
- out-of-scope access attempts
- export attempts

Model: scikit-learn `IsolationForest`, fitted on the synthetic normal population. Map its score to 0–1.

Remember the base-rate problem: with very few real leakers, most alerts are false. That is why this score is capped and never accuses on its own.

### 8.5 Matching and guessability

- **Embedding model:** `paraphrase-multilingual-MiniLM-L12-v2` (sentence-transformers; handles Hindi and English). Cosine similarity against all variants and decoys.
- **Candidate match:** similarity ≥ 0.80. Confirm with rapidfuzz `token_set_ratio` ≥ 70 or matching numbers.
- **Variant detection:** extract numbers with a regex and compare against each variant's `numbers_json`. Compare option order by matching option texts.
- **Guessability** = the highest similarity of the leaked question to anything in the public corpus (`data/public_corpus/`, written by us in NCERT style).
- **Verdict:**
  - "real" if (≥ 3 matches with similarity ≥ 0.85 and guessability ≤ 0.7) or any decoy hit
  - "not our paper" if no match with guessability ≤ 0.7
  - otherwise "inconclusive"

### 8.6 SealChain checks

- **Distance:** haversine distance between scan and checkpoint. Allowed: `radius_m + accuracy_m`.
- **Duplicate:** for two scans of the same packet, implied speed = distance / time. If it is above 120 km/h, or the second scan comes after an "open" scan, flag it.
- **QR:**
  - payload = `base64url(packet_id) + "." + base64url(HMAC_SHA256(QR_KEY, packet_id)[:10])`
  - verify with a constant-time compare

### 8.7 Ledger hashing

- canonical JSON: sorted keys, no spaces, UTF-8
- `hash_n = SHA256(hash_{n-1} || canonical_json(event_n))`
- signature: Ed25519 over `hash_n`
- checkpoint: a Merkle root over hashes `from_seq..to_seq`, signed and sent to the witness

---

## 9. Synthetic dataset

Generated by `data/generate.py`, with a fixed seed so runs are reproducible.

- **Question bank:** 300 questions, 100 each in Physics, Chemistry and Biology.
  - fields: topic, difficulty 1–5, marks 4
  - grouped into families
  - about 120 numeric questions get 2 or 3 parameter variants, written by us and marked "expert sign-off required"
  - every question allows option-order permutations
- **Decoys:** 2 per insider (24 total), never eligible for papers.
- **Insiders:** 12
  - 4 setters (S-01..S-04)
  - 3 moderators (M-01..M-03)
  - 3 translators (T-01, T-02 and T-07; T-07 is the planted source)
  - 2 printers (P-01, P-02)
  - plus officials O-01..O-04, controllers CT-01..CT-02, investigator I-01 and HQ admin HQ-01
  - users and sites come from `data/cast.json` so every module uses the same codes
- **Access logs:** 14 days of sessions with realistic patterns:
  - mostly daytime work
  - some honest night owls and device swaps (harmless noise)
  - T-07 with long dwell, out-of-scope attempts and a rough-sheet mismatch
- **Physical chain:**
  - 1 press, 1 warehouse, 3 centres (fictional names, coordinates in one city for a readable map)
  - 6 containers, 30 envelopes, 900 booklets
  - route plans with windows
  - pre-recorded scans for most packets, leaving E-4471 to be opened early live
- **Public corpus:** about 80 generic NCERT-style questions written by us, for guessability.
- **Social feed:** about 20 posts (JSON plus images): 2 real leaks (one booklet photo, one handwritten insider leak), 1 fake guess paper, the rest noise.

There is no public dataset of exam leaks or access logs, so we say clearly on slides that all results come from synthetic data.

---

## 10. API surface (FastAPI, prefix `/api`)

```
POST /auth/login                      demo login by role (JWT)
GET  /users, /users/{code}

# ExposureGuard
POST /assignments                     create assignment (rule-checked)
POST /access                          log a view/edit event
GET  /exposure/matrix                 E[person][question]
GET  /exposure/graph                  nodes + edges for the graph view
POST /rough-sheets/issue | /return
GET  /behaviour/scores

# Risk Compiler + Phoenix
POST /papers/compile                  body: blueprint, K, exclusions -> draft paper
GET  /papers/{id}
POST /papers/{id}/approve             two approvals -> signed
POST /phoenix/quarantine              question ids (+families)
POST /phoenix/rebuild/{paper_id}      -> new draft + diff + advisor result

# PaperDNA
POST /codebook/generate
GET  /copies/{user_code}              insider screen view (variants + overlay)
POST /booklets/generate/{paper_id}    -> PDFs with QR + set order (+ TrustMark)

# SealChain
POST /packets/generate                -> packets + QR label PDF
POST /scans                           from /scan page (QR payload, GPS, photo)
GET  /packets/status                  map data
GET  /alerts
POST /demo/clock                      fast-forward the demo clock

# LeakRadar + Attribution
POST /leaks                           upload image/pdf/text -> leak_item
GET  /leaks/{id}                      matches, verdict, decoded IDs
GET  /leaks/{id}/attribution          ranked list with layer contributions

# LeakWatch
POST /watch/run                       run all sources now
GET  /watch/feed
POST /tipline                         public upload form

# Ledger + Evidence
GET  /ledger?from=&to=
GET  /ledger/verify
POST /ledger/checkpoint
GET  /evidence/{leak_id}.pdf

# Red Team Lab
POST /redteam/attack                  body: attack, target copy -> transformed artefact + result
POST /redteam/montecarlo              body: attack, n -> metrics
```

---

## 11. Frontend screens

1. **Login / role switcher:** pick a demo role (setter, translator, official, investigator, HQ).
2. **Command Centre (HQ):**
   - live alerts
   - Leak Clock
   - counts
   - worst insider exposure
   - map thumbnail
3. **Question Workspace:** what one insider sees. Their assigned block only, with the variant view, overlay and rough-sheet panel.
4. **Exposure Graph:** a person–question graph. Click a person to highlight what they have seen.
5. **Risk Compiler:**
   - blueprint form
   - Compile button
   - exposure bar chart against the baselines
   - approve buttons
6. **SealChain HQ map:**
   - packets on a Leaflet map with status colours and text labels
   - route lines
   - alert feed
   - demo clock slider
7. **Scanner (`/scan`, mobile):** camera QR scan, GPS capture, seal photo, submit, offline queue indicator.
8. **LeakWatch feed:** incoming items with source, time and verdict badges.
9. **Forensic Lab:**
   - upload
   - OCR text
   - matched questions with variant and guessability
   - decoded booklet ID
   - ranked leads with layer contributions, the notice, and an "inconclusive" state
   - export evidence
10. **Phoenix:** quarantined items, old/new paper diff, blueprint check, approvals, advisor recommendation.
11. **Red Team Lab:** attack buttons, before/after preview, layers-survived checklist, Monte Carlo charts.
12. **Ledger Explorer:** event timeline, verify button, tamper demo, checkpoints.

**Design:** every screen follows [`DESIGN.md`](DESIGN.md): a bento grid of rounded tiles under a top navigation bar, responsive from phone to desktop, a calm three.js hero scene per screen, and the palette below. Headings in Michroma, body text in DM Sans, codes and hashes in JetBrains Mono. Status must never rely on colour alone; always add an icon and a text label.

- `#290907` ink
- `#57473A` umber
- `#6E8658` moss
- `#73A1B2` steel
- `#D0D5CE` mist
- `#EFE9E1` paper

---

## 12. Repository layout

```
papertrail/
  CLAUDE.md
  README.md
  docs/PAPERTRAIL_PROJECT_GUIDE.md      (this file)
  docs/DESIGN.md                    (design system)
  PLAN.md                           (3-person split and contracts)
  scripts/run_local.ps1 / .sh       (one command runs everything locally)
  .env.example
  backend/
    pyproject.toml
    app/
      main.py                       FastAPI app, routers, scheduler start
      cli.py                        keys, seed, checkpoint, verify
      core/                         config, security (JWT, HMAC, Ed25519, AES-GCM), clock (demo time), shared schemas
      platform/                     users, demo login, demo clock, summary
      db/                           SQLAlchemy models, session, alembic migrations
      ledger/                       append, verify, checkpoint, merkle
      exposure/                     ExposureGuard rules, matrix, graph, behaviour
      compiler/                     CP-SAT model, baselines
      dna/                          codebook, insider copies, decoys, booklets, qr, trustmark
      seals/                        packets, routes, scans, alert engine, geo
      radar/                        ocr, preprocessing, matching, variants, guessability, verdict
      attribution/                  LR, coverage, prior, threshold
      phoenix/                      quarantine, rebuild, advisor
      watch/                        sources (telegram, feed, tipline), scheduler jobs
      redteam/                      attacks, montecarlo
      evidence/                     PDF pack, s.63 template
      api/                          routers per module
    tests/
  witness/                          tiny separate FastAPI service that stores signed checkpoints
  frontend/
    package.json
    src/
      pages/                        one folder per screen above
      components/                   shared components (DESIGN.md section 7)
      scenes/                       three.js hero scenes (lazy-loaded)
      api/                          typed client + TanStack Query hooks (polling intervals set here)
      theme/                        palette, fonts
  data/
    cast.json                       shared synthetic users and sites
    generate.py                     synthetic dataset generator (seeded)
    public_corpus/                  NCERT-style generic questions (ours)
    feed/                           simulated social posts + images
    seeds/                          generated JSON/CSV loaded by `make seed`
  scripts/
    print_labels.py                 QR label sheet PDF
    demo_reset.sh
```

---

## 13. Team split and timeline

This assumes 4 people for 24 to 48 hours; adjust to your team.

- **Person 1: platform and ledger**
  - repo, local run scripts, database, auth, demo clock
  - Witness Ledger and witness service
  - synthetic data generator, seeding, Ledger Explorer backend
- **Person 2: optimisation and DNA**
  - ExposureGuard rules and matrix
  - Risk Compiler, codebook and variants, decoys, booklet PDFs, QR
  - Phoenix and the advisor
- **Person 3: forensics and data science**
  - LeakRadar (OCR, matching, variants, guessability, verdict)
  - Attribution (LR, prior, threshold)
  - behaviour model, Red Team Lab and Monte Carlo
  - LeakWatch pipeline
- **Person 4: frontend and demo**
  - all screens, HQ map, `/scan` page
  - evidence PDF styling, pitch deck, demo script rehearsal

Timeline (hours from start):
- **H0–2:** repo, run scripts, schema, palette, agree API contracts (this doc)
- **H2–10:** data generator, ledger, compiler v1, OCR + matching v1, app shell and map
- **H10–18:**
  - codebook and copies, booklets and QR
  - SealChain scans and alerts
  - attribution v1
  - Forensic Lab and Compiler screens
- **H18–24:** LeakWatch with our Telegram channel, Phoenix, Red Team attacks, scanner page on a real phone
- **H24–30:** Monte Carlo runs and threshold calibration, Evidence PDF, polish, error states
- **H30+:** full demo rehearsals (at least three), backup video recording, freeze

**Must have:**
- data generator
- ExposureGuard
- Risk Compiler
- insider variants + decoys
- booklet ID (QR + order)
- ledger with verify
- SealChain with alerts and map
- LeakRadar
- Attribution
- Phoenix
- LeakWatch on the test channel + feed
- Red Team Lab (5 attacks)

**Nice to have:**
- TrustMark invisible watermark
- typography shifts
- Isolation Forest prior
- Hindi OCR
- cancellation advisor
- evidence PDF polish
- tipline form

**Slides only:**
- HSM and secure enclaves
- device attestation
- CBT lab firewall
- scraping real platforms
- a real WhatsApp Business number
- tamper-evident label hardware
- biometrics

---

## 14. Demo script (6 minutes)

1. **(30 s)** HQ Command Centre: "This is an exam two hours out."
2. **(40 s)** ExposureGuard blocks a fourth Chemistry block for T-07: "it would take them to 31% of the paper."
3. **(40 s)** Risk Compiler: compile, show worst insider exposure against random selection.
4. **(30 s)** Two insider copies side by side: they look the same but carry different DNA.
5. **(60 s)** A judge picks a Red Team attack: T-07 "handwrites" 12 questions.
   - Upload to the Forensic Lab: matches, generic-NCERT flags, T-07's variants, decoy hit.
   - The ranked list says "lead, needs second evidence".
6. **(40 s)** Phoenix: quarantine, rebuild, two approvals, the advisor says "replace, don't cancel".
7. **(60 s)** SealChain live:
   - scan two printed envelopes with a phone and the map updates
   - fast-forward the clock: red "possible tampering" on E-4471
8. **(40 s)** Post a booklet photo in our test Telegram channel: LeakWatch → booklet 7731 → envelope E-4471 → centre 212, opened early by one official.
9. **(20 s)** Edit a ledger row in the database: verify fails.
10. **(20 s)** Upload a coaching "guess paper": "not our paper". Close on the Leak Clock.

Keep a recorded backup video in case Wi-Fi or the phone fails.

---

## 15. How we measure success

All from Red Team Lab Monte Carlo runs on synthetic data, reported with failures:

- worst-case insider exposure: ours against random and normal assembly
- attribution top-1 accuracy per channel: original, photo, retyped, handwritten, paraphrased, mixed copies, answer key only
- false-accusation rate at τ (target under 0.1%)
- real-or-fake verdict accuracy on the feed
- Phoenix: success rate and time to a valid rebuild
- ledger: share of tampered rows detected (target 100%)
- SealChain: share of missed, early, out-of-place and duplicate scans flagged
- LeakWatch: time from post to alert; booklet-ID decode rate from WhatsApp-compressed photos
- Leak Clock: tip to decision, measured live

---

## 16. Honest limits (say them before the judges do)

- **Memorisation:** software cannot stop an expert memorising what they are allowed to see. A memoriser who rewrites questions with new numbers beats the variants. The exposure cap is the backup: they only know a small share, so those items get scored out instead of the exam being cancelled.
- **Private chats:** we cannot read private WhatsApp or Telegram groups; that is police work. LeakWatch covers public sources and voluntary tips only.
- **Seals:** a QR on a seal can be copied or replaced, and lab tests have defeated most physical seals in minutes. Signed QRs, tear-on-peel labels, photos and duplicate checks make tampering visible, not impossible.
- **Equal difficulty:** variants need expert sign-off. Our prototype shows the mechanism, not psychometric validation.
- **Data:** no public exam-leak dataset exists, so results come from synthetic data.
- **Courts:** no Indian court has ruled on this kind of attribution; outputs are leads with error bounds.
- **Patents:** Tardos-style tracing is patented in the US.
- **Privacy:** staff monitoring must follow the DPDP Act and Puttaswamy proportionality. We show a notice, minimise data and pseudonymise dashboards.

---

## 17. Glossary

- **Hash (SHA-256):** a short fingerprint of a file or record. Change one character and it changes completely.
- **Hash chain:** each record includes the previous record's hash, so editing any old record breaks every later link.
- **Merkle root:** one hash that summarises many records; used for checkpoints.
- **HMAC:** a signature made with a secret key, so only we can create valid QR codes.
- **Ed25519:** a fast digital signature algorithm for ledger entries and checkpoints.
- **Codeword:** the pattern of question versions one insider receives, like a barcode.
- **Decoy / canary:** a fake question given to one person; if it leaks, it points to them.
- **Likelihood ratio:** how many times more likely the evidence is if this person was the source than by chance.
- **Guessability:** how close a question is to public material; high means weak evidence.
- **Perceptual hash:** a fingerprint of how an image looks, so resized or recompressed copies still match.
- **Geofence:** a circle on the map where a scan is allowed to happen.
- **CP-SAT:** Google's constraint solver; we give it rules and a goal, and it finds the best paper.
- **Isolation Forest:** an algorithm that spots unusual behaviour by how easily a point can be separated from the rest.
- **BSA section 63:** the Bharatiya Sakshya Adhiniyam rule for electronic evidence. It needs a certificate with the hash value.

---

## 18. Sources and evidence

- Team research report "Exam Leaks Escape Through People, Not Locks" (28 Nov 2026): the case catalogue, 31-case stage analysis, watermark benchmarks, Tardos code sizes, legal section. It cites CBI and court reporting via ThePrint, Scroll, Careers360, Telangana Today and others.
- Team NEET solution document (12 modules), AEGIS and Q-TRACE ideation documents.
- Assam March 2025 board leak: PTI via Careers360, India Today NE and Deccan Herald (March 2025).
- NEET CBT move: announced for 2027 by the Education Minister (May 2026); reports say it is not yet final pending the Nilekani task force.
- All NEET 2026 method details are allegations until trial.
