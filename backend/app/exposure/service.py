"""ExposureGuard service (module 1). Owner: P2.

Cross-module contracts (PLAN section 5) are `exposure_sets`, `behaviour_scores` and
`worst_exposure_pct`; the rest serves the module's own routes.

Exposure model: an insider has seen a question if they set it, if it sits in a
block they were assigned (any stage, any time), or if an allowed access event
shows them opening it. Decoys count for the one insider who saw them.
"""

from __future__ import annotations

import secrets
import statistics
import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import ledger
from app.core import clock
from app.core.config import settings
from app.core.security import INSIDER_ROLES, sha256_hex
from app.db import models
from app.exposure import schemas as xs

STAGE_FOR_ROLE = {
    "setter": "set",
    "moderator": "moderate",
    "translator": "translate",
    "printer": "print",
}
PAPER_QUESTIONS = 45  # demo paper length (guide 8.1); 4 marks each
MARKS_PER_QUESTION = 4
WORK_HOURS_IST = (8, 19)  # sessions starting outside 08:00-19:00 IST count as off-hours
IST = timedelta(hours=5, minutes=30)


# --------------------------------------------------------------------------- lookups


def users_by_id(db: Session) -> dict[uuid.UUID, models.User]:
    return {u.id: u for u in db.scalars(select(models.User))}


def insiders(db: Session) -> list[models.User]:
    return list(
        db.scalars(
            select(models.User)
            .where(models.User.role.in_(INSIDER_ROLES))
            .order_by(models.User.code)
        )
    )


def _block_questions(db: Session) -> dict[str, set[uuid.UUID]]:
    out: dict[str, set[uuid.UUID]] = defaultdict(set)
    for qid, block in db.execute(select(models.Question.id, models.Question.block_id)):
        if block:
            out[block].add(qid)
    return out


# --------------------------------------------------------------------------- contracts


def exposure_sets(db: Session) -> dict[str, set[uuid.UUID]]:
    """user_code -> question_ids that user has seen."""
    users = users_by_id(db)
    seen: dict[str, set[uuid.UUID]] = {
        u.code: set() for u in users.values() if u.role in INSIDER_ROLES
    }
    blocks = _block_questions(db)
    for qid, created_by, owner in db.execute(
        select(models.Question.id, models.Question.created_by, models.Question.decoy_owner_user_id)
    ):
        for uid in (created_by, owner):
            if uid in users:
                seen.setdefault(users[uid].code, set()).add(qid)
    for a in db.scalars(select(models.Assignment).where(models.Assignment.status != "blocked")):
        seen.setdefault(users[a.user_id].code, set()).update(blocks.get(a.block_id, set()))
    for uid, qid in db.execute(
        select(models.AccessEvent.user_id, models.AccessEvent.question_id).where(
            models.AccessEvent.allowed.is_(True), models.AccessEvent.question_id.is_not(None)
        )
    ):
        seen.setdefault(users[uid].code, set()).add(qid)
    return seen


def paper_shares(db: Session, paper: models.Paper) -> dict[str, float]:
    """user_code -> % of this paper's marks the insider has seen."""
    ids = {uuid.UUID(q) for q in paper.question_ids}
    marks: dict[uuid.UUID, int] = {
        qid: m
        for qid, m in db.execute(
            select(models.Question.id, models.Question.marks).where(models.Question.id.in_(ids))
        )
    }
    total = sum(marks.values()) or 1
    return {
        code: round(100 * sum(marks[q] for q in qs & ids) / total, 1)
        for code, qs in exposure_sets(db).items()
    }


def worst_exposure_pct(db: Session, paper_id: uuid.UUID) -> float:
    """Highest share of this paper's marks that any one insider has seen (for /summary)."""
    paper = db.get(models.Paper, paper_id)
    if paper is None:
        raise LookupError(f"no paper {paper_id}")
    shares = paper_shares(db, paper)
    return max(shares.values(), default=0.0)


# --------------------------------------------------------------------------- assignments


@dataclass
class Blocked:
    rule: str
    message: str
    projected_exposure_pct: float | None
    assignment: models.Assignment


def projected_pct(db: Session, user: models.User, extra_block: str | None) -> float:
    """Worst case before the paper exists (guide module 1): every family the insider
    has seen gets selected (a paper takes at most one question per family)."""
    seen = exposure_sets(db).get(user.code, set())
    if extra_block:
        seen = seen | _block_questions(db).get(extra_block, set())
    fams = set(
        db.scalars(
            select(models.Question.family_id).where(
                models.Question.id.in_(seen), models.Question.is_decoy.is_(False)
            )
        )
    )
    total = PAPER_QUESTIONS * MARKS_PER_QUESTION
    return round(100 * min(len(fams) * MARKS_PER_QUESTION, total) / total, 1)


def projections(db: Session) -> list[xs.InsiderProjection]:
    """Every insider's worst case before the paper exists (what the cap limits)."""
    held: dict[uuid.UUID, list[str]] = defaultdict(list)
    for a in db.scalars(select(models.Assignment).where(models.Assignment.status != "blocked")):
        held[a.user_id].append(a.block_id)
    return [
        xs.InsiderProjection(
            user_code=u.code,
            role=u.role,
            subject=u.subject,
            projected_pct=projected_pct(db, u, None),
            blocks=sorted(held.get(u.id, [])),
        )
        for u in insiders(db)
    ]


def create_assignment(
    db: Session,
    actor: models.User,
    user_code: str,
    stage: str,
    subject: str,
    block_id: str,
    window_start: datetime,
    window_end: datetime,
) -> tuple[models.Assignment, float] | Blocked:
    """Check the three rules; a refused assignment is kept with status `blocked` and
    an `exposure.assign_blocked` event, so the refusal itself is on the record."""
    user = db.scalar(select(models.User).where(models.User.code == user_code))
    if user is None or user.role not in INSIDER_ROLES:
        raise LookupError(f"{user_code} is not an insider")
    window_start, window_end = clock.to_utc(window_start), clock.to_utc(window_end)
    if window_end <= window_start:
        raise ValueError("window_end must be after window_start")
    block_qs = _block_questions(db).get(block_id)
    if not block_qs:
        raise LookupError(f"no block {block_id}")
    block_subject = db.scalar(
        select(models.Question.subject).where(models.Question.block_id == block_id).limit(1)
    )
    if block_subject != subject:
        raise ValueError(f"{block_id} is a {block_subject} block")

    row = models.Assignment(
        user_id=user.id,
        stage=stage,
        subject=subject,
        block_id=block_id,
        window_start=window_start,
        window_end=window_end,
        status="active",
    )
    rule: tuple[str, str] | None = None
    projected = projected_pct(db, user, block_id)
    if STAGE_FOR_ROLE.get(user.role) != stage:
        rule = (
            "role_separation",
            f"{user.code} is a {user.role}; they cannot take the {stage} stage.",
        )
    else:
        setters = set(
            db.scalars(
                select(models.Question.created_by).where(
                    models.Question.block_id == block_id, models.Question.created_by.is_not(None)
                )
            )
        )
        if stage != "set" and user.id in setters:
            rule = (
                "role_separation",
                f"{user.code} set questions in {block_id}, so they cannot {stage} it.",
            )
    if rule is None:
        for a in db.scalars(
            select(models.Assignment).where(
                models.Assignment.user_id == user.id, models.Assignment.status == "active"
            )
        ):
            ws, we = clock.to_utc(window_start), clock.to_utc(window_end)
            overlaps = clock.to_utc(a.window_start) < we and ws < clock.to_utc(a.window_end)
            if overlaps and a.subject != subject:
                rule = (
                    "window_overlap",
                    f"{user.code} already works on {a.subject} ({a.block_id}) in that window.",
                )
                break
            if overlaps and a.block_id == block_id:
                rule = ("window_overlap", f"{user.code} already holds {block_id} in that window.")
                break
    if rule is None and projected * 100 > settings.EXPOSURE_CAP_PCT * 100:
        rule = (
            "exposure_cap",
            f"This would let {user.code} know up to {projected:g}% of the final paper "
            f"(cap {settings.EXPOSURE_CAP_PCT}%).",
        )

    if rule is not None:
        row.status = "blocked"
        db.add(row)
        db.flush()
        ledger.append(
            db,
            actor.id,
            "exposure.assign_blocked",
            "assignment",
            str(row.id),
            {
                "user_id": str(user.id),
                "block_id": block_id,
                "stage": stage,
                "rule": rule[0],
                "projected_exposure_pct": projected,
            },
        )
        return Blocked(rule[0], rule[1], projected if rule[0] == "exposure_cap" else projected, row)
    db.add(row)
    db.flush()
    ledger.append(
        db,
        actor.id,
        "exposure.assign",
        "assignment",
        str(row.id),
        {
            "user_id": str(user.id),
            "block_id": block_id,
            "stage": stage,
            "projected_exposure_pct": projected,
        },
    )
    return row, projected


def assignment_schema(a: models.Assignment, users: dict[uuid.UUID, models.User]) -> xs.Assignment:
    return xs.Assignment(
        id=str(a.id),
        user_code=users[a.user_id].code,
        stage=a.stage,  # type: ignore[arg-type]
        subject=a.subject,
        block_id=a.block_id,
        window_start=a.window_start,
        window_end=a.window_end,
        status=a.status,  # type: ignore[arg-type]
        status_label=xs.ASSIGNMENT_STATUS_LABELS[a.status],
    )


def list_assignments(db: Session, user_code: str | None = None) -> list[xs.Assignment]:
    users = users_by_id(db)
    q = select(models.Assignment).order_by(
        models.Assignment.window_start, models.Assignment.block_id
    )
    if user_code:
        u = next((u for u in users.values() if u.code == user_code), None)
        if u is None:
            return []
        q = q.where(models.Assignment.user_id == u.id)
    return [assignment_schema(a, users) for a in db.scalars(q)]


def blocks_overview(db: Session) -> list[xs.BlockInfo]:
    """Every block with its subject and who holds it (for the assignment form)."""
    users = users_by_id(db)
    rows: dict[str, xs.BlockInfo] = {}
    for block, subject, _fam in db.execute(
        select(models.Question.block_id, models.Question.subject, models.Question.family_id).where(
            models.Question.block_id.is_not(None)
        )
    ):
        info = rows.setdefault(
            block,
            xs.BlockInfo(block_id=block, subject=subject, questions=0, families=0, holders=[]),
        )
        info.questions += 1
    fams: dict[str, set[str]] = defaultdict(set)
    for block, fam in db.execute(
        select(models.Question.block_id, models.Question.family_id).where(
            models.Question.block_id.is_not(None)
        )
    ):
        fams[block].add(fam)
    for b, info in rows.items():
        info.families = len(fams[b])
    for a in db.scalars(select(models.Assignment).where(models.Assignment.status != "blocked")):
        if a.block_id in rows:
            rows[a.block_id].holders.append(f"{users[a.user_id].code} ({a.stage})")
    return sorted(rows.values(), key=lambda b: b.block_id)


# --------------------------------------------------------------------------- sessions and access


def start_session(
    db: Session, user: models.User, device_label: str, room_id: uuid.UUID | None
) -> models.AccessSession:
    device = db.scalar(
        select(models.Device).where(
            models.Device.user_id == user.id, models.Device.label == device_label
        )
    )
    if device is None:
        device = models.Device(
            user_id=user.id,
            label=device_label,
            fingerprint_hash=sha256_hex(f"device:{device_label}".encode()),
            registered_at=clock.now(),
        )
        db.add(device)
        db.flush()
    if room_id is not None and db.get(models.Room, room_id) is None:
        raise LookupError("no such room")
    sess = models.AccessSession(
        user_id=user.id,
        device_id=device.id,
        room_id=room_id,
        token=secrets.token_hex(16),
        started_at=clock.now(),
    )
    db.add(sess)
    db.flush()
    ledger.append(
        db,
        user.id,
        "exposure.session_start",
        "session",
        str(sess.id),
        {"device_id": str(device.id), "room_id": str(room_id) if room_id else None},
    )
    return sess


def allowed_questions(db: Session, user: models.User, at: datetime | None = None) -> set[uuid.UUID]:
    """Questions this user may open right now: blocks with an active window, plus own items."""
    at = at or clock.now()
    blocks = _block_questions(db)
    ok: set[uuid.UUID] = set()
    for a in db.scalars(
        select(models.Assignment).where(
            models.Assignment.user_id == user.id, models.Assignment.status != "blocked"
        )
    ):
        if clock.to_utc(a.window_start) <= clock.to_utc(at) <= clock.to_utc(a.window_end):
            ok |= blocks.get(a.block_id, set())
    ok |= set(
        db.scalars(select(models.Question.id).where(models.Question.decoy_owner_user_id == user.id))
    )
    return ok


def record_access(
    db: Session,
    user: models.User,
    session_id: uuid.UUID,
    question_id: uuid.UUID,
    action: str,
    dwell_ms: int | None,
) -> models.AccessEvent:
    sess = db.get(models.AccessSession, session_id)
    if sess is None or sess.user_id != user.id:
        raise LookupError("no such session for this user")
    if db.get(models.Question, question_id) is None:
        raise LookupError("no such question")
    reason = None
    if action == "export_attempt":
        reason = "export is not allowed"
    elif question_id not in allowed_questions(db, user):
        reason = "outside assigned blocks or time window"
    ev = models.AccessEvent(
        session_id=session_id,
        user_id=user.id,
        question_id=question_id,
        action=action,
        allowed=reason is None,
        reason=reason,
        dwell_ms=dwell_ms,
        at=clock.now(),
    )
    db.add(ev)
    db.flush()
    ledger.append(
        db,
        user.id,
        "exposure.access",
        "question",
        str(question_id),
        {
            "session_id": str(session_id),
            "action": action,
            "allowed": reason is None,
            "dwell_ms": dwell_ms,
        },
    )
    return ev


# --------------------------------------------------------------------------- matrix and graph


def matrix(db: Session, paper_id: uuid.UUID | None) -> dict[str, Any]:
    seen = exposure_sets(db)
    out: dict[str, Any] = {
        "seen": {c: sorted(str(q) for q in qs) for c, qs in sorted(seen.items())}
    }
    if paper_id:
        paper = db.get(models.Paper, paper_id)
        if paper is None:
            raise LookupError("no such paper")
        out["paper_share"] = paper_shares(db, paper)
    return out


def graph(db: Session, user_code: str | None) -> dict[str, list[dict[str, Any]]]:
    """Person -> question -> session -> device -> room, exported for Cytoscape."""
    import networkx as nx

    users = users_by_id(db)
    g = nx.Graph()
    qinfo = {q.id: q for q in db.scalars(select(models.Question))}
    seen = exposure_sets(db)
    focus = {u.id for u in users.values() if u.code == user_code} if user_code else None
    for code, qs in seen.items():
        u = next(x for x in users.values() if x.code == code)
        if focus is not None and u.id not in focus:
            continue
        g.add_node(f"p:{code}", type="person", label=code, role=u.role)
        for q in qs:
            info = qinfo[q]
            g.add_node(
                f"q:{q}",
                type="question",
                label=info.code,
                subject=info.subject,
                decoy=info.is_decoy,
            )
            g.add_edge(f"p:{code}", f"q:{q}", type="seen")
    sessions = db.scalars(select(models.AccessSession))
    devices = {d.id: d for d in db.scalars(select(models.Device))}
    rooms = {r.id: r for r in db.scalars(select(models.Room))}
    for s in sessions:
        u = users[s.user_id]
        if focus is not None and u.id not in focus:
            continue
        sid = f"s:{s.id}"
        g.add_node(
            sid, type="session", label=clock.to_utc(s.started_at).strftime("%d %b %H:%M"), role=None
        )
        g.add_edge(f"p:{u.code}", sid, type="opened")
        if s.device_id in devices:
            d = devices[s.device_id]
            g.add_node(f"d:{d.id}", type="device", label=d.label)
            g.add_edge(sid, f"d:{d.id}", type="on")
        if s.room_id in rooms:
            r = rooms[s.room_id]
            g.add_node(f"r:{r.id}", type="room", label=r.name)
            g.add_edge(sid, f"r:{r.id}", type="in")
    nodes = [
        {"id": n, **{k: v for k, v in d.items() if v is not None}} for n, d in g.nodes(data=True)
    ]
    edges = [{"source": a, "target": b, "type": d["type"]} for a, b, d in g.edges(data=True)]
    return {"nodes": nodes, "edges": edges}


# --------------------------------------------------------------------------- rough sheets


def issue_rough(db: Session, actor: models.User, user_code: str, count: int) -> list[str]:
    user = db.scalar(select(models.User).where(models.User.code == user_code))
    if user is None:
        raise LookupError(f"no user {user_code}")
    if not 1 <= count <= 50:
        raise ValueError("count must be between 1 and 50")
    existing = set(db.scalars(select(models.RoughSheet.serial)))
    serials: list[str] = []
    n = 1
    while len(serials) < count:
        s = f"RS-{user.code}-{n:02d}"
        if s not in existing:
            serials.append(s)
        n += 1
    for s in serials:
        db.add(models.RoughSheet(serial=s, issued_to=user.id, issued_at=clock.now()))
    db.flush()
    for s in serials:
        ledger.append(
            db, actor.id, "exposure.rough_issue", "rough_sheet", s, {"user_id": str(user.id)}
        )
    return serials


def return_rough(
    db: Session, actor: models.User, user_code: str, serials: list[str]
) -> tuple[int, list[str], models.Alert | None]:

    user = db.scalar(select(models.User).where(models.User.code == user_code))
    if user is None:
        raise LookupError(f"no user {user_code}")
    out = list(
        db.scalars(
            select(models.RoughSheet).where(
                models.RoughSheet.issued_to == user.id, models.RoughSheet.returned_at.is_(None)
            )
        )
    )
    given = set(serials)
    returned = 0
    for r in out:
        if r.serial in given:
            r.returned_at = clock.now()
            returned += 1
            ledger.append(
                db,
                actor.id,
                "exposure.rough_return",
                "rough_sheet",
                r.serial,
                {"user_id": str(user.id)},
            )
    missing = sorted(r.serial for r in out if r.serial not in given)
    alert = None
    if missing:
        alert = mismatch_alert(db, user, missing)
    return returned, missing, alert


def mismatch_alert(db: Session, user: models.User, missing: list[str]) -> models.Alert:
    from app.seals.alerts import raise_alert

    return raise_alert(
        db,
        "rough_sheet_mismatch",
        "amber",
        f"Rough sheets not returned by {user.code}: {', '.join(missing)}. "
        "Count them before anyone leaves.",
        user_id=user.id,
        dedupe_key=f"rough:{user.code}:{','.join(missing)}",
    )


def rough_status(db: Session, user_code: str | None = None) -> list[xs.RoughSheet]:
    users = users_by_id(db)
    q = select(models.RoughSheet).order_by(models.RoughSheet.serial)
    rows = []
    for r in db.scalars(q):
        code = users[r.issued_to].code
        if user_code and code != user_code:
            continue
        rows.append(
            xs.RoughSheet(
                serial=r.serial,
                user_code=code,
                issued_at=r.issued_at,
                returned_at=r.returned_at,
                status="returned" if r.returned_at else "out",
                status_label="Returned" if r.returned_at else "Not returned",
            )
        )
    return rows


# --------------------------------------------------------------------------- behaviour


def _features(db: Session) -> tuple[dict[str, dict[str, float]], list[tuple[str, list[float]]]]:
    """Per-user totals (shown in the UI) and per-user-day rows (fed to the model)."""
    users = users_by_id(db)
    role_of = {u.code: u.role for u in users.values()}
    sessions = list(
        db.scalars(select(models.AccessSession).order_by(models.AccessSession.started_at))
    )
    events = list(db.scalars(select(models.AccessEvent)))
    by_session: dict[uuid.UUID | None, list[models.AccessEvent]] = defaultdict(list)
    for e in events:
        by_session[e.session_id].append(e)

    # dwell per allowed view, per user; peers' median by role
    dwell: dict[str, list[float]] = defaultdict(list)
    for e in events:
        if e.allowed and e.dwell_ms:
            dwell[users[e.user_id].code].append(e.dwell_ms)
    user_median = {c: statistics.median(v) for c, v in dwell.items()}
    role_medians: dict[str, float] = {}
    for role in set(role_of.values()):
        vals = [user_median[c] for c in user_median if role_of[c] == role]
        if vals:
            role_medians[role] = statistics.median(vals)

    first_device: dict[str, uuid.UUID | None] = {}
    daily: dict[tuple[str, str], list[float]] = {}
    totals: dict[str, dict[str, float]] = {}
    for s in sessions:
        code = users[s.user_id].code
        local = clock.to_utc(s.started_at) + IST
        day = local.strftime("%Y-%m-%d")
        evs = by_session[s.id]
        off = not (WORK_HOURS_IST[0] <= local.hour < WORK_HOURS_IST[1])
        new_dev = 0.0
        if code not in first_device:
            first_device[code] = s.device_id
        elif s.device_id != first_device[code]:
            new_dev = 1.0
        views = [e for e in evs if e.allowed and e.dwell_ms]
        peer = role_medians.get(role_of[code], 1.0) or 1.0
        dwell_ratio = (statistics.median([e.dwell_ms or 0 for e in views]) / peer) if views else 0.0
        oos = sum(1 for e in evs if not e.allowed and e.action != "export_attempt")
        exp = sum(1 for e in evs if e.action == "export_attempt")
        row = daily.setdefault((code, day), [0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
        row[0] += 1  # sessions
        row[1] = max(row[1], dwell_ratio)
        row[2] += 1.0 if off else 0.0
        row[3] = max(row[3], new_dev)
        row[4] += oos
        row[5] += exp
        t = totals.setdefault(code, {"sessions": 0, "off": 0, "devices": set(), "oos": 0, "exp": 0})  # type: ignore[dict-item]
        t["sessions"] += 1
        t["off"] += 1 if off else 0
        t["devices"].add(s.device_id)  # type: ignore[attr-defined]
        t["oos"] += oos
        t["exp"] += exp
    features: dict[str, dict[str, float]] = {}
    for code, t in totals.items():
        features[code] = {
            "dwell_ratio": round(
                user_median.get(code, 0) / (role_medians.get(role_of[code], 1) or 1), 2
            ),
            "off_hours_share": round(t["off"] / max(t["sessions"], 1), 2),
            "new_devices": float(len(t["devices"]) - 1),  # type: ignore[arg-type]
            "out_of_scope": float(t["oos"]),
            "export_attempts": float(t["exp"]),
        }
    rows = [
        (code, [r[0], r[1], r[2] / max(r[0], 1), r[3], r[4], r[5]])
        for (code, _), r in sorted(daily.items())
    ]
    return features, rows


def behaviour(db: Session) -> list[xs.BehaviourScore]:
    """IsolationForest over per-person-per-day features (guide 8.4), mapped to 0..1."""
    from sklearn.ensemble import IsolationForest

    features, rows = _features(db)
    scores: dict[str, float] = {}
    if len(rows) >= 8:
        x = [r for _, r in rows]
        model = IsolationForest(n_estimators=300, random_state=0).fit(x)
        raw = [-s for s in model.score_samples(x)]  # higher = more unusual
        lo, hi = min(raw), max(raw)
        per_user: dict[str, list[float]] = defaultdict(list)
        for (code, _), r in zip(rows, raw, strict=True):
            per_user[code].append((r - lo) / (hi - lo) if hi > lo else 0.0)
        for code, vals in per_user.items():
            top = sorted(vals, reverse=True)[:2]  # the person's two most unusual days
            scores[code] = round(sum(top) / len(top), 3)
    out = []
    for u in insiders(db):
        f = features.get(
            u.code,
            {
                "dwell_ratio": 0.0,
                "off_hours_share": 0.0,
                "new_devices": 0.0,
                "out_of_scope": 0.0,
                "export_attempts": 0.0,
            },
        )
        out.append(
            xs.BehaviourScore(
                user_code=u.code,
                role=u.role,
                score_0_1=scores.get(u.code, 0.0),
                features=xs.BehaviourFeatures(**f),
            )
        )
    return sorted(out, key=lambda b: -b.score_0_1)


def behaviour_scores(db: Session) -> dict[str, float]:
    """user_code -> anomaly score in 0..1 (IsolationForest, guide 8.4)."""
    return {b.user_code: b.score_0_1 for b in behaviour(db)}
