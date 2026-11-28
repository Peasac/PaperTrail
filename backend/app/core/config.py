"""Application settings, read from environment variables and `.env`.

Always import `settings` from here; never read `os.environ` in module code.
"""

from __future__ import annotations

import base64
from functools import cached_property
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        # repo-root .env first, then backend/.env overrides
        env_file=(REPO_ROOT / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    DATABASE_URL: str = "postgresql+psycopg://papertrail:papertrail@localhost:5432/papertrail"

    JWT_SECRET: str = "change-me"
    JWT_TTL_MINUTES: int = 720
    MASTER_KEY_B64: str = ""
    QR_HMAC_KEY_B64: str = ""
    LEDGER_ED25519_PRIVATE_B64: str = ""

    WITNESS_URL: str = "http://localhost:8100"
    CHECKPOINT_MINUTES: int = 5

    PAPER_APPROVERS: str = "O-01,O-02"  # the two officials who approve papers
    EXPOSURE_CAP_PCT: float = 35  # 4 translators share every block: ~25% each is unavoidable
    ATTRIBUTION_EPSILON: float = 0.05
    ATTRIBUTION_TAU_LOG10: float | None = None
    TELEGRAM_API_ID: str = ""
    TELEGRAM_API_HASH: str = ""
    TELEGRAM_CHANNELS: str = "@our_test_channel"
    WATCH_INTERVAL_MINUTES: int = 60
    EXAM_DAY_MODE: bool = False

    DEMO_MODE: bool = True
    RUN_SCHEDULER: bool = True
    CORS_ORIGINS: str = "http://localhost:5173"
    STORAGE_DIR: Path = Field(default=BACKEND_DIR / "storage")
    MODELS_DIR: Path = Field(default=BACKEND_DIR / "models")
    OCR_ENGINE: Literal["paddle", "tesseract"] = "paddle"
    TIPLINE_MAX_MB: int = 10
    TIPLINE_RATE_PER_HOUR: int = 10

    # deployment (PLAN.md section 11)
    DEPLOY_ENV: Literal["local", "hosted"] = "local"
    DEMO_PASSWORDS: str = ""  # "role:password,role:password"
    LOGIN_FAILURES_PER_MINUTE: int = 5

    @field_validator("ATTRIBUTION_TAU_LOG10", mode="before")
    @classmethod
    def _blank_is_none(cls, v: object) -> object:
        return None if v == "" else v

    # ---- derived values ----
    @property
    def watch_interval_minutes(self) -> int:
        return 5 if self.EXAM_DAY_MODE else self.WATCH_INTERVAL_MINUTES

    @property
    def hosted(self) -> bool:
        return self.DEPLOY_ENV == "hosted"

    @property
    def paper_approvers(self) -> set[str]:
        return {c.strip() for c in self.PAPER_APPROVERS.split(",") if c.strip()}

    @property
    def demo_passwords(self) -> dict[str, str]:
        """role -> password, parsed from DEMO_PASSWORDS."""
        pairs = (p.split(":", 1) for p in self.DEMO_PASSWORDS.split(",") if ":" in p)
        return {role.strip(): pw.strip() for role, pw in pairs if role.strip() and pw.strip()}

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def telegram_channels(self) -> list[str]:
        return [c.strip() for c in self.TELEGRAM_CHANNELS.split(",") if c.strip()]

    @cached_property
    def master_key(self) -> bytes:
        return _key32("MASTER_KEY_B64", self.MASTER_KEY_B64)

    @cached_property
    def qr_hmac_key(self) -> bytes:
        return _key32("QR_HMAC_KEY_B64", self.QR_HMAC_KEY_B64)

    @cached_property
    def ledger_seed(self) -> bytes:
        return _key32("LEDGER_ED25519_PRIVATE_B64", self.LEDGER_ED25519_PRIVATE_B64)


def _key32(name: str, value: str) -> bytes:
    if not value:
        raise RuntimeError(
            f"{name} is not set. Run `python -m app.cli keys --write` from backend/ "
            "to generate keys into .env."
        )
    raw = base64.b64decode(value)
    if len(raw) != 32:
        raise RuntimeError(f"{name} must decode to exactly 32 bytes (got {len(raw)}).")
    return raw


settings = Settings()
