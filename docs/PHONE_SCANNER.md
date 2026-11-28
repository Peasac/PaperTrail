# Phone scanner over the tunnel (Android)

How to open the seal scanner (`/scan`) on a real Android phone, scan live, scan offline and sync.

**Status:** these steps follow the code and were checked in a mobile browser emulator (390×844, location given to the page, network switched off and on): two offline scans were queued, showed "2 waiting to sync", and were sent exactly once each when the network came back, with their phone times kept. They have **not yet been run on a real phone**. The PLAN.md section 7 item stays unticked until someone does that.

## What you need

- The demo running on the laptop (`scripts\run_local.ps1`).
- The laptop online (the tunnel needs internet), the phone with mobile data or any Wi-Fi.
- Chrome on the phone.
- Printed QR labels (`.venv\Scripts\python scripts\print_labels.py --out labels.pdf`) or the labels PDF open on a second screen.

## 1. Start the tunnel (laptop)

```powershell
powershell -ExecutionPolicy Bypass -File scripts\tunnel.ps1
```

It installs `cloudflared` with winget the first time. Wait for a line with an address like `https://some-words.trycloudflare.com`. Keep this window open; closing it ends the tunnel. The address changes every time you start it.

## 2. Open the scanner (phone)

1. In Chrome, open `https://<the address>/login`. It must be **https**: phones only allow the camera and GPS on secure pages.
2. Pick **Official**, type **O-01**, press **Enter**. Officials and controllers land on, or can open, `/scan`. If you see the Command Centre, change the address to `https://<the address>/scan`.
3. The header shows **O-01 · Official** and **Online**.

## 3. Allow location and camera

1. Chrome asks **"… wants to know your location"**: tap **Allow** (Precise, While using the app). The page shows **Location fixed, ±N m**. Outdoors this is usually 5–20 m; indoors it can be 30–100 m. "Record scan" stays disabled until there is a fix.
2. Tap **Scan seal with camera**. Chrome asks to use the camera: tap **Allow**. The back camera opens.
3. If you tapped Block by mistake: tap the lock icon left of the address → **Permissions** → turn on **Location** and **Camera** → reload.
4. Android itself must also allow location for Chrome: Settings → Location → On, and Settings → Apps → Chrome → Permissions → Location → Allow.

## 4. A live scan

1. Point the camera at a label (for example E-4472). It reads the QR and fills the code box; the camera closes.
2. Optional: **Photo of the seal** → take a photo.
3. Tap **Record scan**. The result card shows the packet, **Seal signature valid**, which checkpoint it was recorded against, and any alerts it raised.
4. On the laptop, the SealChain map shows the scan within a few seconds (Custody → SealChain map, pick the packet; the scan list says when it happened).

## 5. An offline scan, then sync

1. **Leave the scanner page open.** Do not reload it while offline: the page is not cached for offline use, so a reload without a connection shows Chrome's offline page.
2. Turn **mobile data off** (and Wi-Fi off, if it is on). The header changes to **Offline**.
3. The location fix keeps working without data (GPS needs no internet; accuracy may be worse for a minute).
4. Scan a label as before and tap **Record scan**. The page says **"No connection: scan saved on this phone and will be sent automatically."** and the header shows **1 waiting to sync**. Photos up to about 1 MB are kept with it; bigger ones are dropped, and the page says so.
5. Optionally scan another label, or walk somewhere else first.
6. Turn mobile data back on. Within a few seconds the page sends the queued scans, oldest first, and says **"N queued scans sent."**; "waiting to sync" disappears.
7. On the laptop, the scan list for that packet shows the scan **at the time it was made** (the phone's time), **received at** the sync time, and **Synced from offline** if it waited more than two minutes. Alerts are judged by when the scan happened, so two offline scans made far apart and synced together are not flagged as a copied QR. If the phone's clock was badly wrong (more than 12 hours behind, or ahead), the server uses the receive time and shows **Device time not trusted**.

## If something goes wrong

| What you see | What to do |
|---|---|
| The tunnel window shows no https address | The laptop has no internet, or cloudflared was blocked by a firewall. Try another network (a phone hotspot works). |
| The page opens but login fails | The API window on the laptop closed. Restart `run_local.ps1`, keep the tunnel running. |
| "Getting location…" never changes | Location is off for Android or for Chrome (step 3.4), or the page is on http instead of https. |
| The camera does not open | Camera permission blocked (step 3.3), or another app is using the camera. You can still paste the code printed under the QR. |
| "Blocked request. This host is not allowed" | Vite must accept the tunnel host; it does in `frontend/vite.config.ts` (`server.allowedHosts`). Pull the latest code. |
| A scan raises **Scanned in the wrong place** | The phone's location is far from that packet's checkpoint. That is correct behaviour: use labels for the centre you are near, or show it as a demo of the rule. |
| Queued scans never send | Check the header says Online. Reloading while offline loses the page, but not the queue: it is kept in the phone's browser storage and sends the next time `/scan` is open and online. |
