"""Personal mode (the default): no accounts, sign-in or sessions; one implicit local user."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.database import get_db
from app.main import create_app
from app.modules.auth.models import User
from tests.conftest import make_user


@pytest.fixture
def personal(settings: Settings, engine) -> Iterator[TestClient]:
    settings.auth_enabled = False
    app = create_app(settings)
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    def _get_db() -> Iterator[Session]:
        s = factory()
        try:
            yield s
            s.commit()
        finally:
            s.close()

    app.dependency_overrides[get_db] = _get_db
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


def test_the_app_works_with_no_cookies_and_no_csrf_token(personal: TestClient) -> None:
    assert personal.get("/api/auth/status").json() == {
        "setup_required": False,
        "auth_required": False,
    }
    me = personal.get("/api/auth/me")
    assert me.status_code == 200 and me.json()["username"] == "local"
    created = personal.post("/api/projects", json={"name": "Mine", "start_date": "2026-01-01"})
    assert created.status_code == 201, created.text
    assert personal.get("/api/projects").json()[0]["name"] == "Mine"


def test_one_local_user_is_created_once_and_owns_what_is_created(
    personal: TestClient, db: Session
) -> None:
    for _ in range(3):
        personal.get("/api/auth/me")
    personal.post("/api/projects", json={"name": "A", "start_date": "2026-01-01"})
    users = db.scalars(select(User)).all()
    assert [u.username for u in users] == ["local"]
    project = personal.get("/api/projects").json()[0]
    assert project["role"] == "owner"


def test_an_existing_account_is_reused_so_authorship_is_kept(
    personal: TestClient, db: Session
) -> None:
    make_user(db, "pentester")
    assert personal.get("/api/auth/me").json()["username"] == "pentester"
    personal.post("/api/projects", json={"name": "Old data", "start_date": "2026-01-01"})
    assert [u.username for u in db.scalars(select(User))] == ["pentester"]


@pytest.mark.parametrize(
    "path", ["/api/auth/login", "/api/auth/setup", "/api/auth/logout", "/api/auth/password"]
)
def test_sign_in_endpoints_do_not_exist(personal: TestClient, path: str) -> None:
    r = personal.post(path, json={"username": "x", "password": "y" * 12})
    assert r.status_code == 404 and r.json()["error"]["code"] == "auth.disabled"


def test_language_and_theme_can_still_be_saved(personal: TestClient) -> None:
    r = personal.patch("/api/auth/me", json={"locale": "en", "theme": "light"})
    assert r.status_code == 200 and r.json()["locale"] == "en"
    assert personal.get("/api/auth/me").json()["locale"] == "en"


@pytest.mark.parametrize(
    "headers",
    [
        {"Sec-Fetch-Site": "cross-site"},
        {"Sec-Fetch-Site": "same-site"},
        {"Origin": "https://evil.example"},
        {"Origin": "null"},
        {"Origin": "http://localhost:3000"},  # another service on localhost, no Fetch Metadata
        {"Origin": "http://testserver:9999"},  # same host, other port
    ],
)
def test_writes_from_other_sites_are_refused(personal: TestClient, headers: dict) -> None:
    r = personal.post(
        "/api/projects", json={"name": "Forged", "start_date": "2026-01-01"}, headers=headers
    )
    assert r.status_code == 403 and r.json()["error"]["code"] == "auth.csrf_invalid"
    assert personal.get("/api/projects").json() == []


@pytest.mark.parametrize("site", ["cross-site", "same-site"])
def test_reads_from_other_sites_are_refused_too(personal: TestClient, site: str) -> None:
    # Another site must not be able to trigger exports (they are audited) or probe responses.
    assert personal.get("/api/projects", headers={"Sec-Fetch-Site": site}).status_code == 403
    assert personal.get("/api/projects", headers={"Sec-Fetch-Site": "none"}).status_code == 200


@pytest.mark.parametrize(
    "headers",
    [
        {"Sec-Fetch-Site": "same-origin"},
        {"Origin": "http://testserver"},  # old browser: no Fetch Metadata, same Origin and Host
        {"Origin": "http://localhost:5173", "Sec-Fetch-Site": "same-origin"},  # Vite dev proxy
    ],
)
def test_writes_from_our_own_pages_are_accepted(personal: TestClient, headers: dict) -> None:
    if headers.get("Origin", "").startswith("http://[::1]"):
        personal.app.state.settings.allowed_hosts = [
            "127.0.0.1",
            "localhost",
            "[::1]",
            "testserver",
        ]
    r = personal.post(
        "/api/projects", json={"name": "Mine", "start_date": "2026-01-01"}, headers=headers
    )
    assert r.status_code == 201, r.text


def test_concurrent_first_requests_create_one_local_user(personal: TestClient, db: Session) -> None:
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(8) as pool:
        codes = list(pool.map(lambda _: personal.get("/api/auth/me").status_code, range(8)))
    assert codes == [200] * 8
    assert db.scalars(select(User)).all().__len__() == 1


def test_switching_to_account_mode_lets_you_claim_the_local_user(
    settings: Settings, engine, personal: TestClient, db: Session
) -> None:
    from app.core.config import Settings as S

    pid = personal.post("/api/projects", json={"name": "Kept", "start_date": "2026-01-01"}).json()[
        "id"
    ]
    accounts = S(  # type: ignore[call-arg]
        environment="test",
        auth_enabled=True,
        data_dir=settings.data_dir,
        allowed_hosts=settings.allowed_hosts,
        frontend_dist=settings.frontend_dist,
        _env_file=None,
    )
    app = create_app(accounts)
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    def _get_db() -> Iterator[Session]:
        s = factory()
        try:
            yield s
            s.commit()
        finally:
            s.close()

    app.dependency_overrides[get_db] = _get_db
    with TestClient(app) as c:
        assert c.get("/api/auth/status").json() == {"setup_required": True, "auth_required": True}
        r = c.post("/api/auth/setup", json={"username": "ana", "password": "correct-horse-battery"})
        assert r.status_code == 201, r.text
        assert c.get("/api/auth/status").json()["setup_required"] is False
        assert [p["id"] for p in c.get("/api/projects").json()] == [pid]  # the data is hers
        again = c.post("/api/auth/setup", json={"username": "x" * 3, "password": "y" * 14})
        assert again.status_code == 409
