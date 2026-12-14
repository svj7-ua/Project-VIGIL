from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.database import build_engine, get_db
from app.main import create_app
from app.modules.auth.models import User

BACKEND_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(  # type: ignore[call-arg]
        environment="test",
        auth_enabled=True,
        data_dir=tmp_path,
        allowed_hosts=["testserver", "127.0.0.1", "localhost"],
        login_rate_limit_per_minute=10_000,
        # Never depend on whether the frontend happens to be built on this machine.
        frontend_dist=tmp_path / "no-frontend-build",
        _env_file=None,
    )


@pytest.fixture
def engine(settings: Settings):
    """Real SQLite DB built by the Alembic migrations (so migrations are tested too)."""
    url = f"sqlite:///{(settings.data_dir / 'test.db').as_posix()}"
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "head")
    eng = build_engine(url)
    yield eng
    eng.dispose()


@pytest.fixture
def db(engine) -> Iterator[Session]:
    session = sessionmaker(bind=engine, expire_on_commit=False)()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


@pytest.fixture
def client(settings: Settings, engine) -> Iterator[TestClient]:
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


# --- auth helpers -------------------------------------------------------------------------

PASSWORD = "correct-horse-battery"


class Api:
    """TestClient wrapper that sends the CSRF header like the SPA does."""

    def __init__(self, client: TestClient) -> None:
        self.client = client

    def _headers(self, extra: dict | None = None) -> dict:
        headers = dict(extra or {})
        csrf = self.client.cookies.get("vigil_csrf")
        if csrf:
            headers.setdefault("X-CSRF-Token", csrf)
        return headers

    def get(self, url: str, **kw):
        return self.client.get(url, **kw)

    def post(self, url: str, json=None, **kw):
        return self.client.post(
            url, json=json, headers=self._headers(kw.pop("headers", None)), **kw
        )

    def patch(self, url: str, json=None, **kw):
        return self.client.patch(
            url, json=json, headers=self._headers(kw.pop("headers", None)), **kw
        )

    def put(self, url: str, json=None, **kw):
        return self.client.put(url, json=json, headers=self._headers(kw.pop("headers", None)), **kw)

    def delete(self, url: str, **kw):
        return self.client.delete(url, headers=self._headers(kw.pop("headers", None)), **kw)


@pytest.fixture
def api(client: TestClient) -> Api:
    """Anonymous API client."""
    return Api(client)


@pytest.fixture
def authed(client: TestClient) -> Api:
    """API client already logged in as the first (setup) user."""
    r = client.post(
        "/api/auth/setup", json={"username": "admin", "password": PASSWORD, "locale": "es-ES"}
    )
    assert r.status_code == 201, r.text
    return Api(client)


def make_user(db: Session, username: str, password: str = PASSWORD) -> User:
    """Create an extra user directly (there is no public registration)."""
    from app.core.security import hash_password
    from app.modules.auth.models import User

    user = User(username=username, password_hash=hash_password(password))
    db.add(user)
    db.commit()
    return user


@pytest.fixture
def second_client(client: TestClient) -> Iterator[Api]:
    """A second, independent browser (own cookie jar) on the same app."""
    with TestClient(client.app, raise_server_exceptions=False) as c:
        yield Api(c)


def login(api: Api, username: str, password: str = PASSWORD) -> None:
    r = api.client.post("/api/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
