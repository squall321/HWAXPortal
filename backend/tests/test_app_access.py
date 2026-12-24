# 앱 서버가 포털 토큰(PAT)의 주인 · 권한 · 읽기 전용을 묻는 창구(/systems/{id}/access)를 본다(docs/forge-rollout/rest-credential)
"""AI 와 스크립트가 앱의 REST 를 포털 토큰 하나로 부른다. 앱은 토큰을 스스로 풀지 않고 이 창구에 묻는다.
여기서 고정하는 것 — 권한은 지금 원장으로 다시 계산한다(거두면 바로 닫힌다), 폐기 · 만료 · 다른 용도의 토큰과 쿠키만 든 요청은 닫힌다.
"""
import shutil
import time
from pathlib import Path

import jwt
import pytest
from fastapi.testclient import TestClient

from app.access.policy import AccessPolicy
from app.auth.pat_verify import is_read_only
from app.auth.service_pat import service_claims
from app.auth.token_store import TokenStore
from app.auth.user_store import UserStore
from app.catalog.registry import CatalogRegistry
from app.config import Settings, get_settings
from app.main import app

_CONFIG = Path(__file__).resolve().parents[1] / "config"
BOSS, U = "boss@corp.com", "user@corp.com"
_SYSTEMS = """systems:
  - {id: openforge, name: OpenForge, description: d, status: available, integration_type: proxy, category: c}
  - {id: bossforge, name: BossForge, description: d, status: available, integration_type: proxy, category: c, required_role: portal-admin}
"""


def _login(c, email):
    r = c.post("/auth/local/login", json={"email": email, "password": "pw123456"})
    assert r.status_code == 200, r.text
    return {"X-CSRF-Token": c.cookies.get("hwax_csrf")}


@pytest.fixture()
def portal(tmp_path):
    shutil.copy(_CONFIG / "access.yaml", tmp_path / "access.yaml")
    (tmp_path / "systems.yaml").write_text(_SYSTEMS, encoding="utf-8")
    (tmp_path / "routes.env").write_text("", encoding="utf-8")
    s = Settings(_env_file=None, user_store_path=str(tmp_path / "users.sqlite"), local_bootstrap_admins=BOSS,
                 token_store_path=str(tmp_path / "tokens.sqlite"), catalog_path=str(tmp_path / "systems.yaml"),
                 routes_path=str(tmp_path / "routes.env"), access_path=str(tmp_path / "access.yaml"))
    app.dependency_overrides[get_settings] = lambda: s
    from app.auth.routes.local import _rl
    _rl.clear()
    with TestClient(app) as c:
        st = app.state
        keep = (st.user_store, st.access, st.catalog, st.token_store)
        st.user_store, st.access, st.catalog = UserStore(s), AccessPolicy(s), CatalogRegistry(s)
        st.token_store = TokenStore(s)
        for email in (BOSS, U):
            c.post("/auth/local/signup", json={"email": email, "name": email.split("@")[0], "password": "pw123456"})
        h = _login(c, BOSS)
        assert c.post(f"/auth/local/users/{U}/approve", json={"groups": []}, headers=h).status_code == 200
        assert c.patch(f"/auth/access/users/{U}", json={"grants": ["feat:api-token"]}, headers=h).status_code == 200
        yield c
        st.user_store, st.access, st.catalog, st.token_store = keep
    app.dependency_overrides.pop(get_settings, None)


def _pat(c, email, **body):
    """토큰 화면과 같은 길로 낸 PAT. 쿠키는 지운다 — 창구가 쿠키를 보고 통과시키면 드러나게."""
    h = _login(c, email)
    r = c.post("/auth/pat", json={"name": "script", **body}, headers=h)
    assert r.status_code == 200, r.text
    c.cookies.clear()
    return r.json()


def _ask(c, token, system="openforge"):
    return c.get(f"/systems/{system}/access", headers={"Authorization": f"Bearer {token}"})


def _sign(claims):
    ks = app.state.keystore
    return jwt.encode(claims, ks.private_pem, algorithm="RS256", headers={"kid": ks.active_kid})


def _code(r):
    return r.status_code, r.json()["detail"]["code"]


def test_토큰_주인과_읽기_전용을_돌려준다(portal):
    r = _ask(portal, _pat(portal, U)["token"])
    assert r.status_code == 200, r.text
    assert r.json() == {"system": "openforge", "email": U, "name": "user", "read_only": False}
    assert _ask(portal, _pat(portal, U, scopes=["read"])["token"]).json()["read_only"] is True


def test_볼_수_없는_앱과_없는_앱은_똑같이_막는다(portal):
    t = _pat(portal, U)["token"]
    hidden, absent = _ask(portal, t, "bossforge"), _ask(portal, t, "nosuch")
    assert _code(hidden) == _code(absent) == (403, "permission_denied")
    assert hidden.json() == absent.json(), "있는 앱인지 새지 않는다"
    assert _ask(portal, _pat(portal, BOSS)["token"], "bossforge").status_code == 200


def test_거둔_권한은_토큰이_살아_있어도_바로_닫힌다(portal):
    t = _pat(portal, BOSS)["token"]
    assert _ask(portal, t, "bossforge").status_code == 200
    app.state.user_store.set_groups(BOSS, [])
    assert _code(_ask(portal, t, "bossforge")) == (403, "permission_denied"), "토큰에 박힌 관리자 표지로 열리면 안 된다"


def test_정지된_계정은_막는다(portal):
    t = _pat(portal, U)["token"]
    app.state.user_store.set_status(U, "disabled")
    assert _code(_ask(portal, t)) == (403, "account_disabled")


def test_폐기한_토큰은_막는다(portal):
    got = _pat(portal, U)
    r = portal.post("/auth/pat/revoke-self", headers={"Authorization": f"Bearer {got['token']}"})
    assert r.status_code == 200, r.text
    assert _code(_ask(portal, got["token"])) == (401, "token_invalid")


def test_쿠키만_든_요청은_받지_않는다(portal):
    _login(portal, U)
    assert portal.get("/systems/openforge").status_code == 200, "로그인은 되어 있다"
    assert _code(portal.get("/systems/openforge/access")) == (401, "token_required")


def test_만료된_것과_다른_용도와_서비스_토큰은_막는다(portal):
    now = int(time.time())
    base = {"sub": U, "email": U, "scope": "api", "scopes": ["read", "write"], "jti": "t1", "iat": now, "exp": now + 600,
            "aud": ["mcp-gateway"]}
    assert _ask(portal, _sign(base)).status_code == 200, "대조 — 이 꼴은 통과한다"
    for bad in ({"exp": now - 600}, {"aud": ["ste"]}, {"aud": ["mcp-app-panel"]}, {"scope": "launch"}):
        assert _code(_ask(portal, _sign({**base, **bad}))) == (401, "token_invalid"), bad
    svc = service_claims(iss="x", job="core-link", now=now, days=1)
    assert _code(_ask(portal, _sign(svc))) == (401, "token_invalid"), "박스 작업 토큰은 사람이 아니다"
    assert _code(_ask(portal, "not-a-token")) == (401, "token_invalid")


def test_이메일이_없는_토큰은_막는다(portal):
    now = int(time.time())
    t = _sign({"sub": "x1", "scope": "api", "jti": "t2", "iat": now, "exp": now + 600, "aud": ["mcp-gateway"]})
    assert _code(_ask(portal, t)) == (403, "no_email")


def test_읽기_전용_규칙은_게이트웨이와_같다():
    """게이트웨이 test_gateway.py 의 is_read_only 시험과 같은 표다."""
    assert is_read_only({"scopes": ["read"]}) and is_read_only({"scopes": [" READ "]})
    assert not is_read_only({"scopes": ["read", "write"]})
    assert not is_read_only({"scopes": ["chat"]})
    assert not is_read_only({}) and not is_read_only({"scopes": "read"})
