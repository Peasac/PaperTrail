from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.config import settings
from tests.conftest import login


def test_health(client: TestClient) -> None:
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json() == {
        "ok": True,
        "db": True,
        "witness": False,
        "demo_mode": True,
        "password_required": False,
        "exposure_cap_pct": 35.0,
    }


def test_login_by_role_and_code(client: TestClient) -> None:
    r = client.post("/api/auth/login", json={"role": "translator", "user_code": "T-07"})
    assert r.status_code == 200
    body = r.json()
    assert body["token_type"] == "bearer" and body["user"]["code"] == "T-07"
    # without a code: first user with that role
    r = client.post("/api/auth/login", json={"role": "official"})
    assert r.json()["user"]["code"] == "O-01"


def test_login_unknown_user(client: TestClient) -> None:
    r = client.post("/api/auth/login", json={"role": "translator", "user_code": "T-99"})
    assert r.status_code == 404


def test_login_writes_ledger_event(client: TestClient) -> None:
    h = login(client, "admin")
    events = client.get("/api/ledger", headers=h).json()["events"]
    assert any(e["type"] == "auth.login" and e["actor_code"] == "HQ-01" for e in events)


def test_auth_required_and_roles_enforced(client: TestClient) -> None:
    assert client.get("/api/users").status_code == 401
    assert client.get("/api/users", headers={"Authorization": "Bearer junk"}).status_code == 401
    setter = login(client, "setter")
    assert client.get("/api/users", headers=setter).status_code == 200
    assert client.get("/api/summary", headers=setter).status_code == 403
    assert client.get("/api/ledger", headers=setter).status_code == 403


def test_users_filter_and_lookup(client: TestClient) -> None:
    h = login(client, "admin")
    translators = client.get("/api/users", params={"role": "translator"}, headers=h).json()
    assert [u["code"] for u in translators] == ["T-01", "T-02", "T-05", "T-07"]
    assert client.get("/api/users/T-07", headers=h).json()["subject"] == "Physics"
    assert client.get("/api/users/NOPE", headers=h).status_code == 404


def test_demo_clock(client: TestClient) -> None:
    admin = login(client, "admin")
    before = client.get("/api/demo/clock", headers=admin).json()
    assert before["offset_minutes"] == 0 and before["now"].endswith("Z")
    r = client.post("/api/demo/clock", json={"action": "advance", "minutes": 50}, headers=admin)
    assert r.status_code == 200 and r.json()["offset_minutes"] == 50
    assert r.json()["alerts_raised"] == []
    official = login(client, "official")
    assert (
        client.post("/api/demo/clock", json={"action": "reset"}, headers=official).status_code
        == 403
    )
    r = client.post("/api/demo/clock", json={"action": "reset"}, headers=admin)
    assert r.json()["offset_minutes"] == 0
    types = [e["type"] for e in client.get("/api/ledger", headers=admin).json()["events"]]
    assert types.count("demo.clock") == 2


def test_demo_routes_disabled_outside_demo_mode(client: TestClient, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    admin = login(client, "admin")
    monkeypatch.setattr(settings, "DEMO_MODE", False)
    assert (
        client.post("/api/demo/clock", json={"action": "reset"}, headers=admin).status_code == 403
    )
    r = client.post(
        "/api/demo/tamper", json={"seq": 1, "field": "payload", "value": 1}, headers=admin
    )
    assert r.status_code == 403


def test_tamper_then_verify_fails(client: TestClient) -> None:
    admin = login(client, "admin")
    assert client.get("/api/ledger/verify", headers=admin).json()["ok"] is True
    r = client.post(
        "/api/demo/tamper", json={"seq": 2, "field": "payload", "value": {"x": 1}}, headers=admin
    )
    assert r.status_code == 200 and r.json()["note"] == "row edited directly; run verify"
    v = client.get("/api/ledger/verify", headers=admin).json()
    assert v["ok"] is False and v["first_bad_seq"] == 2


def test_checkpoint_route(client: TestClient) -> None:
    admin = login(client, "admin")
    cp = client.post("/api/ledger/checkpoint", headers=admin).json()
    assert cp["from_seq"] == 1 and len(cp["merkle_root"]) == 64
    assert len(client.get("/api/ledger/checkpoints", headers=admin).json()) == 1


def test_ledger_paging(client: TestClient) -> None:
    admin = login(client, "admin")
    for _ in range(4):
        login(client, "official")
    page = client.get("/api/ledger", params={"limit": 3}, headers=admin).json()
    assert len(page["events"]) == 3 and page["next_seq"] == 4
    page2 = client.get("/api/ledger", params={"from_seq": 4, "limit": 100}, headers=admin).json()
    assert page2["events"][0]["seq"] == 4 and page2["next_seq"] is None


def test_summary_works_with_stubbed_modules(client: TestClient) -> None:
    h = login(client, "official")
    s = client.get("/api/summary", headers=h).json()
    assert s["counts"] == {
        "alerts_red": 0,
        "alerts_amber": 0,
        "packets_in_transit": 0,
        "packets_opened": 0,
        "leaks_today": 0,
    }
    assert s["worst_exposure_pct"] is None and s["leak_clock"]["minutes"] is None


def test_openapi_lists_every_platform_route(client: TestClient) -> None:
    paths = client.get("/openapi.json").json()["paths"]
    for p in [
        "/api/health",
        "/api/auth/login",
        "/api/users",
        "/api/users/{code}",
        "/api/demo/clock",
        "/api/summary",
        "/api/ledger",
        "/api/ledger/verify",
        "/api/ledger/checkpoint",
        "/api/ledger/checkpoints",
        "/api/demo/tamper",
    ]:
        assert p in paths, p


# ---- hosted mode (PLAN.md section 11.2) ----


def test_local_mode_needs_no_password(client: TestClient) -> None:
    assert settings.DEPLOY_ENV == "local"
    r = client.post("/api/auth/login", json={"role": "admin", "password": "anything"})
    assert r.status_code == 200


def test_hosted_mode_requires_role_password(client: TestClient, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from app.api.platform import login_failures

    login_failures.reset()
    monkeypatch.setattr(settings, "DEPLOY_ENV", "hosted")
    monkeypatch.setattr(settings, "DEMO_PASSWORDS", "admin:hq-pass, official:off-pass")
    assert client.post("/api/auth/login", json={"role": "admin"}).status_code == 401
    assert (
        client.post("/api/auth/login", json={"role": "admin", "password": "off-pass"}).status_code
        == 401
    )
    # a role with no password configured cannot log in when hosted
    assert (
        client.post("/api/auth/login", json={"role": "setter", "password": "x"}).status_code == 401
    )
    ok = client.post("/api/auth/login", json={"role": "official", "password": "off-pass"})
    assert ok.status_code == 200 and ok.json()["user"]["code"] == "O-01"
    login_failures.reset()


def test_hosted_mode_rate_limits_failures(client: TestClient, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from app.api.platform import login_failures

    login_failures.reset()
    monkeypatch.setattr(settings, "DEPLOY_ENV", "hosted")
    monkeypatch.setattr(settings, "DEMO_PASSWORDS", "admin:hq-pass")
    for _ in range(settings.LOGIN_FAILURES_PER_MINUTE):
        assert (
            client.post("/api/auth/login", json={"role": "admin", "password": "no"}).status_code
            == 401
        )
    # now even the right password is refused until the window passes
    r = client.post("/api/auth/login", json={"role": "admin", "password": "hq-pass"})
    assert r.status_code == 429
    login_failures.reset()
    assert (
        client.post("/api/auth/login", json={"role": "admin", "password": "hq-pass"}).status_code
        == 200
    )


def test_ledger_newest_first(client: TestClient) -> None:
    admin = login(client, "admin")
    for _ in range(3):
        login(client, "official")
    page = client.get("/api/ledger", params={"order": "desc", "limit": 2}, headers=admin).json()
    seqs = [e["seq"] for e in page["events"]]
    assert seqs == sorted(seqs, reverse=True) and len(seqs) == 2
    older = client.get(
        "/api/ledger", params={"order": "desc", "to_seq": page["next_seq"]}, headers=admin
    ).json()
    assert older["events"][0]["seq"] == page["next_seq"]
