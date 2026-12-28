# 앱 서버가 부른 사람의 자격으로 StepForge · DynaForge 를 부르는 중계(/systems/{앱}/link/…)를 본다(docs/forge-cad/person-credential)
"""여기서 고정하는 것 — 앱은 토큰을 받지 않는다 · 세션으로 오면 읽기에도 CSRF 값이 있어야 한다 · 게이트웨이에는 그 사람 · 그 사이트 하나의
짧은 토큰만 간다 · 읽기 전용 토큰은 읽기 전용으로 이어진다 · 게이트웨이의 거절은 그대로 오되 401 은 로그인 끊김으로 읽히지 않는다."""
import httpx
import jwt
import pytest

from app.catalog import link
from app.main import app
from tests.test_app_access import BOSS, U, _code, _login, _pat, portal  # noqa: F401 — 같은 포털과 계정을 쓴다

AT = "/systems/openforge/link/step-forge/api/projects"


@pytest.fixture()
def site(monkeypatch):
    """게이트웨이 자리 — 받은 요청과 본문을 적고 정해 둔 답을 차례로 준다(마지막 답은 되풀이)."""
    class Site:
        got, answers = [], [httpx.Response(200, json={"projects": []}, headers={"set-cookie": "a=b", "etag": '"1"'})]
    s = Site()
    s.got, s.closed = [], []

    async def handler(req):
        s.got.append((req, await req.aread()))
        a = s.answers[min(len(s.got), len(s.answers)) - 1]
        if isinstance(a, Exception):
            raise a
        return httpx.Response(a.status_code, stream=httpx.ByteStream(a.content), headers=a.headers)     # 진짜처럼 아직 읽지 않은 답
    real = httpx.AsyncClient

    class Client(real):
        def __init__(self, **kw):
            super().__init__(transport=httpx.MockTransport(handler), **kw)

        async def aclose(self):
            s.closed.append(True)
            await super().aclose()
    monkeypatch.setattr(link.httpx, "AsyncClient", Client)
    return s


def _claims(req):
    return jwt.decode(req.headers["authorization"][7:], options={"verify_signature": False})


def test_화면에서_온_요청은_그_사람의_짧은_토큰으로_게이트웨이에_간다(portal, site):  # noqa: F811
    r = portal.get(AT + "?q=a&q=b", headers=_login(portal, U))
    assert r.status_code == 200 and r.json() == {"projects": []}
    req, _ = site.got[0]
    assert req.url.raw_path == b"/api/step-forge/api/projects?q=a&q=b" and "cookie" not in req.headers
    c = _claims(req)
    assert (c["email"], c["aud"], c["scope"], c["scopes"]) == (U, ["step-forge"], "api", ["link"]) and c["exp"] - c["iat"] == 900
    assert c["jti"].startswith("link-openforge-step-forge-") and "portal-admin" not in c["groups"]
    assert "set-cookie" not in r.headers and r.headers["etag"] == '"1"' and r.headers["content-security-policy"] == "sandbox"
    assert site.closed == [True]


def test_세션으로_오면_읽기에도_CSRF_값이_있어야_한다(portal, site):  # noqa: F811
    h = _login(portal, U)
    assert portal.get(AT).status_code == 403
    assert portal.get(AT, headers={"X-CSRF-Token": h["X-CSRF-Token"] + "x"}).status_code == 403
    portal.cookies.clear()
    assert portal.get(AT, headers=h).status_code == 401
    assert not site.got


def test_토큰으로_온_요청도_되고_읽기_전용은_읽기_전용으로_이어진다(portal, site):  # noqa: F811
    full, read = _pat(portal, U)["token"], _pat(portal, U, scopes=["read"])["token"]
    for tok, want in ((full, ["link"]), (read, ["read"])):
        assert portal.get(AT, headers={"Authorization": f"Bearer {tok}"}).status_code == 200
        assert _claims(site.got[-1][0])["scopes"] == want
        assert site.got[-1][0].headers["authorization"] != f"Bearer {tok}", "받은 토큰을 그대로 넘기지 않는다"
    assert _code(portal.get(AT, headers={"Authorization": "Bearer nope"})) == (401, "token_invalid") and len(site.got) == 2


def test_앱을_쓸_수_없는_사람과_정하지_않은_곳은_거절한다(portal, site):  # noqa: F811
    h = _login(portal, U)
    assert _code(portal.get("/systems/bossforge/link/step-forge/api/projects", headers=h)) == (403, "permission_denied")
    assert _code(portal.get("/systems/nothere/link/step-forge/api/projects", headers=h)) == (403, "permission_denied")
    for other in ("ai-data-hub", "mcp-gateway", "ste"):
        assert _code(portal.get(f"/systems/openforge/link/{other}/x", headers=h)) == (404, "unknown_site")
    assert portal.put(AT, headers=h).status_code == portal.delete(AT, headers=h).status_code == 405
    assert not site.got
    assert portal.get("/systems/bossforge/link/step-forge/api/projects", headers=_login(portal, BOSS)).status_code == 200


def test_본문과_이름의_특수문자는_그대로_간다(portal, site):  # noqa: F811
    h = _login(portal, U) | {"Content-Type": "multipart/form-data; boundary=x", "X-Heax-Sso-Assertion": "sfsso_x", "X-Forwarded-User": BOSS}
    site.answers = [httpx.Response(201, content=b"\x00raw", headers={"content-type": "application/octet-stream"})]
    r = portal.post("/systems/openforge/link/dyna-forge/api/v1/sessions/a%23b%3Fc%25/files", content=b"--x zip", headers=h)
    req, body = site.got[0]
    assert (r.status_code, r.content, body) == (201, b"\x00raw", b"--x zip")
    assert req.url.raw_path == b"/api/dyna-forge/api/v1/sessions/a%23b%3Fc%25/files" and _claims(req)["aud"] == ["dyna-forge"]
    assert req.headers["content-type"] == "multipart/form-data; boundary=x"
    assert "x-heax-sso-assertion" not in req.headers and "x-forwarded-user" not in req.headers


def test_위층의_거절은_그대로_오고_401_만_자격_문제라고_알린다(portal, site):  # noqa: F811
    h = _login(portal, U)
    for code in (403, 404, 409, 413):
        site.answers = [httpx.Response(code, json={"error": "e"})]
        assert portal.get(AT, headers=h).status_code == code
    site.answers = [httpx.Response(401, json={"detail": "assertion_invalid"})]
    r = portal.post(AT, headers=h)
    assert _code(r) == (502, "site_refused") and "assertion_invalid" in r.text


def test_게이트웨이가_낡은_토큰을_버렸으면_읽기만_한_번_다시_부른다(portal, site):  # noqa: F811
    h = _login(portal, U)
    gone = httpx.Response(401, headers={"x-gateway-token-evicted": "1"})
    site.answers = [gone, httpx.Response(200, json=[])]
    assert portal.get(AT, headers=h).status_code == 200 and len(site.got) == 2
    site.got.clear()
    assert portal.post(AT, headers=h).status_code == 502 and len(site.got) == 1
    site.got.clear()
    site.answers = [gone]
    assert portal.get(AT, headers=h).status_code == 502 and len(site.got) == 2


def test_점_둘로_다른_주소로_나가지_못한다(portal, site):  # noqa: F811
    h = _login(portal, U)
    assert _code(portal.get("/systems/openforge/link/step-forge/%2e%2e/%2e%2e/mcp", headers=h)) == (400, "bad_path") and not site.got


@pytest.mark.parametrize("fault, status, code", [(httpx.ReadTimeout("t"), 504, "site_timeout"), (httpx.ConnectTimeout("t"), 502, "site_unreachable"),
                                                 (httpx.ConnectError("x"), 502, "site_unreachable")])
def test_닿지_않는_것과_늦는_것을_가른다(portal, site, fault, status, code):  # noqa: F811
    site.answers = [fault]
    r = portal.get(AT, headers=_login(portal, U))
    assert _code(r) == (status, code) and site.closed == [True]


def test_중계_주소는_앱_창구보다_먼저_잡히지_않는다():
    paths = [r.path for r in app.routes if getattr(r, "path", "").startswith("/systems/{system_id}")]
    assert paths.index("/systems/{system_id}/access") < paths.index("/systems/{system_id}/link/{site}/{path:path}")
