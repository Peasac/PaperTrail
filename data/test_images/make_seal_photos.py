"""Make test photos of seal labels (as if taken with a phone) for scanner tests.

    python data/test_images/make_seal_photos.py E-4471 E-4472

Each photo is a printed label (QR + packet code) on brown envelope paper, slightly
rotated, with uneven light and grain. The QR carries the packet's real signed
payload, so html5-qrcode / OpenCV can read it.
"""

from __future__ import annotations

import random
import sys
from pathlib import Path

import qrcode
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))

from app.db import models  # noqa: E402
from app.db.session import session_scope  # noqa: E402

OUT = Path(__file__).resolve().parent


def photo(packet_id: str, payload: str, seed: int) -> Path:
    rng = random.Random(seed)
    w, h = 1280, 960
    img = Image.new("RGB", (w, h), (166, 128, 92))  # kraft envelope
    px = img.load()
    for _ in range(60_000):  # paper grain
        x, y = rng.randrange(w), rng.randrange(h)
        d = rng.randint(-14, 14)
        r, g, b = px[x, y]
        px[x, y] = (max(0, r + d), max(0, g + d), max(0, b + d))
    label = Image.new("RGB", (620, 360), (244, 240, 232))
    q = qrcode.make(payload, box_size=9, border=2).get_image().convert("RGB").resize((300, 300))
    label.paste(q, (24, 30))
    draw = ImageDraw.Draw(label)
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 46)
        small = ImageFont.truetype("DejaVuSans.ttf", 22)
    except OSError:
        font = small = ImageFont.load_default()
    draw.text((345, 60), packet_id, fill=(41, 9, 7), font=font)
    draw.text((345, 130), "Envelope", fill=(87, 71, 58), font=small)
    draw.text((345, 300), "Scan at every hand-off", fill=(87, 71, 58), font=small)
    draw.rectangle([6, 6, 613, 353], outline=(87, 71, 58), width=2)
    label = label.rotate(rng.uniform(-9, 9), expand=True, fillcolor=(166, 128, 92))
    img.paste(label, ((w - label.width) // 2 + rng.randint(-60, 60), (h - label.height) // 2))
    shade = Image.new("L", (w, h))
    ImageDraw.Draw(shade).ellipse([-300, -200, w + 200, h + 400], fill=60)  # uneven light
    img = Image.composite(
        img, Image.new("RGB", (w, h), (40, 30, 22)), shade.point(lambda v: 255 - v // 2)
    )
    img = img.filter(ImageFilter.GaussianBlur(0.8))
    path = OUT / f"seal-{packet_id}.jpg"
    img.save(path, "JPEG", quality=82)
    return path


def main() -> None:
    ids = sys.argv[1:] or ["E-4471", "E-4472", "C-04"]
    with session_scope() as db:
        for i, pid in enumerate(ids):
            p = db.get(models.Packet, pid)
            if p is None:
                print(f"skip {pid}: not found")
                continue
            print("wrote", photo(pid, p.qr_payload, i))


if __name__ == "__main__":
    main()
