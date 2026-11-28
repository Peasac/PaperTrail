"""Drive a van along an open trip, sending the same location pings the scanner's trip
mode sends. Use it to show driver tracking on the SealChain map.

    python scripts/drive.py                      # CT-02 drives C-06 normally to its centre
    python scripts/drive.py --scenario stop      # parks half way for 20 min: "stopped" alert
    python scripts/drive.py --scenario detour    # swings 4 km off the route: "off route"
    python scripts/drive.py --scenario dark      # phone goes silent half way: "tracking lost"
    python scripts/drive.py C-04 --fast 0        # real time, no demo-clock fast-forward

A trip opens when the driver scans the container out ("Leave warehouse"); the seeded
data already has C-04 and C-06 on the road with CT-02. By default each tick moves the
demo clock forward (--fast seconds of demo time per real second, admin login) so a
25-minute drive takes under a minute. The van stops at the destination; scan it in
with scripts/scan.py to end the trip.
"""

from __future__ import annotations

import argparse
import math
import os
import random
import sys
import time

import httpx

API = os.environ.get("PT_API", "http://localhost:8000/api")


def login(role: str, code: str | None = None) -> dict[str, str]:
    body = {"role": role} | ({"user_code": code} if code else {})
    r = httpx.post(f"{API}/auth/login", json=body, timeout=10)
    r.raise_for_status()
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def curve(a: tuple[float, float], b: tuple[float, float], n: int, rng: random.Random):
    k = 111_320.0
    c = math.cos(math.radians(a[0]))
    dx, dy = (b[1] - a[1]) * k * c, (b[0] - a[0]) * k
    L = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / L, dx / L
    bend = rng.uniform(-400, 400)
    for i in range(n + 1):
        u = i / n
        off = bend * 4 * u * (1 - u)
        x = a[1] * k * c + u * dx + off * nx
        y = a[0] * k + u * dy + off * ny
        yield u, (y / k, x / (k * c)), (nx, ny, k, c)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("packet", nargs="?", default="C-06")
    ap.add_argument("--as", dest="driver", default="CT-02")
    ap.add_argument("--scenario", choices=["normal", "stop", "detour", "dark"], default="normal")
    ap.add_argument("--minutes", type=float, default=24, help="demo minutes for the drive")
    ap.add_argument("--every", type=float, default=30, help="demo seconds between pings")
    ap.add_argument(
        "--fast",
        type=float,
        default=30,
        help="demo seconds per real second (0: real time)",
    )
    args = ap.parse_args()

    drv = login("controller", args.driver)
    admin = login("admin") if args.fast > 0 else None
    trips = httpx.get(f"{API}/trips", params={"active_only": True}, headers=drv, timeout=10)
    trips.raise_for_status()
    trip = next((t for t in trips.json() if t["packet_id"] == args.packet), None)
    if trip is None:
        sys.exit(
            f"{args.driver} has no open trip with {args.packet}. A trip opens when the driver "
            "scans it out at a checkpoint towards another site."
        )
    a, b = (trip["from_lat"], trip["from_lng"]), (trip["to_lat"], trip["to_lng"])
    steps = max(int(args.minutes * 60 / args.every), 4)
    rng = random.Random(7)
    print(f"{args.driver} driving {args.packet}: {trip['from_name']} -> {trip['to_name']}")
    print(f"scenario {args.scenario}, {steps} pings, one every {args.every:.0f} s of demo time")

    def tick(demo_seconds: float) -> None:
        if admin is not None:
            r = httpx.post(
                f"{API}/demo/clock",
                json={"action": "advance", "minutes": demo_seconds / 60},
                headers=admin,
                timeout=30,
            )
            r.raise_for_status()
            for al in r.json().get("alerts_raised", []):
                print(f"  ALERT {al['severity']}: {al['message']}")
            time.sleep(demo_seconds / args.fast)
        else:
            time.sleep(demo_seconds)

    def ping(lat: float, lng: float) -> None:
        fix = {"lat": lat, "lng": lng, "accuracy_m": rng.uniform(6, 20)}
        r = httpx.post(
            f"{API}/trips/pings",
            json={"fixes": [fix], "packet_ids": [args.packet]},
            headers=drv,
            timeout=30,
        )
        r.raise_for_status()
        for al in r.json()["alerts_raised"]:
            print(f"  ALERT {al['severity']}: {al['message']}")

    half = steps // 2
    for i, (u, (lat, lng), (nx, ny, k, c)) in enumerate(curve(a, b, steps, rng)):
        if args.scenario == "detour" and 0.35 < u < 0.75:
            off = 4000 * math.sin(math.pi * (u - 0.35) / 0.4)
            lat, lng = lat + off * ny / k, lng + off * nx / (k * c)
        ping(lat + rng.uniform(-0.0001, 0.0001), lng + rng.uniform(-0.0001, 0.0001))
        print(f"  ping {i + 1}/{steps + 1} at {u:.0%} of the way")
        if i == half and args.scenario == "stop":
            print("  parked for 20 min")
            for _ in range(int(20 * 60 / args.every)):
                tick(args.every)
                ping(
                    lat + rng.uniform(-0.0002, 0.0002),
                    lng + rng.uniform(-0.0002, 0.0002),
                )
        if i == half and args.scenario == "dark":
            print("  phone silent for 12 min")
            for _ in range(int(12 * 60 / args.every)):
                tick(args.every)
            print("  stopping here: the phone never came back")
            return
        if i < steps:
            tick(args.every)
    print(
        f"Arrived near {trip['to_name']}. Scan it in to end the trip:\n"
        f"  python scripts/scan.py {args.packet} --as {args.driver}"
    )


if __name__ == "__main__":
    main()
