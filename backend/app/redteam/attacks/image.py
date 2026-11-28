"""Image attacks: phone photo and screenshot."""

from __future__ import annotations

import random

from app.redteam.artifact import Artifact


def phone_photo(a: Artifact, rng: random.Random) -> Artifact:
    """Perspective warp, blur, brightness change, JPEG 60, long side 1280 (what chat apps do)."""
    import cv2
    import numpy as np

    if a.image is None:
        raise ValueError("phone photo needs an image")
    img = cv2.imdecode(np.frombuffer(a.image, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("unreadable image")
    h, w = img.shape[:2]
    j = lambda s: rng.uniform(0, s)  # noqa: E731
    src = np.array([[0, 0], [w, 0], [w, h], [0, h]], dtype=np.float32)
    dst = np.array(
        [
            [j(0.04 * w), j(0.03 * h)],
            [w - j(0.04 * w), j(0.04 * h)],
            [w - j(0.03 * w), h - j(0.03 * h)],
            [j(0.03 * w), h - j(0.04 * h)],
        ],
        dtype=np.float32,
    )
    img = cv2.warpPerspective(
        img, cv2.getPerspectiveTransform(src, dst), (w, h), borderValue=(120, 115, 105)
    )
    img = cv2.GaussianBlur(img, (3, 3), rng.uniform(0.4, 0.9))
    alpha, beta = rng.uniform(0.85, 1.1), rng.uniform(-25, 15)
    img = cv2.convertScaleAbs(img, alpha=alpha, beta=beta)
    # uneven light: darker towards one corner
    ys, xs = np.mgrid[0:h, 0:w]
    shade = 1 - 0.12 * ((xs / w) * rng.uniform(0.5, 1) + (ys / h) * rng.uniform(0.5, 1)) / 2
    img = np.clip(img * shade[..., None], 0, 255).astype(np.uint8)
    f = 1280 / max(h, w)
    img = cv2.resize(img, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 60])
    assert ok
    return a.with_(image=bytes(buf), note="phone photo: warp, blur, light, JPEG 60, 1280 px")


def screenshot(a: Artifact, rng: random.Random) -> Artifact:
    import cv2
    import numpy as np

    if a.image is None:
        raise ValueError("screenshot needs an image")
    img = cv2.imdecode(np.frombuffer(a.image, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("unreadable image")
    f = rng.uniform(0.7, 0.85)
    img = cv2.resize(img, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 75])
    assert ok
    return a.with_(image=bytes(buf), note="screenshot: resized, JPEG 75")
