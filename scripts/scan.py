"""Make a real seal scan through the API, the same request the phone page sends.

    python scripts/scan.py E-4471 --as O-02 --at C212            # open E-4471 at its centre
    python scripts/scan.py E-4471 --as O-02 --at C212 --off 2000 # 2 km away: wrong place
    python scripts/scan.py E-4471 --forge                        # retyped QR: invalid signature
    python scripts/scan.py C-04 --as CT-02 --at C214 --photo seal.jpg
    python scripts/scan.py E-4478 --code                         # just print the seal code

The packet's signed QR payload is read from the database (as if read off the label).
Until the /scan phone page lands, this is how to scan live during a demo.
"""

from __future__ import annotations

import argparse
import sys
from datetime import UTC, datetime
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from sqlalchemy import select  # noqa: E402

from app.db import models  # noqa: E402
from app.db.session import session_scope  # noqa: E402

ROLE = {"O": "official", "CT": "controller", "P": "printer"}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("packet")
    ap.add_argument(
        "--as", dest="user", default="O-01", help="scanner code: O-01..O-04, CT-01, P-01"
    )
    ap.add_argument(
        "--at", dest="site", default=None, help="site code (default: the packet's centre)"
    )
    ap.add_argument(
        "--off", type=float, default=0, help="metres north of the site (test wrong place)"
    )
    ap.add_argument("--forge", action="store_true", help="send a retyped QR (invalid signature)")
    ap.add_argument("--photo", type=Path, default=None)
    ap.add_argument("--api", default="http://localhost:8000/api")
    ap.add_argument(
        "--code", action="store_true", help="only print the signed seal code (to paste on /scan)"
    )
    a = ap.parse_args()

    with session_scope() as db:
        packet = db.get(models.Packet, a.packet)
        if packet is None:
            sys.exit(f"no packet {a.packet}")
        site = (
            db.scalar(select(models.Site).where(models.Site.code == a.site))
            if a.site
            else db.get(models.Site, packet.centre_site_id)
        )
        if site is None:
            sys.exit(f"no site {a.site}")
        qr, lat, lng = packet.qr_payload, site.lat + a.off / 111_320, site.lng
    if a.forge:
        qr = qr[:-2] + ("AA" if not qr.endswith("AA") else "BB")
    if a.code:
        print(qr)
        return

    role = ROLE[a.user.split("-")[0]]
    tok = httpx.post(f"{a.api}/auth/login", json={"role": role, "user_code": a.user}).json()
    headers = {"Authorization": f"Bearer {tok['access_token']}"}
    files = {"photo": (a.photo.name, a.photo.read_bytes())} if a.photo else None
    r = httpx.post(
        f"{a.api}/scans",
        headers=headers,
        files=files,
        data={
            "qr_payload": qr,
            "lat": str(lat),
            "lng": str(lng),
            "accuracy_m": "12",
            "device_time": datetime.now(UTC).isoformat(),
            "device_id": f"laptop-{a.user.lower()}",
        },
    )
    r.raise_for_status()
    out = r.json()
    cp = out["checkpoint_name"] or (
        "none (route already complete)" if out["sig_valid"] else "none (QR not verified)"
    )
    print(
        f"{a.packet} scanned by {a.user} at {site.code}: "
        f"{'signature OK' if out['sig_valid'] else 'SIGNATURE INVALID'}, "
        f"checkpoint: {cp}"
    )
    for al in out["alerts_raised"]:
        print(f"  [{al['severity'].upper()}] {al['message']}")
    if not out["alerts_raised"]:
        print("  no alerts")


if __name__ == "__main__":
    main()
