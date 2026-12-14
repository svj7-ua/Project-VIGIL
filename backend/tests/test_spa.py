from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def _client(tmp_path: Path) -> TestClient:
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>SPA-INDEX</html>", encoding="utf-8")
    (dist / "assets" / "app.js").write_text("console.log(1)", encoding="utf-8")
    (dist / "favicon.svg").write_text("<svg/>", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("TOP-SECRET", encoding="utf-8")
    settings = Settings(
        environment="test",
        data_dir=tmp_path / "data",
        frontend_dist=dist,
        allowed_hosts=["testserver"],
        _env_file=None,  # type: ignore[call-arg]
    )
    return TestClient(create_app(settings), raise_server_exceptions=False)


def test_spa_routes_fall_back_to_index_with_security_headers(tmp_path: Path) -> None:
    c = _client(tmp_path)
    for path in ("/", "/projects", "/hosts/123"):
        r = c.get(path)
        assert r.status_code == 200 and "SPA-INDEX" in r.text
        assert "default-src 'self'" in r.headers["content-security-policy"]
        assert r.headers["x-frame-options"] == "DENY"
        assert r.headers["cache-control"] == "no-cache"


def test_assets_and_root_files_are_served(tmp_path: Path) -> None:
    c = _client(tmp_path)
    assert c.get("/assets/app.js").text == "console.log(1)"
    assert c.get("/favicon.svg").text == "<svg/>"
    assert "content-security-policy" in c.get("/assets/app.js").headers


def test_path_traversal_never_leaks_files_outside_dist(tmp_path: Path) -> None:
    c = _client(tmp_path)
    for path in (
        "/../secret.txt",
        "/%2e%2e/secret.txt",
        "/..%2fsecret.txt",
        "/assets/../../secret.txt",
    ):
        assert "TOP-SECRET" not in c.get(path).text


def test_unknown_api_routes_stay_json_404(tmp_path: Path) -> None:
    c = _client(tmp_path)
    r = c.get("/api/nope")
    assert r.status_code == 404 and r.json()["error"]["code"] == "error.not_found"
    assert c.get("/api/health").status_code == 200


def test_no_dist_means_no_spa(tmp_path: Path) -> None:
    settings = Settings(
        environment="test",
        data_dir=tmp_path,
        frontend_dist=tmp_path / "missing",
        allowed_hosts=["testserver"],
        _env_file=None,  # type: ignore[call-arg]
    )
    c = TestClient(create_app(settings), raise_server_exceptions=False)
    assert c.get("/").status_code == 404


def test_hostile_paths_never_reach_the_filesystem(tmp_path: Path) -> None:
    c = _client(tmp_path)
    for path in ("%5C%5Cevil%5Cshare%5Cx", "C:%5Cwindows%5Cwin.ini", "%2e%2e/secret.txt", "a%00b"):
        r = c.get(f"/{path}")
        assert r.status_code == 200 and "SPA-INDEX" in r.text, path
        assert "TOP-SECRET" not in r.text
