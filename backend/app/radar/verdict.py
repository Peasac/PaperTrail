"""Real-or-fake verdict (guide 8.5). Owner: P3."""

from __future__ import annotations

from app.radar.match import Match


def verdict(
    matches: list[Match], th: dict[str, float], booklet_ok: bool, typography: bool = False
) -> tuple[str, str]:
    """("real" | "not_our_paper" | "inconclusive", reason in plain words)."""
    decoys = [m for m in matches if m.is_decoy_hit]
    strong = [
        m for m in matches if m.similarity >= th["strong"] and m.guessability <= th["guess_max"]
    ]
    specific = [m for m in matches if m.guessability <= th["guess_max"]]
    if booklet_ok:
        return "real", "A valid signed booklet QR was decoded: this is a page of our printed paper."
    if typography:
        return "real", (
            "The page's hidden typography pattern matches one of our booklets: "
            "this is a page of our printed paper."
        )
    if decoys:
        return (
            "real",
            f"Contains {len(decoys)} decoy question(s) that never appear on a real paper.",
        )
    if len(strong) >= 3:
        return "real", (
            f"{len(strong)} strong matches to our questions that are not close to public material."
        )
    if not specific:
        if matches:
            return "not_our_paper", (
                f"{len(matches)} items resemble our questions, but all are close to public "
                "guide-book "
                "material: generic questions anyone could write."
            )
        return "not_our_paper", "No item matches our question bank."
    return "inconclusive", (
        f"{len(specific)} specific match(es), fewer than the 3 needed to call it real."
    )
