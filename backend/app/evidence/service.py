"""Evidence Desk (module 8). Owner: P3.

One PDF per leak: file hash, matched questions, ranked leads with layer
contributions and the notice, booklet chain, the ledger entries with their hashes,
the verify result and a Bharatiya Sakshya Adhiniyam section 63 certificate
template (Part A filled with hashes, Part B left for an expert). It is a template,
not legal advice, and says so.
"""

from __future__ import annotations

import html
import uuid
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import ledger
from app.attribution.schemas import NOTICE
from app.attribution.service import stored
from app.core import clock
from app.db import models
from app.dna.render import story_pdf

IST = timedelta(hours=5, minutes=30)


def _t(dt: object) -> str:
    return (clock.to_utc(dt) + IST).strftime("%d %b %Y %H:%M:%S IST") if dt else "-"  # type: ignore[arg-type]


def _e(x: object) -> str:
    return html.escape(str(x))


def pack(db: Session, actor: models.User, leak_id: uuid.UUID) -> bytes:
    from app.ledger.service import verify
    from app.radar.service import leak_schema

    row = db.get(models.LeakItem, leak_id)
    if row is None:
        raise LookupError("no such leak")
    leak = leak_schema(db, row)
    att = stored(db, leak_id)
    codes = {q.id: q.code for q in db.scalars(select(models.Question))}
    ids = [str(leak_id)] + ([leak.booklet.envelope_id] if leak.booklet else [])
    events = ledger.events_for(db, ids)
    v = verify(db)
    now = clock.now()

    parts = [
        "<h1>Evidence pack</h1>",
        f"<div class='meta'>Leak {_e(leak_id)} · generated {_t(now)} by {_e(actor.code)}</div>",
        "<div class='sec'>1. The item</div>",
        f"<p>Source: {_e(leak.source)} {_e(leak.source_ref or '')}<br/>First seen: {_t(leak.first_seen_at)}<br/>"
        f"SHA-256: <tt>{_e(leak.sha256)}</tt><br/>Perceptual hash: <tt>{_e(leak.phash or '-')}</tt></p>",
        f"<p>Verdict: <b>{_e(leak.verdict.label_text if leak.verdict else '-')}</b>. {_e(getattr(leak.verdict, 'reason', ''))}</p>",
    ]
    if leak.booklet:
        b = leak.booklet
        parts.append(
            f"<p>Decoded booklet <b>{b.booklet_id}</b>: set {b.set_code}, {_e(b.centre_name)}, room {_e(b.room)}, "
            f"envelope {_e(b.envelope_id)} (QR signature valid: {leak.decoded.qr_valid}).</p>"
        )
    parts.append("<div class='sec'>2. Matched questions</div>")
    if leak.matches:
        rows = "".join(
            f"<tr><td>{m.leak_q_index}</td><td>{_e(codes.get(uuid.UUID(m.question_id), m.question_id[:8]))}</td>"
            f"<td>{'' if m.variant_index is None else m.variant_index}</td><td>{'yes' if m.option_perm else ''}</td>"
            f"<td>{m.similarity:.2f}</td><td>{m.guessability:.2f}</td><td>{'decoy' if m.is_decoy_hit else ''}</td></tr>"
            for m in leak.matches
        )
        parts.append(
            "<table><tr><th>Leak #</th><th>Question</th><th>Version</th><th>Option order read</th>"
            f"<th>Similarity</th><th>Guessability</th><th></th></tr>{rows}</table>"
        )
    else:
        parts.append("<p>No matches.</p>")
    parts.append("<div class='sec'>3. Ranked leads</div>")
    parts.append(f"<p class='notice'><b>{_e(NOTICE)}</b></p>")
    if att:
        parts.append(
            f"<p>Status: {_e(att.status_label)} (threshold log10 LR = {att.tau_log10}).</p>"
        )
        rows = "".join(
            f"<tr><td>{r.rank}</td><td>{_e(r.user_code)}</td><td>{r.log10_lr:.2f}</td><td>{r.coverage:.2f}</td>"
            f"<td>{r.contributions.variants_log10:.2f}</td><td>{r.contributions.option_order_log10:.2f}</td>"
            f"<td>{r.contributions.decoy_log10:.2f}</td><td>{r.contributions.prior_log10:.2f}</td>"
            f"<td>{'possible group' if r.coalition_flag else ''}</td></tr>"
            for r in att.ranked
        )
        parts.append(
            "<table><tr><th>#</th><th>Code</th><th>log10 LR</th><th>Coverage</th><th>Versions</th>"
            f"<th>Option order</th><th>Decoy</th><th>Prior</th><th></th></tr>{rows}</table>"
        )
        if att.booklet_chain:
            h = "".join(
                f"<li>{_e(x.user_code)} ({_e(x.role)}): {_e(', '.join(x.checkpoint_names))}, {_t(x.first_scan_at)} to {_t(x.last_scan_at)}</li>"
                for x in att.booklet_chain.handlers
            )
            parts.append(
                f"<p>Envelope {_e(att.booklet_chain.envelope.packet_id)}: {_e(att.booklet_chain.envelope.status_label)}. Handlers:</p><ul>{h}</ul>"
            )
    parts.append("<div class='sec'>4. Ledger entries</div>")
    rows = "".join(
        f"<tr><td>{e.seq}</td><td>{_t(e.at)}</td><td>{_e(e.type)}</td><td><tt>{_e(e.hash[:24])}…</tt></td></tr>"
        for e in events
    )
    parts.append(
        f"<table><tr><th>Seq</th><th>Time</th><th>Event</th><th>Hash</th></tr>{rows}</table>"
    )
    parts.append(
        f"<p>Ledger verify at export: <b>{'OK' if v.ok else 'FAILED'}</b>, {v.checked} events checked"
        f"{'' if v.ok else f', first bad seq {v.first_bad_seq}'}.</p>"
    )
    parts.append(
        "<div class='sec'>5. Certificate under section 63, Bharatiya Sakshya Adhiniyam, 2023 (template)</div>"
    )
    parts.append(
        "<p><b>Part A</b> (to be completed by the party producing the record)<br/>"
        f"Electronic record: leak item {_e(leak_id)}.<br/>Hash algorithm: SHA-256. Hash value: <tt>{_e(leak.sha256)}</tt><br/>"
        f"Device and system: PaperTrail evidence store; ledger head verified {'OK' if v.ok else 'FAILED'} at {_t(now)}.<br/>"
        "Name, designation, signature, date: ______________________</p>"
        "<p><b>Part B</b> (to be completed by an expert)<br/>"
        "Name, designation, signature, date: ______________________</p>"
    )
    parts.append(
        "<p class='meta'>This is a template, not legal advice. Have it reviewed by counsel before use.</p>"
    )
    pdf = story_pdf(
        "".join(parts)
        .replace("<tt>", "<span style='font-family: monospace; font-size: 8pt'>")
        .replace("</tt>", "</span>")
    )
    ledger.append(
        db,
        actor.id,
        "evidence.export",
        "leak_item",
        str(leak_id),
        {"events": len(events), "verify_ok": v.ok},
    )
    return pdf
