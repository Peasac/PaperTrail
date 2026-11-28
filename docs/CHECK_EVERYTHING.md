# Check everything yourself (Windows laptop)

A tick-list to run PaperTrail on your laptop and see every part working. Do it top to bottom; each check says what to click and what you should see. About 45 minutes for all of it, 12 for the short path (sections 0, 1 and 2).

Tip: the 13-step stage demo with lines to say is in `docs/PRESENT_NOW.md`. This file is for checking, not presenting.

---

## 0. Set up and start (once)

You need: **Python 3.11 or 3.12** (with the "py" launcher), **Node.js 20+**, and ideally **git** and **Tesseract OCR**. Check in PowerShell:

```powershell
py -0p          # should list 3.11 or 3.12
node --version  # v20 or higher
git --version
tesseract --version   # optional; photo leaks need it
```

Missing something? `winget install Python.Python.3.12`, `winget install OpenJS.NodeJS.LTS`, `winget install Git.Git`, `winget install UB-Mannheim.TesseractOCR` (tick **Hindi** under additional languages). Close and reopen PowerShell after installing.

- [ ] **Start:** double-click `Start-PaperTrail.cmd` in `Desktop\PaperTrial`. It downloads or updates the code into `Desktop\PaperTrial\PaperTrail` and starts everything with fresh data. The first run takes a few minutes.
  - Or by hand: `cd Desktop\PaperTrial\PaperTrail` then `powershell -ExecutionPolicy Bypass -File scripts\run_local.ps1 -Reset`
- [ ] Three windows stay open (witness, API, UI) and the browser opens `http://localhost:5173`.
- [ ] The setup window printed two lines like `Matching: local text model` and `OCR: Tesseract (English + Hindi)`. That is which engines this laptop uses.
- [ ] `http://localhost:8000/api/health` shows `"ok":true` and `"witness":true`.
- [ ] `http://localhost:8000/docs` opens the interactive API list.

Open a **second PowerShell** in `Desktop\PaperTrial\PaperTrail` for the commands below. Fresh data again at any time: `powershell -ExecutionPolicy Bypass -File scripts\run_local.ps1 -Reset`.

The demo clock matters: **the exam starts 2 hours after the reset.** Don't press the clock buttons until a step says so.

---

## 1. Automated checks (5–10 min)

```powershell
cd backend
..\.venv\Scripts\python -m pytest -q          # backend tests
..\.venv\Scripts\python -m ruff check .
cd ..\frontend
npm run lint
npm run typecheck
npm run test
cd ..
```

- [ ] pytest ends with no failures (118 tests at the time of writing; a few photo/Hindi OCR tests skip if Tesseract or its Hindi data is missing).
- [ ] ruff: `All checks passed!`
- [ ] lint, typecheck and test finish without errors (12 frontend tests).

---

## 2. The main story in 13 steps (12 min)

Log in on `http://localhost:5173/login`: click a role, type a code if asked, press Enter. Switch people with **Log out** (top right).

- [ ] **Command Centre** — log in as **HQ**. You see Leak Clock (empty), the custody view, Live alerts (one amber rough-sheet alert for T-07), Right now: **0** red alerts, **12** in transit.
- [ ] **Handoff receipt** — log in as **Official O-02** → Setting → Handoff receipts. *Blocks in the pool* **19/20**; under *Sent to you*, **PHY-B20 from T-07** → **Confirm receipt**: *Hashes match*, pool **20/20**.
- [ ] **Exposure cap** — as **HQ**: Setting → Exposure Graph → **Assign PHY-B01 to T-07**. You see *Refused: exposure cap* at **37.8%** (cap 35%).
- [ ] **Approval card** — as **Official O-01**: Assembly → Risk Compiler. Paper **v1 Signed** by O-01 and O-02, worst insider **26.7%**, random about **29%**, newest-first **33.3%**. The *Approval card* lists six checks, all ticked, says *No question text is shown to them*, and where the paper's text is (*Opened once, by the print job…*).
- [ ] **Two insider copies** — as **HQ**: Setting → Question Workspace. *Same questions, different DNA* for S-07 and T-07, rows marked **differs**.
- [ ] **Handwritten leak** — Forensics → Red Team Lab (defaults: Handwrite from memory, Insider copy, T-07) → **Run attack** (10–20 s). *Attribution held*. Then **Open the result in the Forensic Lab**: *Real: matches our paper*, **#1 T-07** (log10 LR about 6.6), chip **Lead: needs second evidence**, and the notice *Lead only. Acting on a person needs a second, independent piece of evidence.*
- [ ] **Phoenix** — in the Forensic Lab press **Send to Phoenix** (*20 questions in 10 families*), then Assembly → Phoenix: *On the signed paper:* **6**. **Rebuild paper**: *v2: 6 replaced, 39 kept*, advisor **Replace the leaked items, don't cancel**. Log in as **Official O-01** → Phoenix → **Approve v2**; then **Official O-02** → **Approve v2**: **Signed**.
- [ ] **Press packing** — log in as **Printer P-01** → Custody → Press packing → **Print a reserve envelope** (**E-R01**, 0/30). **Next booklet**: packed 1 of 30. **Booklet from another envelope**, **Same booklet again**, **Forged QR**: each refused, in words. The seal button says *29 missing*. **Scan all the rest** → **Seal E-R01**: sealed.
- [ ] **Driver tracking** — as **HQ** open Custody → SealChain map. In the second PowerShell:
  ```powershell
  .venv\Scripts\python scripts\drive.py --scenario stop --minutes 12 --fast 120
  ```
  It prints **ALERT amber: CT-02's van with C-06 has not moved since …**; the map shows the **CT-02 · C-06** van with its trail. Then `.venv\Scripts\python scripts\scan.py C-06 --as CT-02` ends the trip.
- [ ] **Seal opened early** — click **E-4471** in the SealChain table. In the second PowerShell:
  ```powershell
  .venv\Scripts\python scripts\scan.py E-4471 --as O-02 --at C212
  ```
  It prints **[RED] E-4471 was opened … min before its window**; the alert appears on the map. Press **+15 min**: a second alert, *opened by 1 of 2 required officials*.
- [ ] **Booklet photo on the feed** — press **+15 min** until the top bar shows about **+90 min**. Forensics → LeakWatch → **Check sources now**. Latest real match: **Booklet 7731 · set C · C212 room 4**, **Envelope E-4471**. Leak Clock **0 min**. Our Telegram channel says *not configured* (expected without credentials).
- [ ] **Ledger tamper** — Ledger Explorer: *Chain verified*. **Checkpoint now**. Type **40** in the box → **Edit a row** → **Confirm: edit #40**: **Broken at seq 40**.
- [ ] **Guess paper** — Forensics → Forensic Lab → Item list → the **@rankbooster_official** post from the 26th: **Not our paper**, leads inconclusive. Command Centre: Leak Clock **0 min**.

Reset before continuing (`run_local.ps1 -Reset`), so the next sections start clean.

---

## 3. Everything else, screen by screen

### People and privacy
- [ ] Log in as **Translator T-07** → Question Workspace: T-07's Physics items under a faint overlay with T-07's name and session; **Next item** moves on and the access is logged. Under each item: **Your Hindi version**.
- [ ] Rough sheets tile: 4 of 6 returned (the 2 missing ones caused the amber alert).
- [ ] Log in as **Setter S-01** → Question Workspace → *Versions to sign off* (only versions of questions S-01 wrote): versions side by side; **Equal difficulty: sign off** reduces the *waiting* count by one. **Needs a change** asks for a note.
- [ ] **Handoffs:** as **Setter S-01** or **Translator T-01**, Setting → Handoff receipts shows only their own receipts; as **HQ**, all 40.
- [ ] As **HQ** → Question Workspace → *Expert sign-off*: counts, and **Rebuild codebook from signed-off versions**.
- [ ] **Name reveal:** as **Investigator**, open a T-07 lead in the Forensic Lab (run a Red Team attack first if the list is empty) → **Ask two officials to reveal who T-07 is** → type a reason (10+ characters) → **Send request**. Log in as **Official O-01** → Command Centre → *Identity requests* → **Approve**; then **O-02** → **Approve**. Back as **Investigator** → Command Centre → **Show identity (logged)**: a made-up staff record (SR-…). The investigator cannot approve their own request.
- [ ] Privacy notice (top right) opens without logging in.

### Paper side
- [ ] Risk Compiler: **Compile paper** makes a draft v2 (*solved in … ms*); only O-01 and O-02 can approve it (a centre official such as O-03 sees *Papers are approved by O-01 and O-02*).
- [ ] Risk Compiler as **HQ** (signed paper): **Sample booklets (PDF)** opens a PDF; the booklet number and QR are top right. Officials do not get this button.
- [ ] Question Workspace as HQ: **{code}'s copy (PDF)** opens an insider's copy with the overlay.
- [ ] Exposure Graph: people → questions graph; click nodes.

### Custody (SealChain)
- [ ] SealChain map: all 36 packets in the table (37 after a reserve envelope); click one to see its route, what's done, who handled it, and its scans *by when they happened*.
- [ ] Other alert rules from the second PowerShell:
  ```powershell
  .venv\Scripts\python scripts\scan.py E-4473 --forge             # retyped QR: invalid signature
  .venv\Scripts\python scripts\scan.py E-4474 --as O-01 --off 2000 # 2 km away: wrong place
  ```
- [ ] **+60 min** raises amber **Missed scan** for C-04, C-06, E-4480 ("Unverified: check now"). **Acknowledge** an alert. **Back to real time** resets the clock.
- [ ] More driver scenarios (reset between them, or drive the other container, C-04): `drive.py --scenario detour` (*off route*, red) and `drive.py --scenario dark` (*tracking lost* after 10 silent minutes).
- [ ] Ledger Explorer → *Legal holds*: red alerts put their packet, scans and CCTV window on hold.
- [ ] **Offline scan on the laptop** (no phone needed): open `http://localhost:5173/scan` as **Official O-01**. Press F12 → ⋮ → More tools → **Sensors** → Location: *Other…*, latitude **12.9081**, longitude **77.6476** (centre C212). Wait for *Location fixed*. In DevTools → **Network** → set **Offline**. Get a seal code with `.venv\Scripts\python scripts\scan.py E-4478 --code` (prints it, scans nothing), paste it into the code box → **Record scan**: *No connection: scan saved…*, header *1 waiting to sync*. Set Network back to **No throttling**: *1 queued scan sent.* Exactly one scan arrives (check the packet on the SealChain map).
- [ ] Phone scanner over HTTPS: follow `docs/PHONE_SCANNER.md` (not yet tested on a real phone; please tick it in PLAN.md section 7 if it works).

### Forensics
- [ ] Forensic Lab: under the title, the engine line (*Matching: … · OCR: …*).
- [ ] Forensic Lab: paste text (for example two questions from T-07's workspace) → **Check pasted text**: verdict, matches with version read, guessability; T-07 leads.
- [ ] Forensic Lab: **Upload a photo or PDF** works (try a booklet sample PDF from the Risk Compiler).
- [ ] Forensic Lab: the evidence pack PDF downloads (with a BSA s.63 certificate template).
- [ ] Red Team Lab, booklet attacks: target **Candidate booklet**, **7731** → **Phone photo** → layers: *Signed QR*, *Set order* and *Typography pattern* **survived**; *Invisible watermark: not installed in this build*. **Retype** loses the booklet layers.
- [ ] Red Team Lab, **Hindi copy** (Insider copy, T-07): *Attribution held*.
- [ ] Red Team Lab, **Answer key only**: inconclusive, nobody named (that's correct).
- [ ] Red Team Lab, **Monte Carlo**: run one attack; the chart shows the planted source against everyone else.
- [ ] Red Team Lab, **Edit the log**: caught (verify fails). Reset afterwards.
- [ ] LeakWatch: the feed list with verdicts; the public tipline (`http://localhost:5173/tip`) opens without logging in and accepts a JPEG/PNG/PDF.
- [ ] **Results**: Forensics → Results → **Run all measurements** (about a minute). On fresh data you should see roughly: worst exposure 26.7%, 0 false leads, 100% tampered rows caught, every SealChain rule 100% (including the three driver checks, with 0 of 5 normal drives raising an alert), booklet QR 100%, typography 100% clean / ~75% phone photo / 100% QR cut off with 0 wrong, attribution per channel (Mixed copies and Answer key are low; that is honest). The engine line says which engines produced the numbers.

### Engines
```powershell
cd backend
..\.venv\Scripts\python -m app.cli models --check
```
- [ ] Prints the matching engine, the OCR engine and *TrustMark: not installed in this build*.
- [ ] Optional, better matching (needs internet once, large download):
  ```powershell
  ..\.venv\Scripts\pip install -e ".[forensics]"
  ..\.venv\Scripts\python -m app.cli models --download
  ..\.venv\Scripts\python -m app.cli models --check     # now: Matching: multilingual embeddings
  ```
  Restart `run_local.ps1`, then re-run Results and compare (especially *Paraphrased* and *Hindi copy*). Tell us if numbers change: this path has not been measured yet.

### Every screen on a phone-sized window
- [ ] In Chrome press F12 → device toolbar (Ctrl+Shift+M) → a phone size. Check Command Centre, SealChain map, Forensic Lab, Results: one column, readable, a sticky button at the bottom where there is one.

---

## 4. If something goes wrong

| Problem | Fix |
|---|---|
| `py` not found / wrong Python | Install Python 3.12 from python.org with the "py launcher" option, reopen PowerShell. |
| The launcher stops at "Node.js missing" | `winget install OpenJS.NodeJS.LTS`, reopen, run again. |
| A page is blank or login does nothing | One of the three windows closed. Run `run_local.ps1` again. Check `http://localhost:8000/api/health`. |
| Numbers differ from this list | Data changed since the last reset. Run with `-Reset`. |
| `scan.py` errors about the database | Open the second PowerShell *after* `run_local.ps1` has started, in the `PaperTrail` folder. |
| Photo attacks fail or say Tesseract is missing | Install Tesseract (with Hindi), reopen PowerShell, restart. |
| Port already in use | Close the old PaperTrail windows (or restart the laptop) and start again. |

When everything above is ticked, the build matches what we claim. Note anything that didn't behave as written and send it over.
