# The PaperTrail demo (about 8 minutes)

Ten steps, in the order of PLAN.md section 9. Every step runs on our own data from a fresh reset; nothing is pre-recorded. Each step lists the **clicks**, any **command**, what you will **see**, and the **line to say**. Times are a guide.

The whole run was checked end to end on a fresh reset (a browser script follows these steps exactly).

## Before you start

- [ ] Fresh data, a few minutes before you go on (the exam starts two hours after the reset, and steps 7 and 8 depend on that):
  ```powershell
  powershell -ExecutionPolicy Bypass -File scripts\run_local.ps1 -Reset
  ```
  Three windows open (witness, API, UI) and the browser opens on the login page. Leave them open.
- [ ] A second terminal open in the repo folder, for the scan in step 7.
- [ ] Browser at 100% zoom, full screen, on `http://localhost:5173/login`.
- [ ] Wi-Fi is not needed. The only thing that uses the internet is the map background on the SealChain screen; without it the map shows routes and markers on a plain background.
- [ ] Do not press anything on the demo clock before step 7.
- [ ] If you rehearsed, reset again: the steps change the data (a rebuilt paper, an opened envelope, an edited ledger row).

Logins: on the login page click a role, type a code where asked, press **Enter**. HQ, Official and Investigator land on the Command Centre.

---

## 1. Command Centre (40 s)

**Click:** **HQ** → **Enter**.

**See:** the exam desk. Leak Clock empty, the 3D custody view (press, warehouse, three centres; two containers still on the road, marked "est." between scans), Live alerts with only an amber rough-sheet alert for T-07, Right now: 0 red alerts, 12 in transit.

**Say:** "This is the exam desk two hours before the paper. Every number here comes from the database and refreshes every few seconds. Screens show codes like T-07, never names: seeing a name needs a written reason and two officials."

## 2. ExposureGuard refuses a fourth block (45 s)

**Click:** **Setting → Exposure Graph**. Press **Assign CHE-B08 to T-07**.

**See:** *Refused: exposure cap*, with T-07's worst case at **26.7%** against the 20% cap.

**Say:** "Nobody can see too much of the paper. T-07 already translates three Chemistry blocks; a fourth would let them see 26.7% of the marks, so the system refuses it and writes the refusal to the ledger."

## 3. Risk Compiler against random (45 s)

**Click:** **Assembly → Risk Compiler**.

**See:** paper v1, signed by O-01 and O-02. Worst insider exposure **8.9%**, against about **11.5%** for random papers meeting the same rules and **20.0%** when the newest questions are taken first. The blueprint check is all ticks.

**Say:** "The paper is chosen so the most any one insider has seen is as small as it can be: 8.9%, where a random fair paper gives about 11.5% and the usual 'newest questions first' gives 20%. A solver does this in a fraction of a second."

## 4. Two insider copies side by side (40 s)

**Click:** **Setting → Question Workspace** (as HQ this shows the copy comparison).

**See:** *Same questions, different DNA*: S-02 and M-02 read the same questions, but versions and option order differ (rows marked **differs**). Press another pair to show more.

**Say:** "Two people who share a block read the same questions, but each copy is worded and ordered a little differently. Candidates still all get the same paper; these versions are for insiders only. So a leaked copy points back to its holder."

## 5. Red Team "handwrite" → Forensic Lab → a lead (75 s)

**Click:** **Forensics → Red Team Lab**. The defaults are already right: attack **Handwrite from memory**, target **Insider copy**, **T-07**. Press **Run attack** (OCR takes about 10–20 seconds).

**See:** about 12 questions rewritten by hand from memory, photographed, read back by OCR. *Attribution held*.

**Click:** **Open the result in the Forensic Lab**.

**See:** *Real: matches our paper*. Ranked leads: **#1 T-07**, log10 LR about 5, coverage 100%, chip **Lead: needs second evidence**, and the notice **"Lead only. Acting on a person needs a second, independent piece of evidence."** Everyone else stays near 0.

**Say:** "This is the worst case for watermarks: an insider copies questions from memory, by hand, which is what the CBI chargesheet alleges for NEET 2026. No watermark survives that, but the versions and the option order do. The system names a lead, not a culprit, and says what is needed before acting on it."

## 6. Phoenix: rebuild, advisor, two approvals (75 s)

**Click:** in the Forensic Lab press **Send to Phoenix** (*Quarantined 14 questions in 7 families*). Then **Assembly → Phoenix**.

**See:** *On the signed paper: 0*.

**Say:** "Everything T-07 could leak was kept off the paper by the compiler, so this leak needs no change at all."

**Click:** to show a real swap, tick the first three questions under *Quarantine from v1*, type a reason ("Also posted on a forum"), press **Quarantine 3 with families**, then **Rebuild paper**.

**See:** *v2: 3 replaced, 42 kept*, blueprint still all ticks, Scope advisor **Replace the leaked items, don't cancel**, *Approvals for v2: 0 of 2*.

**Click:** **Log out** → **Official**, code **O-01** → **Assembly → Phoenix** → **Approve v2**. Log out → **Official**, **O-02** → **Approve v2**. The paper shows **Signed**.

**Say:** "Leaked questions and their whole families leave the paper, fair replacements come in, and the advisor says replace, not cancel, because nobody has sat the leaked questions. One person can't do it: two officials sign."

## 7. SealChain: a live scan and fast-forward (60 s)

**Click:** **Log out** → **HQ** → **Custody → SealChain map**, click **E-4471** in the table.

**Command** (second terminal, repo folder):
```powershell
.venv\Scripts\python scripts\scan.py E-4471 --as O-02 --at C212
```

**See:** the terminal prints **[RED] E-4471 was opened … min before its window**; within seconds the alert appears on the map page and E-4471 turns to Alert.

**Click:** **+15 min** on the demo clock. A second red alert: **E-4471 was opened by 1 of 2 required officials**.

**Say:** "Every hand-off is a scan of a signed QR, with GPS and time. Official O-02 opened envelope E-4471 at centre 212 almost an hour and a half early, alone. Both rules fire at once, and the scans become 'do not delete' evidence."

## 8. A booklet photo on the feed → booklet 7731 → envelope E-4471 (60 s)

**Click:** on the demo clock press **+60 min**, then **+15 min** (top bar shows **+90 min**; the photo is posted 38 minutes before the exam). Then **Forensics → LeakWatch** → **Check sources now**.

**See:** two real matches. The latest: a photo from a Telegram-style channel, *A valid signed booklet QR was decoded*, **Booklet 7731 · set C · C212 room 4**, **Envelope E-4471**. The Leak Clock reads **0 min**. Sources say plainly: *Our Telegram channel: not configured* (we read only our own test channel, the simulated public feed and the tipline).

**Say:** "Thirty-eight minutes before the exam a photo of a booklet page shows up. Its hidden code decodes to booklet 7731, set C, room 4 at centre 212, inside envelope E-4471: the envelope we just saw opened early by one official. Custody and forensics meet."

## 9. Edit a ledger row → verify fails (40 s)

**Click:** **Ledger Explorer**. *Chain verified*. Press **Checkpoint now** (a summary goes to the outside witness). Type a seq number (for example **40**) in the box, press **Edit a row**, then **Confirm: edit #40**.

**See:** **Broken at seq 40**; the block cracks in the 3D chain.

**Say:** "Every scan, alert, approval and clock change you saw is a signed event chained to the one before, with checkpoints held by an outside witness. Even our own admin cannot quietly rewrite history."

## 10. A guess paper → "not our paper"; close on the Leak Clock (40 s)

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
| Step 2 says *Allowed* instead of refused | The data was changed while rehearsing. Reset (`run_local.ps1 -Reset`). |
| Step 3 shows a draft v2 instead of signed v1 | Someone pressed Compile paper. Reset, or explain the draft and continue. |
| Step 5 takes long or says Tesseract is missing | OCR needs Tesseract. Run the **Retype** attack instead (no OCR, same result), or install Tesseract (`winget install UB-Mannheim.TesseractOCR`) after the demo. |
| Step 6: *Approve v2* missing for an official | Check the top bar shows the official (O-01/O-02), not HQ. HQ cannot approve. If v2 is already *Signed*, say so and move on. |
| Step 7: `scan.py` cannot connect, or uses the wrong database | Run it from the repo folder in a terminal opened *after* `run_local.ps1` started (it writes the database path into `.env`). Check `http://localhost:8000/api/health`. Without the terminal, open `http://localhost:5173/scan` as an official, paste the E-4471 code and scan. |
| Step 7: the alert says opened *within* its window | The demo clock was already moved forward. Press **Back to real time** on the SealChain map and scan again, or reset. |
| Step 8: no booklet photo after *Check sources now* | The clock is not far enough: the top bar must show at least +82 min. Press **+15 min** and check again. Do not go past +105 min, or every unopened envelope raises an alert. |
| Step 8: Telegram says *not configured* | That is expected: we only read our own test channel, and it needs our API credentials. Say so. |
| Step 9: *Edit a row* is missing | The tamper demo only exists with `DEMO_MODE=true` (the default in `.env`). |
| The map has no background | No internet: routes and markers still work. |
| Anything else | Reset and skip to the next step; every step works on its own except 6 (after 5) and 8 (after 7). |

## Optional extras (if there is time)

- **Results** (Forensics → Results → **Run all measurements**, about a minute): every number we report, from our own Red Team runs.
- **Hindi:** log in as translator **T-07**: each item shows T-07's Hindi version. In the Red Team Lab, the **Hindi copy** attack still finds T-07.
- **Name reveal:** as investigator, press *Ask two officials to reveal who T-07 is* on the lead; O-01 and O-02 approve on the Command Centre; only then can the investigator open the (synthetic) identity, and every view is logged.
- **Phone scanner:** `powershell -File scripts\tunnel.ps1`, then open the tunnel URL + `/scan` on a phone (camera and GPS need HTTPS). Print QR labels with `.venv\Scripts\python scripts\print_labels.py --out labels.pdf`.
