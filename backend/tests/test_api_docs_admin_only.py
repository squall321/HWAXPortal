# 포털 API 문서(/openapi.json · /docs · /redoc)는 로그인한 관리자에게만 — 사용자 결정 2026-12-12(docs/access-control/context-notes.md D-10)
import pytest
from fastapi.testclient import TestClient

from app.auth.user_store import UserStore
from app.config import Settings, get_settings
from app.main import app

DOCS = ("/openapi.json", "/docs", "/redoc")


@pytest.fixture()
def env(tmp_path):
    s = Settings(user_store_path=str(tmp_path / "users.sqlite"), local_bootstrap_admins="boss@corp.com")
    app.dependency_overrides[get_settings] = lambda: s
    from app.auth.routes.local import _rl
    _rl.clear()
    with TestClient(app) as c:
        app.state.user_store = UserStore(s)            # 컨텍스트 진입 후 교체(실DB 오염 방지)
        c.post("/auth/local/signup", json={"email": "boss@corp.com", "name": "Boss", "password": "pw123456"})
        c.post("/auth/local/signup", json={"email": "user@corp.com", "name": "User", "password": "pw123456"})
        h = _login(c, "boss@corp.com")
        assert c.post("/auth/local/users/user@corp.com/approve", json={"groups": []}, headers=h).status_code == 200
        c.cookies.clear()
        yield c
    app.dependency_overrides.pop(get_settings, None)


def _login(c, email, pw="pw123456"):
    r = c.post("/auth/local/login", json={"email": email, "password": pw})
    assert r.status_code == 200, r.text
    return {"X-CSRF-Token": c.cookies.get("hwax_csrf")}


def test_로그인_없이는_API_문서를_내주지_않는다(env):
    for path in DOCS:
        r = env.get(path)
        assert r.status_code == 401, (path, r.status_code)
        assert "paths" not in r.text and "swagger" not in r.text.lower(), path


def test_관리자가_아닌_사람에게도_내주지_않는다(env):
    _login(env, "user@corp.com")
    for path in DOCS:
        assert env.get(path).status_code == 403, path


def test_관리자는_전과_같은_문서를_받는다(env):
    _login(env, "boss@corp.com")
    r = env.get("/openapi.json")
    assert r.status_code == 200 and r.json()["info"]["title"] == "HWAX Portal API"
    paths = r.json()["paths"]
    assert "/auth/local/login" in paths and len(paths) > 100, "전체 스키마 — 줄이지 않았다"
    assert not {"/openapi.json", "/docs", "/redoc"} & set(paths), "문서 경로 자체는 스키마에 싣지 않는다"
    for path in ("/docs", "/redoc"):
        h = env.get(path)
        assert h.status_code == 200 and "text/html" in h.headers["content-type"] and "/openapi.json" in h.text, path


def test_FastAPI_기본_문서_경로가_되살아나지_않는다():
    assert (app.docs_url, app.redoc_url, app.openapi_url) == (None, None, None), "기본 셋이 켜지면 관리자 문 없는 경로가 먼저 걸린다"
    hits = [r for r in app.routes if getattr(r, "path", "") in DOCS]
    assert len(hits) == 3 and all(getattr(r, "include_in_schema", True) is False for r in hits), "같은 경로가 둘이면 먼저 등록된 쪽이 이긴다"
