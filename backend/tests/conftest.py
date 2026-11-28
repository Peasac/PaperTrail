"""Test fixtures.

Tests run on SQLite by default. Set TEST_DATABASE_URL to run them on PostgreSQL:
    export TEST_DATABASE_URL=postgresql+psycopg://papertrail:papertrail@localhost/papertrail_test
    pytest
"""

from __future__ import annotations

import base64
import importlib.util
import os
import tempfile
from collections.abc import Iterator
from pathlib import Path

# ---- environment must be set before any app module is imported ----
_tmp = Path(tempfile.mkdtemp(prefix="papertrail-tests-"))
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", f"sqlite:///{_tmp / 'test.db'}")
os.environ["MASTER_KEY_B64"] = base64.b64encode(b"m" * 32).decode()
os.environ["QR_HMAC_KEY_B64"] = base64.b64encode(b"q" * 32).decode()
os.environ["LEDGER_ED25519_PRIVATE_B64"] = base64.b64encode(b"e" * 32).decode()
os.environ["JWT_SECRET"] = "test-secret-" + "x" * 32
os.environ["WITNESS_URL"] = "http://127.0.0.1:9"  # unreachable unless the witness fixture is used
os.environ["SCHEDULER_ENABLED"] = "false"
os.environ["DEMO_MODE"] = "true"
os.environ["STORAGE_DIR"] = str(_tmp / "storage")

import httpx  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core import clock  # noqa: E402
from app.core.config import settings  # noqa: E402
from app.db.models import Base  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.main import create_app  # noqa: E402
from app.platform.service import seed_cast  # noqa: E402

REPO = Path(__file__).resolve().parents[2]


@pytest.fixture(autouse=True)
def _fresh_db() -> Iterator[None]:
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    clock.reset()
    yield
    clock.reset()


@pytest.fixture
def db() -> Iterator[Session]:
    s = SessionLocal()
    try:
        yield s
        s.commit()
    finally:
        s.close()


@pytest.fixture
def seeded(db: Session) -> Session:
    seed_cast(db)
    db.commit()
    return db


@pytest.fixture
def client(seeded: Session) -> Iterator[TestClient]:
    with TestClient(create_app()) as c:
        yield c


def login(client: TestClient, role: str, user_code: str | None = None) -> dict[str, str]:
    body = {"role": role} | ({"user_code": user_code} if user_code else {})
    r = client.post("/api/auth/login", json=body)
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


# ---- witness: the real witness app, reached through its own TestClient ----


def _load_witness_module():  # type: ignore[no-untyped-def]
    spec = importlib.util.spec_from_file_location("witness_app", REPO / "witness" / "app.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def witness(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> TestClient:
    """Routes the backend's witness calls to a real witness app with its own SQLite file."""
    mod = _load_witness_module()
    wc = TestClient(mod.create_app(tmp_path / "witness.db"))
    base = settings.WITNESS_URL

    def _post(url: str, **kw):  # type: ignore[no-untyped-def]
        kw.pop("timeout", None)
        return wc.post(url.removeprefix(base), **kw)

    def _get(url: str, **kw):  # type: ignore[no-untyped-def]
        kw.pop("timeout", None)
        return wc.get(url.removeprefix(base), **kw)

    import app.ledger.service as ls

    monkeypatch.setattr(ls.httpx, "post", _post)
    monkeypatch.setattr(ls.httpx, "get", _get)
    assert httpx  # keep import
    return wc
