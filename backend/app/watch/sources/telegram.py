"""Telegram: our own test channel only (CLAUDE.md rule 5). Owner: P3.

Uses Telethon with a user session (needed to read channel history). Needs
TELEGRAM_API_ID, TELEGRAM_API_HASH and a session file in .secrets/ created once by
`python -m app.cli telegram-login`. Reads only the channels in TELEGRAM_CHANNELS.
Never joins groups and never reads anything else.
"""

from __future__ import annotations

import asyncio
from datetime import UTC

from sqlalchemy.orm import Session

from app.core.config import REPO_ROOT, settings
from app.watch.sources.base import LeakItemIn

SESSION = REPO_ROOT / ".secrets" / "leakwatch"


class NotConfigured(Exception):
    pass


def configured() -> bool:
    return bool(
        settings.TELEGRAM_API_ID
        and settings.TELEGRAM_API_HASH
        and SESSION.with_suffix(".session").exists()
    )


def fetch_since(db: Session, cursor: str | None) -> tuple[list[LeakItemIn], str | None]:
    if not configured():
        raise NotConfigured("Telegram is not configured (API id, hash and session file)")
    try:
        from telethon import TelegramClient
    except ImportError as exc:
        raise NotConfigured("Telethon is not installed: pip install -e '.[watch]'") from exc
    last = {k: int(v) for k, v in (p.split("=") for p in (cursor or "").split(";") if "=" in p)}

    async def run() -> list[LeakItemIn]:
        items: list[LeakItemIn] = []
        async with TelegramClient(
            str(SESSION), int(settings.TELEGRAM_API_ID), settings.TELEGRAM_API_HASH
        ) as client:
            for ch in settings.telegram_channels:
                async for msg in client.iter_messages(ch, min_id=last.get(ch, 0), limit=50):
                    data = (
                        await msg.download_media(file=bytes) if msg.photo or msg.document else None
                    )
                    items.append(
                        LeakItemIn(
                            "telegram",
                            f"{ch}/{msg.id}",
                            msg.date.astimezone(UTC),
                            msg.message or "",
                            data,
                        )
                    )
                    last[ch] = max(last.get(ch, 0), msg.id)
        return items

    items = asyncio.run(run())
    return items, ";".join(f"{k}={v}" for k, v in last.items())
