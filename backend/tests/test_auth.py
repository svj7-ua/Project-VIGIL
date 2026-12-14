from __future__ import annotations

from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.database import utcnow
from app.main import create_app
from app.modules.audit.models import AuditLogEntry
from app.modules.auth.models import User, UserSession
from tests.conftest import PASSWORD, Api


def _login(api: Api, username="admin", password=PASSWORD):
    return api.client.post("/api/auth/login", json={"username": username, "password": password})


def test_status_reports_setup_required(api: Api) -> None:
    assert api.get("/api/auth/status").json() == {"setup_required": True, "auth_required": True}


def test_setup_creates_user_logs_in_and_locks_itself(api: Api) -> None:
    r = api.client.post("/api/auth/setup", json={"username": "Admin", "password": PASSWORD})
    assert r.status_code == 201
    assert r.json()["username"] == "admin"  # normalised to lowercase
    assert "password" not in r.text and "hash" not in r.text
    assert api.get("/api/auth/status").json() == {"setup_required": False, "auth_required": True}
    assert api.get("/api/auth/me").status_code == 200

    again = api.client.post("/api/auth/setup", json={"username": "other", "password": PASSWORD})
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "setup.already_done"


def test_setup_rejects_short_password(api: Api) -> None:
    r = api.client.post("/api/auth/setup", json={"username": "admin", "password": "short"})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "password.too_short"


def test_session_cookie_flags(api: Api) -> None:
    r = api.client.post("/api/auth/setup", json={"username": "admin", "password": PASSWORD})
    cookies = {c.split("=")[0]: c for c in r.headers.get_list("set-cookie")}
    session = cookies["vigil_session"].lower()
    assert "httponly" in session and "samesite=strict" in session
    assert "httponly" not in cookies["vigil_csrf"].lower()  # the SPA must read it


def test_login_ok_and_wrong_credentials_look_identical(authed: Api, client: TestClient) -> None:
    client.cookies.clear()
    bad_pw = _login(authed, password="wrong-password-123")
    no_user = _login(authed, username="ghost")
    assert bad_pw.status_code == no_user.status_code == 401
    assert bad_pw.json() == no_user.json()
    assert bad_pw.json()["error"]["code"] == "auth.invalid_credentials"
    assert _login(authed).status_code == 200


def test_lockout_after_repeated_failures_and_audit(
    authed: Api, client: TestClient, db: Session
) -> None:
    client.cookies.clear()
    for _ in range(5):
        assert _login(authed, password="wrong-password-123").status_code == 401
    # Even the right password is refused while locked, with the same generic answer.
    locked = _login(authed)
    assert locked.status_code == 401
    assert locked.json()["error"]["code"] == "auth.invalid_credentials"
    events = [e.event for e in db.query(AuditLogEntry).order_by(AuditLogEntry.occurred_at)]
    assert events.count("login.failed") == 5
    assert "login.blocked" in events
    # Lock expires.
    user = db.query(User).one()
    user.locked_until = utcnow() - timedelta(seconds=1)
    db.commit()
    assert _login(authed).status_code == 200


def test_protected_routes_need_a_session(api: Api) -> None:
    for method, url in [("get", "/api/auth/me"), ("post", "/api/auth/logout")]:
        r = getattr(api, method)(url)
        assert r.status_code == 401
        assert r.json()["error"]["code"] == "auth.required"


def test_csrf_required_for_unsafe_methods(authed: Api) -> None:
    assert authed.client.patch("/api/auth/me", json={"locale": "en"}).status_code == 403
    bad = authed.client.patch(
        "/api/auth/me", json={"locale": "en"}, headers={"X-CSRF-Token": "forged"}
    )
    assert bad.status_code == 403
    assert bad.json()["error"]["code"] == "auth.csrf_invalid"
    ok = authed.patch("/api/auth/me", json={"locale": "en"})
    assert ok.status_code == 200 and ok.json()["locale"] == "en"


def test_language_preference_persists_across_logins(authed: Api, client: TestClient) -> None:
    authed.patch("/api/auth/me", json={"locale": "en", "display_name": "  Ana  "})
    client.cookies.clear()
    _login(authed)
    me = authed.get("/api/auth/me").json()
    assert me["locale"] == "en" and me["display_name"] == "Ana"


def test_invalid_locale_rejected(authed: Api) -> None:
    assert authed.patch("/api/auth/me", json={"locale": "fr"}).status_code == 422


def test_logout_invalidates_session_server_side(
    authed: Api, client: TestClient, db: Session
) -> None:
    token = client.cookies.get("vigil_session")
    assert authed.post("/api/auth/logout").status_code == 204
    assert db.query(UserSession).count() == 0
    client.cookies.set("vigil_session", token)  # replaying the old cookie must fail
    assert authed.get("/api/auth/me").status_code == 401


def test_session_stores_only_hashes(authed: Api, client: TestClient, db: Session) -> None:
    token = client.cookies.get("vigil_session")
    stored = db.query(UserSession).one()
    assert token not in (stored.token_hash, stored.csrf_token_hash)
    assert len(stored.token_hash) == 64


def test_idle_and_absolute_expiry(authed: Api, db: Session) -> None:
    s = db.query(UserSession).one()
    s.last_seen_at = utcnow() - timedelta(minutes=61)
    db.commit()
    assert authed.get("/api/auth/me").status_code == 401  # idle timeout (60 min)


def test_absolute_expiry(authed: Api, db: Session) -> None:
    s = db.query(UserSession).one()
    s.expires_at = utcnow() - timedelta(seconds=1)
    db.commit()
    assert authed.get("/api/auth/me").status_code == 401


def test_password_change_signs_out_other_sessions(
    authed: Api, client: TestClient, db: Session
) -> None:
    other = TestClient(client.app)
    assert (
        other.post("/api/auth/login", json={"username": "admin", "password": PASSWORD}).status_code
        == 200
    )
    assert db.query(UserSession).count() == 2

    wrong = authed.post(
        "/api/auth/password",
        json={"current_password": "nope-nope-nope", "new_password": "another-long-pass"},
    )
    assert wrong.status_code == 422
    assert wrong.json()["error"]["code"] == "auth.wrong_current_password"

    ok = authed.post(
        "/api/auth/password",
        json={"current_password": PASSWORD, "new_password": "another-long-pass"},
    )
    assert ok.status_code == 204
    db.expire_all()
    assert db.query(UserSession).count() == 1  # only the current one survives
    assert other.get("/api/auth/me").status_code == 401
    assert authed.get("/api/auth/me").status_code == 200
    client.cookies.clear()
    assert _login(authed, password="another-long-pass").status_code == 200


def test_login_rate_limit(settings: Settings, engine) -> None:
    from sqlalchemy.orm import sessionmaker

    from app.core.database import get_db

    limited = settings.model_copy(update={"login_rate_limit_per_minute": 3})
    app = create_app(limited)
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    def _db():
        s = factory()
        try:
            yield s
            s.commit()
        finally:
            s.close()

    app.dependency_overrides[get_db] = _db
    with TestClient(app) as c:
        codes = [
            c.post("/api/auth/login", json={"username": "x", "password": "y"}).status_code
            for _ in range(5)
        ]
    assert codes == [401, 401, 401, 429, 429]


def test_anonymous_posts_reject_cross_site_and_non_json(client) -> None:
    body = {"username": "admin", "password": "correct-horse-battery", "locale": "es-ES"}
    r = client.post("/api/auth/setup", json=body, headers={"sec-fetch-site": "cross-site"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "auth.csrf_invalid"
    # A body without a JSON content type is what a cross-site "simple request" looks like.
    r = client.post("/api/auth/setup", content=b'{"username":"admin"}')
    assert r.status_code == 403
    r = client.post(
        "/api/auth/login",
        json={"username": "a", "password": "b"},
        headers={"sec-fetch-site": "cross-site"},
    )
    assert r.status_code == 403
    # Nothing was created: a same-origin setup still works.
    r = client.post("/api/auth/setup", json=body, headers={"sec-fetch-site": "same-origin"})
    assert r.status_code == 201


def test_password_change_is_rate_limited(authed, client) -> None:
    client.app.state.login_limiter = type("L", (), {"allow": lambda self, ip: False})()
    r = authed.post("/api/auth/password", json={"current_password": "x", "new_password": "y" * 14})
    assert r.status_code == 429
