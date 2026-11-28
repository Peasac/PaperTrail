# The PaperTrail demo (about 11 minutes)

Thirteen steps. Every step runs on our own data from a fresh reset; nothing is pre-recorded. Each step lists the **clicks**, any **command**, what you will **see**, and the **line to say**. Times are a guide.

The whole run was checked end to end on a fresh reset (a browser script follows these steps exactly).

## Before you start

- [ ] Fresh data, a few minutes before you go on (the exam starts two hours after the reset, and steps 9 to 11 depend on that):
  ```powershell
  powershell -ExecutionPolicy Bypass -File scripts\run_local.ps1 -Reset
  ```
  Three windows open (witness, API, UI) and the browser opens on the login page. Leave them open.
- [ ] A second terminal open in the repo folder, for steps 9 and 10.
- [ ] Browser at 100% zoom, full screen, on `http://localhost:5173/login`.
- [ ] Wi-Fi is not needed. The only thing that uses the internet is the map background on the SealChain screen; without it the map shows routes and markers on a plain background.
- [ ] Do not press anything on the demo clock before step 10.
- [ ] If you rehearsed, reset again: the steps change the data (a received block, a rebuilt paper, a sealed reserve envelope, an opened envelope, an edited ledger row).

Logins: on the login page click a role, type a code where asked, press **Enter**. HQ, Official and Investigator land on the Command Centre.

---

## 1. Command Centre (40 s)

**Click:** **HQ** → **Enter**.

**See:** the exam desk. Leak Clock empty, the custody view (press, warehouse, three centres; two containers still on the road), Live alerts with only an amber rough-sheet alert for T-07, Right now: 0 red alerts, 12 in transit.

**Say:** "This is the exam desk two hours before the paper. One Physics paper, ten setters, four translators, two approvers. Every number here comes from the database and refreshes every few seconds. Screens show codes like T-07, never names: seeing a name needs a written reason and two officials."

## 2. A signed handoff receipt (45 s)

**Click:** **Log out** → **Official**, code **O-02** → **Setting → Handoff receipts**.

**See:** *Blocks in the pool 19/20*; in *Sent to you*, **PHY-B20 from T-07**. Press **Confirm receipt**.

**See:** *Hashes match*, the content hash and two ledger numbers; the pool reads **20/20**.

**Say:** "A block of questions goes from its setter to its translator to an approver. The sender records a hash of the sealed block and the receiver confirms the same hash, so nobody can say later that they handed over something else. Nobody reads a question to do it. Only received blocks can go into the paper."

## 3. ExposureGuard refuses a fifth block (40 s)

**Click:** **Log out** → **HQ** → **Setting → Exposure Graph**. Press **Assign PHY-B01 to T-07**.

**See:** *Refused: exposure cap*, with T-07's worst case going from 31.1% to **37.8%** against the 35% cap.

**Say:** "Four translators share every block, so each sees about a quarter of the bank. One more block would let T-07 see 37.8% of the marks, past the 35% cap, so the system refuses it and writes the refusal to the ledger."

## 4. The approvers judge by numbers (50 s)

**Click:** **Log out** → **Official**, **O-01** → **Assembly → Risk Compiler**.

**See:** paper v1, signed by O-01 and O-02. Worst insider exposure **26.7%**, against about **29%** for random papers meeting the same rules and **33.3%** when the newest questions are taken first. The *Approval card*: paper length, topic balance, difficulty band, one per family, no quarantined questions, worst exposure, every line ticked, and *Sealed: 45 questions…* or *Opened once, by the print job*.

**Say:** "The paper is chosen so the most any one insider has seen is as small as it can be. The two approvers never read a question: they approve on this card of numbers. The full paper only exists inside the print job, and the card says when that happened."

## 5. Two insider copies side by side (35 s)

**Click:** **Log out** → **HQ** → **Setting → Question Workspace**.

**See:** *Same questions, different DNA*: setter S-07 and translator T-07 read the same questions, but versions and option order differ (rows marked **differs**). Press another pair to show more.

**Say:** "Two people who share a block read the same questions, but each copy is worded and ordered a little differently. Candidates still all get the same paper; these versions are for insiders only. So a leaked copy points back to its holder."

## 6. Red Team "handwrite" → Forensic Lab → a lead (70 s)

**Click:** **Forensics → Red Team Lab**. The defaults are already right: attack **Handwrite from memory**, target **Insider copy**, **T-07**. Press **Run attack** (OCR takes about 10–20 seconds).

**See:** questions rewritten by hand from memory, photographed, read back by OCR. *Attribution held*.

**Click:** **Open the result in the Forensic Lab**.

**See:** *Real: matches our paper*. Ranked leads: **#1 T-07**, log10 LR about 6.6, coverage 100%, chip **Lead: needs second evidence**, and the notice **"Lead only. Acting on a person needs a second, independent piece of evidence."** Everyone else stays below 1.

**Say:** "This is the worst case for watermarks: an insider copies questions from memory, by hand. No watermark survives that, but the versions and the option order do. The system names a lead, not a culprit, and says what is needed before acting on it."

## 7. Phoenix: rebuild, advisor, two approvals (70 s)

**Click:** in the Forensic Lab press **Send to Phoenix** (*Quarantined 20 questions in 10 families*). Then **Assembly → Phoenix**.

**See:** *On the signed paper: 6*. Press **Rebuild paper**.

**See:** *v2: 6 replaced, 39 kept*, the blueprint still all ticks, Scope advisor **Replace the leaked items, don't cancel**, *Approvals for v2: 0 of 2*.

**Click:** **Log out** → **Official**, code **O-01** → **Assembly → Phoenix** → **Approve v2**. Log out → **Official**, **O-02** → **Approve v2**. The paper shows **Signed**.

**Say:** "Six of the leaked questions were on the paper. They and their whole families leave, fair replacements come in, and the advisor says replace, not cancel, because nobody has sat the leaked questions. One person can't do it: two approvers sign."

## 8. Press packing: every booklet in before the seal (50 s)

**Click:** **Log out** → **Printer**, code **P-01** → **Custody → Press packing** → **Print a reserve envelope**.

**See:** envelope **E-R01**, 0/30 packed. Press **Next booklet** (*packed, 1 of 30*), **Booklet from another envelope** (*belongs in E-…*), **Same booklet again** (*already in E-R01*), **Forged QR** (*fails its signature check*). The seal button reads *Seal (29 missing)*. Press **Scan all the rest**, then **Seal E-R01**.

**Say:** "At the press every booklet's code is scanned into its envelope. A booklet for another room, a repeat or a forged code is refused on the spot, and the envelope cannot be sealed until every planned booklet is in. An envelope that leaves unsealed raises an alert at its first scan on the road."

## 9. Driver tracking: a van that stops (60 s)

**Click:** **Log out** → **HQ** → **Custody → SealChain map**.

**Command** (second terminal, repo folder):
```powershell
.venv\Scripts\python scripts\drive.py --scenario stop --minutes 12 --fast 120
```

**See:** the terminal sends pings while the van drives container C-06 from the warehouse; half way it parks and prints **ALERT amber: CT-02's van with C-06 has not moved since …**. On the map a labelled van marker **CT-02 · C-06** with its trail, and the alert in the feed. The script fast-forwards the demo clock about 32 minutes.

**Command:** scan it in at its centre, which ends the trip:
```powershell
.venv\Scripts\python scripts\scan.py C-06 --as CT-02
```

**Say:** "Between two scans the driver's phone reports where the van is. A van that stops for a quarter of an hour on the way, leaves its route or goes silent raises an alert. When it is scanned in at the centre, the trip ends."

## 10. SealChain: a live scan and fast-forward (60 s)

**Click:** **Log out** → **HQ** → **Custody → SealChain map**, click **E-4471** in the table.

**Command** (second terminal, repo folder):
```powershell
.venv\Scripts\python scripts\scan.py E-4471 --as O-02 --at C212
```

**See:** the terminal prints **[RED] E-4471 was opened … min before its window** (about 55 minutes); within seconds the alert appears on the map page and E-4471 turns to Alert.

**Click:** **+15 min** on the demo clock. A second red alert: **E-4471 was opened by 1 of 2 required officials**.

**Say:** "Every hand-off is a scan of a signed QR, with GPS and time. Official O-02 opened envelope E-4471 at centre 212 almost an hour early, alone. Both rules fire at once, and the scans become 'do not delete' evidence."

## 11. A booklet photo on the feed → booklet 7731 → envelope E-4471 (60 s)

**Click:** on the demo clock press **+15 min** until the top bar shows about **+90 min** (two or three presses after step 10; the photo is posted 38 minutes before the exam). Then **Forensics → LeakWatch** → **Check sources now**.

**See:** two real matches. The latest: a photo from a Telegram-style channel, *A valid signed booklet QR was decoded*, **Booklet 7731 · set C · C212 room 4**, **Envelope E-4471**. The Leak Clock reads **0 min**. Sources say plainly: *Our Telegram channel: not configured* (we read only our own test channel, the simulated public feed and the tipline).

**Say:** "Thirty-eight minutes before the exam a photo of a booklet page shows up. Its hidden code decodes to booklet 7731, set C, room 4 at centre 212, inside envelope E-4471: the envelope we just saw opened early by one official. Custody and forensics meet."

## 12. Edit a ledger row → verify fails (40 s)

**Click:** **Ledger Explorer**. *Chain verified*. Press **Checkpoint now** (a summary goes to the outside witness). Type a seq number (for example **40**) in the box, press **Edit a row**, then **Confirm: edit #40**.

**See:** **Broken at seq 40**; the block cracks in the 3D chain.

**Say:** "Every receipt, scan, packed booklet, location batch, alert, approval and clock change you saw is a signed event chained to the one before, with checkpoints held by an outside witness. Even our own admin cannot quietly rewrite history."

## 13. A guess paper → "not our paper"; close on the Leak Clock (40 s)

**Click:** **Forensics → Forensic Lab**, open the **Item** list and pick the **@rankbooster_official** item posted on the 26th (the "GUESS PAPER 2026" post).

**See:** **Not our paper**: *2 items resemble our questions, but all are close to public guide-book material*. Ranked leads: inconclusive, nobody named.

**Click:** **Command Centre**. Leak Clock: **0 min**, first sighting and first lead at the same minute.

**Say:** "Fake leaks cancel exams too. A guess paper full of textbook questions is not our paper, and nobody is named. A real one is traced in minutes: sighting to first lead, zero minutes. Every paper leaves a trail."

---

## What to do if something fails

| What happens | What to do |
|---|---|
| The browser didn't open, or a page is blank | Go to `http://localhost:5173`. If the UI window shows an error, close the three windows and run `run_local.ps1` again (without `-Reset` keeps the data). |
| Login does nothing | The API window may have closed. Run `run_local.ps1` again. `http://localhost:8000/api/health` should say `"ok": true`. |
| Step 2: nothing in *Sent to you* | Check the top bar shows **O-02** (the receipt is addressed to O-02). If the pool already reads 20/20, it was confirmed while rehearsing: say so and move on. |
| Step 3 says *Allowed* instead of refused | The data was changed while rehearsing. Reset (`run_local.ps1 -Reset`). |
| Step 4 shows a draft v2 instead of signed v1 | Someone pressed Compile paper. Reset, or explain the draft and continue. |
| Step 6 takes long or says Tesseract is missing | OCR needs Tesseract. Run the **Retype** attack instead (no OCR, same result), or install Tesseract (`winget install UB-Mannheim.TesseractOCR`) after the demo. |
| Step 7: *Approve v2* missing for an official | Check the top bar shows O-01 or O-02, not HQ or another official: only the two paper approvers can approve. If v2 is already *Signed*, say so and move on. |
| Step 7: the advisor says *Postpone: no fair replacement exists* | More questions were quarantined than the bank can replace (it holds 57 families for a 45-question paper). Reset, and quarantine only what *Send to Phoenix* sends. |
| Step 8: *Print a reserve envelope* is missing | You are not logged in as the printer (P-01). |
| Step 9: `drive.py` says there is no open trip | C-06 was already scanned in. Reset, or drive C-04: `drive.py C-04 --scenario stop --minutes 12 --fast 120`. |
| Step 10: `scan.py` cannot connect, or uses the wrong database | Run it from the repo folder in a terminal opened *after* `run_local.ps1` started (it writes the database path into `.env`). Check `http://localhost:8000/api/health`. Without the terminal, open `http://localhost:5173/scan` as an official, paste the E-4471 code and scan. |
| Step 10: the alert says opened *within* its window | The demo clock went too far. Press **Back to real time** on the SealChain map and scan again, or reset. |
| Step 11: no booklet photo after *Check sources now* | The clock is not far enough: the top bar must show at least +82 min. Press **+15 min** and check again. Do not go past +105 min, or every unopened envelope raises an alert. |
| Step 11: Telegram says *not configured* | That is expected: we only read our own test channel, and it needs our API credentials. Say so. |
| Step 12: *Edit a row* is missing | The tamper demo only exists with `DEMO_MODE=true` (the default in `.env`). |
| The map has no background | No internet: routes and markers still work. |
| Anything else | Reset and skip to the next step; every step works on its own except 7 (after 6) and 11 (after 10). |

## Optional extras (if there is time)

- **Results** (Forensics → Results → **Run all measurements**, about a minute): every number we report, from our own Red Team runs.
- **Hindi:** log in as translator **T-07**: each Physics item shows T-07's Hindi version. In the Red Team Lab, the **Hindi copy** attack still finds T-07.
- **Name reveal:** as investigator, press *Ask two officials to reveal who T-07 is* on the lead; O-01 and O-02 approve on the Command Centre; only then can the investigator open the (synthetic) identity, and every view is logged.
- **Driver trip mode:** on a phone, open the scanner as **Driver CT-02**; *Trip mode* lists the open trips (C-04, C-06); **Start trip mode** reports the phone's position every 20 s.
- **Phone scanner:** `powershell -File scripts\tunnel.ps1`, then open the tunnel URL + `/scan` on a phone (camera and GPS need HTTPS). Print QR labels with `.venv\Scripts\python scripts\print_labels.py --out labels.pdf`.
