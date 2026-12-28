# SSO 가 보낸 그룹을 보기만 한다 — 권한 · 쿠키 · 토큰에는 들어가지 않는다(docs/sso-groups-view)
"""요청서 4절의 확인 기준을 그대로 옮긴 시험이다. 그룹 이름은 지어낸 값이고, 일부러 관리자 그룹 · 권한 키와 같은 이름을 섞는다 —
그런 이름이 와도 권한이 생기지 않아야 한다."""
import json
import logging
import sqlite3
from xml.sax.saxutils import escape

import pytest
from fastapi.testclient import TestClient
from starlette.requests import Request

from app.auth.provider import Principal
from app.auth.routes.local import _rl
from app.auth.routes.session import complete_login
from app.auth.user_store import SSO_GROUP_LEN, SSO_GROUPS_MAX, UserStore
from app.config import Settings, get_settings
from app.main import app
from tests.test_dept_id_column import _LATER, _dump, _old_db
from tests.test_saml_adfs_shape import CLAIM, _run, needs_keys

GROUP = "http://schemas.xmlsoap.org/claims/Group"
# 포털의 관리자 표지 · 권한 키 · 전권 표지와 같은 이름들
TRICKY = ["portal-admin", "feat:deliberation", "feat:chat-claude", "plat:ste", "*", "CAEG", "예시그룹1"]
OLD_KEYS = {"subject", "email", "display_name", "groups", "department", "affiliation", "entitlements"}
VIEW_KEYS = {"sso_groups", "sso_groups_count", "sso_groups_truncated", "sso_groups_at"}


def _settings(tmp_path, *, on: bool) -> Settings:
    return Settings(_env_file=None, user_store_path=str(tmp_path / "u.sqlite"), local_bootstrap_admins="boss@corp.com",
                    saml_attr_dept_id=CLAIM + "DeptId", saml_attr_groups_view=GROUP if on else "")


@pytest.fixture
def portal(tmp_path):
    """임시 원장으로 도는 포털 — on(True)/on(False) 로 설정을 켜고 끈다. 원장은 그대로 이어진다."""
    _rl.clear()
    with TestClient(app) as c:
        def on(flag: bool) -> TestClient:
            s = _settings(tmp_path, on=flag)
            app.dependency_overrides[get_settings] = lambda: s
            app.state.user_store = UserStore(s)       # 컨텍스트에 들어간 뒤 바꾼다(실제 원장을 건드리지 않게)
            c.app_settings = s
            return c
        yield on
        app.dependency_overrides.pop(get_settings, None)


def _sso(c, email: str, groups: list[str] | None):
    """IdP 와 무관한 뒷부분(complete_login)을 실제로 돌리고 그 사람의 세션으로 바꾼다."""
    attrs = {CLAIM + "DeptId": ["D12345"], **({} if groups is None else {GROUP: groups})}
    req = Request({"type": "http", "method": "POST", "path": "/auth/callback", "headers": [], "query_string": b"",
                   "app": app, "client": ("203.0.113.5", 50000)})
    r = complete_login(principal=Principal(subject=email, email=email, display_name=None, groups=[], attributes=attrs),
                       expected_state=None, settings=c.app_settings, jwt_service=app.state.jwt_service,
                       user_store=app.state.user_store, request=req)
    assert r.status_code == 302 and "error=" not in r.headers["location"]
    c.cookies.clear()
    cookies = {}
    for k, v in r.raw_headers:
        if k == b"set-cookie":
            name, _, rest = v.decode().partition("=")
            cookies[name] = rest.split(";", 1)[0]
            if cookies[name]:
                c.cookies.set(name, cookies[name])
    return cookies


def _boss(c) -> None:
    c.cookies.clear()
    c.post("/auth/local/signup", json={"email": "boss@corp.com", "name": "B", "password": "pw123456"})
    assert c.post("/auth/local/login", json={"email": "boss@corp.com", "password": "pw123456"}).status_code == 200


# ── 설정이 비어 있을 때 — dept_id 말고는 지금과 같다 ──────────────────────────
def test_기본은_꺼짐이고_dept_id_만_는다(portal, tmp_path):
    assert Settings(_env_file=None).saml_attr_groups_view == ""
    c = portal(False)
    _sso(c, "a@corp.com", TRICKY)
    me = c.get("/auth/me").json()
    assert set(me) == OLD_KEYS | {"dept_id"} and me["dept_id"] == "D12345" and me["groups"] == []
    _boss(c)
    assert not any(k.startswith("sso_groups") for u in c.get("/auth/local/users").json() for k in u)
    assert c.get("/auth/local/users/a@corp.com/sso-groups").status_code == 404
    assert c.get("/auth/local/sso-groups").status_code == 404
    with sqlite3.connect(tmp_path / "u.sqlite") as db:
        assert db.execute("SELECT COUNT(*) FROM sso_groups").fetchone()[0] == 0, "꺼져 있으면 값을 받아 두지도 않는다"


# ── 켠 뒤 — 상태 넷이 가려진다 ───────────────────────────────────────────────
def test_안_들어옴_안_옴_0개_받음이_가려지고_다음_로그인에_바뀐다(portal):
    c = portal(False)
    _sso(c, "a@corp.com", ["켜기 전 그룹"])
    c = portal(True)
    view = lambda: {k: v for k, v in c.get("/auth/me").json().items() if k in VIEW_KEYS}  # noqa: E731
    assert view() == {"sso_groups": None, "sso_groups_count": None, "sso_groups_truncated": False, "sso_groups_at": None}
    _sso(c, "a@corp.com", None)
    got = view()
    assert got["sso_groups"] is None and got["sso_groups_count"] is None and got["sso_groups_at"].endswith("+09:00")
    _sso(c, "a@corp.com", [])
    assert (view()["sso_groups"], view()["sso_groups_count"]) == ([], 0)
    _sso(c, "a@corp.com", ["예시그룹1", "예시그룹2"])
    assert (view()["sso_groups"], view()["sso_groups_count"]) == (["예시그룹1", "예시그룹2"], 2)
    _sso(c, "a@corp.com", ["예시그룹3"])
    assert view()["sso_groups"] == ["예시그룹3"], "더하지 않고 새 값으로 바꾼다"


def test_넘으면_자르고_원래_개수와_잘림을_보인다(portal):
    c = portal(True)
    _sso(c, "many@corp.com", [f"G{i}" for i in range(SSO_GROUPS_MAX + 7)])
    me = c.get("/auth/me").json()
    assert (len(me["sso_groups"]), me["sso_groups_count"], me["sso_groups_truncated"]) == (500, 507, True)
    _sso(c, "edge@corp.com", ["가" * SSO_GROUP_LEN] + [f"G{i}" for i in range(SSO_GROUPS_MAX - 1)])
    me = c.get("/auth/me").json()
    assert (len(me["sso_groups"]), me["sso_groups_count"], me["sso_groups_truncated"]) == (500, 500, False)
    _sso(c, "long@corp.com", ["가" * (SSO_GROUP_LEN + 1)])
    me = c.get("/auth/me").json()
    assert (me["sso_groups"], me["sso_groups_count"], me["sso_groups_truncated"]) == (["가" * 256], 1, True)


# ── 권한 · 쿠키 · 토큰에 들어가지 않는다 ──────────────────────────────────────
def test_관리자나_권한_키와_같은_이름이_와도_권한과_쿠키가_그대로다(portal):
    def once(flag):
        c = portal(flag)
        cookies = _sso(c, "a@corp.com", TRICKY)
        me = c.get("/auth/me").json()
        svc = app.state.jwt_service
        claims = [svc.verify_session(cookies["hwax_session"]), svc.verify_refresh(cookies["hwax_refresh"])]
        for cl in claims:
            for k in ("iat", "exp", "jti", "nbf"):
                cl.pop(k, None)
        admin = [c.get(p).status_code for p in ("/auth/local/users", "/auth/local/users/a@corp.com/sso-groups", "/auth/local/sso-groups")]
        return {k: me[k] for k in OLD_KEYS}, claims, {k: len(v) for k, v in cookies.items()}, admin
    off, on = once(False), once(True)
    assert on[:3] == off[:3]
    assert on[0]["groups"] == [] and "예시그룹1" not in json.dumps(on[1], ensure_ascii=False)
    assert on[3] == off[3] == [403, 403, 403], "portal-admin 이라는 그룹이 와도 관리자가 아니다 — 꺼졌는지도 알려 주지 않는다"
    row = app.state.user_store.get("a@corp.com")
    assert (row["groups"], row["grants"], row["affiliation"]) == ([], [], ""), "권한 입력 칸은 그대로다"
    assert not any("sso_group" in k for k in row), "권한 계산이 읽는 행에는 칸이 없다"


def test_개인_토큰에도_실리지_않는다(portal):
    c = portal(True)
    cookies = _sso(c, "a@corp.com", [*TRICKY, "feat:api-token"])
    issue = lambda: c.post("/auth/pat", json={"name": "t"}, headers={"X-CSRF-Token": cookies["hwax_csrf"]})  # noqa: E731
    assert issue().status_code == 403, "feat:api-token 이라는 그룹이 와도 토큰을 만들 권한이 아니다"
    app.state.user_store.set_access("a@corp.com", grants=["feat:api-token"])
    r = issue()
    assert r.status_code in (200, 201), r.text
    import jwt
    claims = jwt.decode(r.json()["token"], options={"verify_signature": False})
    assert "예시그룹1" not in json.dumps(claims, ensure_ascii=False) and "portal-admin" not in json.dumps(claims)


# ── 실패해도 로그인은 계속 · 로그에는 개수만 ──────────────────────────────────
def test_저장이_실패해도_로그인된다_로그에_값이_없다(portal, monkeypatch, caplog):
    c = portal(True)
    with caplog.at_level(logging.DEBUG):
        _sso(c, "a@corp.com", ["비밀스러운그룹", "예시그룹2"])
        assert "SSO 그룹 a@corp.com — 2개" in caplog.text
        monkeypatch.setattr(UserStore, "note_sso_groups", lambda *_a, **_k: (_ for _ in ()).throw(sqlite3.OperationalError("database is locked")))
        _sso(c, "a@corp.com", ["비밀스러운그룹"])
        assert c.get("/auth/me").status_code == 200 and "SSO 그룹 기록 실패(a@corp.com)" in caplog.text
    assert "비밀스러운그룹" not in caplog.text


# ── 보는 곳 ──────────────────────────────────────────────────────────────────
def test_관리자는_개수와_전체와_인원수를_본다(portal):
    c = portal(True)
    _sso(c, "a@corp.com", ["공통", "공통", "가"])
    _sso(c, "b@corp.com", ["공통"])
    _sso(c, "zero@corp.com", [])
    _sso(c, "none@corp.com", None)
    _sso(c, "many@corp.com", ["공통"] + [f"G{i:03}" for i in range(500)])
    _boss(c)
    rows = {u["email"]: u for u in c.get("/auth/local/users").json()}
    assert {e: rows[e]["sso_groups_count"] for e in rows} == {
        "a@corp.com": 3, "b@corp.com": 1, "zero@corp.com": 0, "none@corp.com": None, "many@corp.com": 501, "boss@corp.com": None}
    assert rows["none@corp.com"]["sso_groups_at"] and rows["boss@corp.com"]["sso_groups_at"] is None
    assert all("sso_groups" not in u for u in rows.values()), "목록에는 개수만"
    one = c.get("/auth/local/users/A@corp.com/sso-groups").json()
    assert one["email"] == "a@corp.com" and one["sso_groups"] == ["공통", "공통", "가"] and one["sso_groups_count"] == 3
    assert c.get("/auth/local/users/nobody@corp.com/sso-groups").status_code == 404
    t = c.get("/auth/local/sso-groups").json()
    assert (t["recorded"], t["missing"], t["empty"], t["truncated"]) == (5, 1, 1, 1)
    assert t["groups"][:2] == [{"name": "공통", "users": 3}, {"name": "G000", "users": 1}], "한 사람은 한 번만 센다"


def test_일반_사용자는_본인_값만_본다(portal):
    c = portal(True)
    _sso(c, "a@corp.com", ["가의 그룹"])
    _sso(c, "b@corp.com", ["나의 그룹"])
    assert c.get("/auth/me").json()["sso_groups"] == ["나의 그룹"]
    for p in ("/auth/local/users", "/auth/local/users/a@corp.com/sso-groups", "/auth/local/sso-groups"):
        assert c.get(p).status_code == 403, p
    c.cookies.clear()
    assert c.get("/auth/local/users/a@corp.com/sso-groups").status_code == 401


# ── 기존 원장 ────────────────────────────────────────────────────────────────
def test_옛_원장의_행과_값이_그대로다(tmp_path):
    path = tmp_path / "u.sqlite"
    _old_db(path, columns_added=len(_LATER))
    before = _dump(path)
    s = UserStore(Settings(user_store_path=str(path)))
    s.note_sso_groups("boss@corp.com", ["가"])
    after = _dump(path)
    assert len(after) == len(before)
    for email, old in before.items():
        assert {k: after[email][k] for k in old} == old, email


# ── 서명된 Assertion 으로 끝까지 ─────────────────────────────────────────────
def _attr(values: list[str]) -> str:
    return f'<saml:Attribute Name="{GROUP}">' + "".join(
        f'<saml:AttributeValue xsi:type="xs:string">{escape(v)}</saml:AttributeValue>' for v in values) + "</saml:Attribute>"


@needs_keys
@pytest.mark.parametrize(("values", "count", "kept"), [(None, None, None), ([], 0, 0), (["예시그룹1"], 1, 1),
                                                       ([f"G{i}" for i in range(501)], 501, 500)])
def test_서명된_응답의_그룹이_0개여도_500개를_넘어도_로그인된다(tmp_path, values, count, kept):
    out = _run(tmp_path, env_extra={"SAML_ATTR_GROUPS_VIEW": GROUP}, raw_attrs="" if values is None else _attr(values))
    assert out["status"] == 302 and out["me_status"] == 200, out
    me = out["me"]
    assert me["sso_groups_count"] == count and (me["sso_groups"] is None if kept is None else len(me["sso_groups"]) == kept)
    assert me["sso_groups_at"] and me["groups"] == []
    assert out["cookies"]["hwax_session"] < 1500, "그룹이 쿠키에 실리지 않는다"
    missing = "SAML_ATTR_GROUPS_VIEW=" in out["stderr"]
    assert missing == (values is None), out["stderr"][-1500:]
