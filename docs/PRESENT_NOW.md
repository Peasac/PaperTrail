# Presenting the current build (about 5 minutes)

What works end to end today: login by role, the Command Centre with its live 3D custody view, the SealChain custody map, the phone scanner, all seven custody alert rules, and the Witness Ledger with its outside witness. Live scans can be made from the phone page (`/scan`, needs the HTTPS tunnel on a real phone), from a laptop browser at `http://localhost:5173/scan` (paste the code), or with `scripts/scan.py`.

## Before you start

```powershell
# Windows, from the repo folder (first run installs everything)
powershell -ExecutionPolicy Bypass -File scripts\run_local.ps1 -Reset
```

Three windows open (witness, API, UI) and the browser opens on the login page. Keep a terminal open in the repo folder for the scan commands. `-Reset` gives fresh data each time: the exam starts two hours after you run it.

## 1. Login (30 s)

- "Every person logs in by role. The system shows codes like T-07, never names; revealing a name needs two approvals." Point at the privacy notice.
- Pick **HQ**, press **Enter**.

## 2. Command Centre (45 s)

- "This is the exam desk two hours before the paper starts."
- The 3D view is the real custody chain: press, warehouse and three centres; the two containers still on the road move along their routes ("est." = estimated between scans); envelopes are stacked at their centres.
- Right now: 12 packets in transit, the rest at their centres, no alerts.
- "Every number here comes from the database, refreshed every few seconds."

## 3. A packet opened too early (90 s)

In the terminal:

```powershell
.venv\Scripts\python scripts\scan.py E-4471 --as O-02 --at C212
```

- The terminal prints **[RED] E-4471 was opened … min before its window**.
- Switch to the browser: within 5 seconds the alert appears in Live alerts, E-4471 is listed under Needs attention and its envelope turns dark with its code in the 3D view.
- Click **Open the custody map**, then E-4471 in the table: its route, which steps are done and who handled it.
- "One official opened envelope E-4471 at centre 212, long before its window. We know who scanned, where (GPS) and when."
- Optional, to show the other rules:

```powershell
.venv\Scripts\python scripts\scan.py E-4473 --forge            # retyped QR: invalid signature
.venv\Scripts\python scripts\scan.py E-4474 --as O-01 --off 2000 # scanned 2 km away: wrong place
```

## 4. Time moves on (45 s)

On the custody map, press **+30 min** twice (the demo clock; moving time runs the alert engine at once). Press **Acknowledge** on an alert to show it being handled.

- New alerts: E-4471 "opened by 1 of 2 required officials", and amber **missed scan** for the two containers still on the road (C-04, C-06) and envelope E-4480, which was never scanned out at its centre.
- "Missed scans say *unverified, check now*, not *tampered*: a missing scan can be a dead phone."

## 5. Witness Ledger (60 s)

- Open **Ledger Explorer**. "Every scan, alert, login and clock change you just saw is an event here. Each one carries a stamp copied from the one before."
- Press **Checkpoint now**: "a summary of the chain goes to an outside witness we don't control."
- Type a seq number and press **Edit a row**, then confirm. This edits one row straight in the database, as a corrupt admin would.
- Verify turns to **Broken at seq N**, the block cracks in the 3D chain and the row is outlined. "You cannot quietly rewrite history here."

## 6. Close (15 s)

"Next: the question paper side (exposure caps, the paper compiler, insider copies) and the forensics side (reading a leak and ranking leads)."

## Printable QR labels (optional prop)

```powershell
cd backend; ..\.venv\Scripts\python ..\scripts\print_labels.py --out ..\labels.pdf
```

Stick a few labels on envelopes and scan them with a phone through the HTTPS tunnel (`cloudflared tunnel --url http://localhost:5173`, then open the tunnel URL + `/scan`).
