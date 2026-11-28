"""Synthetic dataset generator (seeded). Owner: P2 (built by P1). SYNTHETIC ONLY.

    python data/generate.py --seed 42

Writes
  data/seeds/bank.json       300 questions in 150 families (+ variants) and 24 decoys
  data/seeds/insiders.json   block assignments, 14 days of sessions and access events,
                             rough sheets (relative times: minutes before the seed run)
  data/public_corpus/corpus.json   80 generic textbook-style questions (guessability)

Users and sites come from data/cast.json; the physical chain is P1's (seals/generator.py).
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import hindi  # noqa: E402
import qbank  # noqa: E402

ROOT = Path(__file__).resolve().parent
SUBJECTS = {"Physics": "PHY", "Chemistry": "CHE", "Biology": "BIO"}
FAMILIES_PER_SUBJECT = 50
BLOCK_FAMILIES = 3  # a block holds 3 families = 6 questions (17 blocks; the last has 2 families)
CAST = json.loads((ROOT / "cast.json").read_text(encoding="utf-8"))

# Who has seen which blocks (block numbers per subject, 1..17). The bank was built
# over several cycles, so most blocks were set by people who are no longer insiders;
# today's insiders each hold at most 3 blocks (9 families = 20% of a 180-mark paper,
# the exposure cap). T-07 is at the cap, so a 4th Chemistry block is refused live.
ASSIGN: list[tuple[str, str, str, list[int]]] = [
    ("S-01", "set", "Physics", [1, 2, 3]),
    ("S-04", "set", "Physics", [4, 5, 6]),
    ("S-02", "set", "Chemistry", [1, 2, 3]),
    ("S-03", "set", "Biology", [1, 2, 3]),
    ("M-01", "moderate", "Physics", [2, 5, 7]),
    ("M-02", "moderate", "Chemistry", [1, 2, 4]),
    ("M-03", "moderate", "Biology", [2, 3, 4]),
    ("T-01", "translate", "Physics", [3, 6, 8]),
    ("T-02", "translate", "Biology", [5, 6, 7]),
    ("T-07", "translate", "Chemistry", [5, 6, 7]),
]
# stage windows: days before the seed run (start, end)
WINDOWS = {"set": (14, 8), "moderate": (9, 4), "translate": (6, -1)}  # translation runs to exam eve
ROLE_DWELL_S = {"set": 110, "moderate": 70, "translate": 85}


def build_bank(rng: random.Random) -> list[dict[str, Any]]:
    questions: list[dict[str, Any]] = []
    for subject, prefix in SUBJECTS.items():
        families: list[
            tuple[str, Any, Any, int]
        ] = []  # (kind, template/table, form/row, difficulty)
        if subject == "Physics":
            for t in qbank.PHYSICS:
                families += [("num", t, f, t.difficulty) for f in t.forms]
        elif subject == "Chemistry":
            for t in qbank.CHEM_NUMERIC:
                families += [("num", t, f, t.difficulty) for f in t.forms]
            for ft in qbank.CHEM_FACTS:
                families += [("fact", ft, i, ft.difficulty) for i in range(len(ft.rows))]
        else:
            for ft in qbank.BIO_FACTS:
                families += [("fact", ft, i, ft.difficulty) for i in range(len(ft.rows))]
            for t in qbank.BIO_NUMERIC:
                families += [("num", t, f, t.difficulty) for f in t.forms]
        families = families[:FAMILIES_PER_SUBJECT]
        assert len(families) == FAMILIES_PER_SUBJECT, (subject, len(families))
        rng.shuffle(families)  # mix topics across blocks

        for fi, (kind, src, item, diff) in enumerate(families, start=1):
            fam_id = f"{prefix}-F{fi:02d}"
            block = (fi - 1) // BLOCK_FAMILIES + 1
            if kind == "num":
                ctxs = rng.sample(src.contexts, 2)
                for qi, ctx in enumerate(ctxs):
                    k = 3 if diff >= 3 else 2
                    versions: list[dict[str, Any]] = []
                    for _ in range(60):  # versions must differ (same numbers = no information)
                        v = qbank.make_numeric(item, ctx, rng)
                        if all(v["text"] != w["text"] and v["options"][v["answer"]] != w["options"][w["answer"]] for w in versions):
                            versions.append(v)
                        if len(versions) == k:
                            break
                    questions.append(
                        _question(prefix, subject, src.topic, fam_id, block, diff, rng, versions)
                    )
            else:
                for forward in (True, False):
                    v = qbank.make_fact(src, item, forward, rng)
                    questions.append(
                        _question(prefix, subject, src.topic, fam_id, block, diff, rng, [v])
                    )
    for subject, prefix in SUBJECTS.items():
        for i, q in enumerate([q for q in questions if q["subject"] == subject], start=1):
            q["code"] = f"{prefix}-{i:03d}"
    return questions


def _question(prefix, subject, topic, fam, block, diff, rng, versions) -> dict[str, Any]:  # type: ignore[no-untyped-def]
    d = max(1, min(5, diff + rng.choice([-1, 0, 0, 0, 1])))
    for v in versions:
        v.pop("params", None)
    return {
        "subject": subject,
        "topic": topic,
        "family_id": fam,
        "block_id": f"{prefix}-B{block:02d}",
        "difficulty": d,
        "marks": 4,
        "is_decoy": False,
        "decoy_owner": None,
        "created_by": None,
        "variants": versions,  # index 0 is the canonical version candidates get
    }


def build_decoys(rng: random.Random) -> list[dict[str, Any]]:
    insiders = [
        u for u in CAST["users"] if u["role"] in ("setter", "moderator", "translator", "printer")
    ]
    out: list[dict[str, Any]] = []
    n = 0
    for u in insiders:
        subject = u["subject"] or "Physics"
        templates = {
            "Physics": qbank.PHYSICS,
            "Chemistry": qbank.CHEM_NUMERIC,
            "Biology": qbank.BIO_NUMERIC,
        }[subject]
        for _ in range(2):
            n += 1
            # a decoy reads like any other question of its subject (so nobody can spot
            # it); it is unique to its owner and never eligible for a paper
            t = rng.choice(templates)
            form = rng.choice(t.forms)
            ctx = rng.choice(t.contexts)
            v = qbank.make_numeric(form, ctx, rng)
            v.pop("params", None)
            out.append(
                {
                    "code": f"DEC-{n:02d}",
                    "subject": subject,
                    "topic": t.topic,
                    "family_id": f"DEC-F{n:02d}",
                    "block_id": None,
                    "difficulty": t.difficulty,
                    "marks": 4,
                    "is_decoy": True,
                    "decoy_owner": u["code"],
                    "created_by": None,
                    "variants": [v],
                }
            )
    return out


def build_insider_activity(rng: random.Random, bank: list[dict[str, Any]]) -> dict[str, Any]:
    by_block: dict[str, list[str]] = {}
    for q in bank:
        by_block.setdefault(q["block_id"], []).append(q["code"])
    assignments, sessions, rough = [], [], []
    users = {u["code"]: u for u in CAST["users"]}
    devices: dict[str, list[str]] = {}

    for code, stage, subject, blocks in ASSIGN:
        prefix = SUBJECTS[subject]
        start, end = WINDOWS[stage]
        for b in blocks:
            assignments.append(
                {
                    "user": code,
                    "stage": stage,
                    "subject": subject,
                    "block_id": f"{prefix}-B{b:02d}",
                    "window_start_min": -start * 1440,
                    "window_end_min": -end * 1440 + 18 * 60,
                }
            )
        if stage == "set":
            for b in blocks:
                for qc in by_block[f"{prefix}-B{b:02d}"]:
                    next(q for q in bank if q["code"] == qc)["created_by"] = code
        devices[code] = [f"{code.lower()}-desk"]
        seen = [qc for b in blocks for qc in by_block[f"{prefix}-B{b:02d}"]]
        room = {
            "set": "Setting Room A",
            "moderate": "Setting Room B",
            "translate": "Translation Room",
        }[stage]
        planted = code == "T-07"
        for day in range(start, max(end, 1) - 1, -1):
            n_sessions = rng.choice([1, 1, 2])
            for s in range(n_sessions):
                hour = rng.uniform(9.5, 16.5) + s * 1.5
                night = (code == "M-02" and rng.random() < 0.3) or (planted and day in (3, 2))
                if night:
                    hour = rng.uniform(21, 23.5)  # honest night owl, or the planted pattern
                # minutes before the seed run (IST working hours; seed is "now")
                start_min = -(day * 1440) + int((hour - 12) * 60)
                device = devices[code][0]
                if code == "T-01" and day <= 3:
                    device = "t-01-laptop-new"  # a harmless device swap
                n_views = rng.randint(4, 10)
                views = []
                t = start_min
                for _ in range(n_views):
                    qc = rng.choice(seen)
                    base = ROLE_DWELL_S[stage]
                    dwell = rng.lognormvariate(0, 0.35) * base
                    if planted and day in (4, 3, 2):
                        dwell *= 4  # long dwell on the paper
                    views.append(
                        {
                            "q": qc,
                            "action": "view" if stage != "translate" else "translate",
                            "dwell_ms": int(dwell * 1000),
                            "at_min": t,
                            "allowed": True,
                        }
                    )
                    t += max(1, int(dwell / 60) + 1)
                if planted and day in (3, 2):
                    others = [
                        b for b in by_block if b.startswith("CHE") and int(b[-2:]) in (1, 2, 3, 4)
                    ]
                    for blk in rng.sample(others, 3):
                        views.append(
                            {
                                "q": by_block[blk][0],
                                "action": "view",
                                "dwell_ms": 0,
                                "at_min": t,
                                "allowed": False,
                                "reason": "outside assigned blocks",
                            }
                        )
                        t += 1
                    views.append(
                        {
                            "q": rng.choice(seen),
                            "action": "export_attempt",
                            "dwell_ms": 0,
                            "at_min": t,
                            "allowed": False,
                            "reason": "export is not allowed",
                        }
                    )
                sessions.append(
                    {
                        "user": code,
                        "device": device,
                        "room": room,
                        "start_min": start_min,
                        "end_min": t + 2,
                        "views": views,
                    }
                )
        issued = rng.randint(2, 5) if not planted else 6
        returned = issued if not planted else 4
        for i in range(issued):
            rough.append(
                {
                    "user": code,
                    "serial": f"RS-{code}-{i + 1:02d}",
                    "issued_min": -(start * 1440) - 180 + i,
                    "returned": i < returned,
                }
            )
    return {
        "assignments": assignments,
        "sessions": sessions,
        "rough_sheets": rough,
        "users": list(users),
    }


# Generic textbook-style questions, worded by us, standing in for public material
# (guide books, past-paper style). A leaked question close to these is weak evidence.
CORPUS_TEXT = [
    "Calculate the acceleration of a body whose velocity changes from 0 to 20 m/s in 5 seconds.",
    "A body starting from rest moves with uniform acceleration. Find the distance covered in a given time.",
    "An object is dropped from a height. Find the time it takes to reach the ground (g = 10 m/s²).",
    "State Newton's second law of motion and find the force needed to accelerate a 10 kg mass at 2 m/s².",
    "Define momentum. Find the momentum of a body of mass 2 kg moving at 5 m/s.",
    "Find the work done when a force of 10 N moves a body through 5 m in the direction of the force.",
    "Calculate the kinetic energy of a body of mass 4 kg moving with a velocity of 3 m/s.",
    "Find the potential energy of a 5 kg object raised to a height of 10 m.",
    "A potential difference of 12 V is applied across a resistor of 4 ohm. Find the current.",
    "Find the equivalent resistance of two resistors of 6 ohm and 3 ohm connected in parallel.",
    "Calculate the power of an electric bulb that draws 0.5 A from a 220 V supply.",
    "How much charge flows through a conductor when a current of 2 A flows for 10 s?",
    "Calculate the heat required to raise the temperature of 1 kg of water by 10 °C.",
    "Find the pressure exerted by a force of 100 N acting on an area of 2 square metres.",
    "A wave has a frequency of 100 Hz and a wavelength of 2 m. Find its speed.",
    "Find the power of a convex lens of focal length 50 cm.",
    "State Hooke's law and find the extension of a spring of constant 100 N/m under a load of 10 N.",
    "State the principle of moments with an example of a balanced lever.",
    "Find the speed of a body moving in a circle of radius 7 m that completes one round in 22 s.",
    "Calculate the efficiency of a machine whose output is 80 J for an input of 100 J.",
    "Calculate the number of moles in 18 g of water.",
    "What is the mass of one mole of carbon dioxide?",
    "Find the molarity of a solution containing 4 g of sodium hydroxide in 1 litre of solution.",
    "What volume does one mole of any gas occupy at STP?",
    "What is the pH of a solution whose hydrogen ion concentration is 0.001 mol per litre?",
    "Find the percentage of carbon in methane.",
    "Define half-life of a radioactive substance.",
    "Calculate the mass of carbon dioxide formed when 12 g of carbon burns completely.",
    "Write the chemical symbols of sodium, potassium and iron.",
    "Name the functional group present in ethanol.",
    "What is the chemical name of baking soda? Give one use.",
    "How will you test for the presence of carbon dioxide gas?",
    "Name the group of elements known as halogens and give their group number.",
    "What is the common name of calcium oxychloride?",
    "Which gas burns with a pop sound?",
    "What is the chemical name of plaster of Paris?",
    "Name the functional group present in acetic acid.",
    "What are noble gases? Why are they unreactive?",
    "What are transition elements?",
    "What is the chemical symbol of silver?",
    "Which organelle is known as the powerhouse of the cell?",
    "Name the cell organelle where proteins are made.",
    "Where does photosynthesis take place in a plant cell?",
    "What is the function of lysosomes? Why are they called suicide bags?",
    "Name the hormone that controls blood sugar and the gland that makes it.",
    "Which gland secretes thyroxine?",
    "Name the hormone released in emergencies by the adrenal gland.",
    "Which disease is caused by the deficiency of vitamin C?",
    "Name the disease caused by a lack of vitamin D in children.",
    "Deficiency of which vitamin causes night blindness?",
    "Name the enzyme present in saliva and the food it acts on.",
    "Which enzyme digests proteins in the stomach?",
    "What is the role of xylem in plants?",
    "What is the function of phloem?",
    "What are stomata? Give their function.",
    "What is the function of red blood cells?",
    "What is the role of platelets in our blood?",
    "Name the structural and functional unit of the kidney.",
    "Where does gas exchange take place in the lungs?",
    "Which organism causes malaria?",
    "Tuberculosis is caused by which type of microorganism?",
    "Give the phenotypic ratio of a monohybrid cross in the F2 generation.",
    "What is the phenotypic ratio of a dihybrid cross in the F2 generation?",
    "Define cardiac output.",
    "How is the magnification of a drawing calculated?",
    "Name a disease caused by a virus.",
    "What does a meristem do in a plant?",
    "What is the function of white blood cells?",
    "Which part of the cell contains DNA?",
    "What is the function of the Golgi apparatus?",
    "Name the hormone made by the testes.",
    "Which vitamin helps in blood clotting?",
    "What is the role of root hairs?",
    "Name the enzyme that breaks down fats.",
    "What is plasma? Give its function.",
    "Name the disease caused by a fungus that affects the skin.",
    "Which hormone is secreted by the pineal gland?",
    "Calculate the speed of light in a medium of refractive index 1.5.",
    "Find the weight of a 10 kg body on a planet where g is 4 m/s².",
    "A car travels 120 km in 2 hours. Find its average speed.",
]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    bank = build_bank(rng)
    decoys = build_decoys(rng)
    activity = build_insider_activity(rng, bank)
    # Hindi versions of what translators handle (after all random draws: no effect on the bank)
    t_users = {x["user"] for x in activity["assignments"] if x["stage"] == "translate"}
    t_blocks = {x["block_id"] for x in activity["assignments"] if x["stage"] == "translate"}
    n_hi, missed = hindi.translate(bank, t_blocks, qbank)
    n_hi_d, missed_d = hindi.translate_decoys(decoys, t_users, qbank)
    seeds = ROOT / "seeds"
    seeds.mkdir(exist_ok=True)
    (seeds / "bank.json").write_text(
        json.dumps({"seed": a.seed, "questions": bank + decoys}, ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    (seeds / "insiders.json").write_text(
        json.dumps({"seed": a.seed, **activity}, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    corpus_dir = ROOT / "public_corpus"
    corpus_dir.mkdir(exist_ok=True)
    assert len(CORPUS_TEXT) == 80, len(CORPUS_TEXT)
    (corpus_dir / "corpus.json").write_text(
        json.dumps(
            [{"id": f"PUB-{i + 1:03d}", "text": t} for i, t in enumerate(CORPUS_TEXT)],
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
    )
    n_var = sum(1 for q in bank if len(q["variants"]) > 1)
    views = sum(len(s["views"]) for s in activity["sessions"])
    print(
        f"bank: {len(bank)} questions in {len({q['family_id'] for q in bank})} families, "
        f"{n_var} with numeric variants, {len(decoys)} decoys"
    )
    print(
        f"insiders: {len(activity['assignments'])} block assignments, {len(activity['sessions'])} sessions, "
        f"{views} access events, {len(activity['rough_sheets'])} rough sheets"
    )
    print(f"hindi: {n_hi} questions and {n_hi_d} decoys translated; not translated: {missed + missed_d}")
    print("public corpus: 80 questions")


if __name__ == "__main__":
    main()
