"""Every Red Team attack, with its label and what it can target. Owner: P3."""

from __future__ import annotations

from dataclasses import dataclass

TARGETS_BOTH = ["insider_copy", "booklet"]


@dataclass(frozen=True)
class AttackInfo:
    name: str
    label: str
    description: str
    targets: list[str]
    image: bool  # needs OCR (slower in Monte Carlo)


ATTACKS: dict[str, AttackInfo] = {
    a.name: a
    for a in [
        AttackInfo(
            "phone_photo",
            "Phone photo",
            "Perspective warp, blur, uneven light, JPEG 60, resized to 1280 px.",
            TARGETS_BOTH,
            True,
        ),
        AttackInfo(
            "screenshot", "Screenshot", "Resized and recompressed as JPEG.", TARGETS_BOTH, True
        ),
        AttackInfo(
            "retype",
            "Retype",
            "Typed out as plain text: every image mark is lost.",
            TARGETS_BOTH,
            False,
        ),
        AttackInfo(
            "handwrite",
            "Handwrite from memory",
            "About 12 questions written by hand: numbers kept, words dropped, "
            "options forgotten, order shuffled.",
            ["insider_copy"],
            True,
        ),
        AttackInfo(
            "paraphrase",
            "Paraphrase",
            "Questions reworded with a rule set; numbers kept.",
            ["insider_copy"],
            False,
        ),
        AttackInfo(
            "hindi",
            "Hindi copy",
            "A translator's Hindi version, about 12 questions retyped in shuffled order.",
            ["insider_copy"],
            False,
        ),
        AttackInfo(
            "mix",
            "Two insiders mix copies",
            "Questions taken alternately from two insiders' copies.",
            ["insider_copy"],
            False,
        ),
        AttackInfo(
            "answer_key",
            "Answer key only",
            "Only question numbers and answer letters.",
            ["insider_copy"],
            False,
        ),
        AttackInfo(
            "dilute",
            "Dilute",
            "12 leaked questions hidden among 300 generic ones.",
            ["insider_copy"],
            False,
        ),
        AttackInfo(
            "edit_log",
            "Edit the log",
            "Change one ledger row directly in the database, then verify.",
            ["insider_copy", "booklet"],
            False,
        ),
    ]
}

MONTECARLO_DEFAULT = [
    "retype",
    "handwrite",
    "paraphrase",
    "mix",
    "answer_key",
    "dilute",
    "phone_photo",
]
