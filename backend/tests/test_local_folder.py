# 웹 챗 「내 PC 폴더」 포털 몫(docs/local-workspace §2.2 · §2.4) — 챗 중계의 local_folder 조건 셋 · 결과 창구(세션 + CSRF · 스위치 · 권한 · 주체 이메일 · 상태 그대로 · 상한 없음) · 상태 창구 · 박스 설정
"""에이전트 서버 자리는 httpx.MockTransport 가짜다 — 챗 중계는 app.state.agent_client 를, 결과 창구는 local_folder._client_factory 를 바꿔 끼운다.
화면의 브라우저 실행기(경로 검사 · 여섯 op)는 tests/test_local_folder_front.py 가 node 로 돌려 본다."""
import ast
import json
import os
from pathlib import Path

import httpx
import pytest
import yaml
from fastapi.testclient import TestClient

from app.agent import local_folder as LF
from app.auth.user_store import UserStore
from app.config import Settings, get_settings
from app.main import app

_ROOT = Path(__file__).resolve().parents[2]
_AGENT = "http://agent.test"


class _Turn(httpx.AsyncByteStream):
    """SSE 몸통 — 중계는 aiter_raw 로 읽는다(text= 로 지은 답은 한 번 읽혀 다시 흐르지 않는다)."""

    def __init__(self, frames: list[bytes]):
        self.frames = frames

    async def __aiter__(self):
        for f in self.frames:
            yield f

    async def aclose(self):
        pass


class _Agent:
    """에이전트 서버 대역 — /chat 은 받은 본문을 남기고 짧은 SSE 를 낸다, /local/result 는 정해 둔 답을 낸다."""

    def __init__(self, status=200, body=None, raw: bytes | None = None, down=False):
        self.status, self.body, self.raw, self.down = status, body if body is not None else {"ok": True}, raw, down
        self.chat: list[dict] = []
        self.results: list[dict] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        if self.down:
            raise httpx.ConnectError("refused", request=request)
        if request.url.path == "/chat":
            self.chat.append(json.loads(request.content))
            frames = [b'event: result\ndata: {"type": "text", "content": "ok"}\n\n', b"event: done\ndata: {}\n\n"]
            return httpx.Response(200, stream=_Turn(frames), headers={"content-type": "text/event-stream"})
        assert request.url.path == "/local/result", request.url
        self.results.append(json.loads(request.content))
        if self.raw is not None:
            return httpx.Response(self.status, content=self.raw, headers={"content-type": "text/html"})
        return httpx.Response(self.status, json=self.body)


@pytest.fixture()
def kit(tmp_path, monkeypatch):
    made: list = []

    def _make(*, on=True, agent: _Agent | None = None):
        s = Settings(user_store_path=str(tmp_path / f"u{len(made)}.sqlite"), local_bootstrap_admins="boss@corp.com",
                     local_folder_enabled=on, agent_server_url=_AGENT)
        app.dependency_overrides[get_settings] = lambda: s
        from app.auth.routes.local import _rl
        _rl.clear()
        ag = agent or _Agent()
        transport = httpx.MockTransport(ag.handler)
        monkeypatch.setattr(LF, "_client_factory", lambda timeout: httpx.AsyncClient(timeout=timeout, transport=transport))
        c = TestClient(app)
        c.__enter__()
        app.state.user_store = UserStore(s)
        real = app.state.agent_client
        app.state.agent_client = httpx.AsyncClient(transport=transport)
        made.append((c, real))
        return c, ag

    yield _make
    for c, real in made:
        app.state.agent_client = real
        c.__exit__(None, None, None)
    app.dependency_overrides.pop(get_settings, None)


def _login(c, email, *, boss=None):
    c.post("/auth/local/signup", json={"email": email, "name": email, "password": "pw123456"})
    if boss is not None:
        assert c.post(f"/auth/local/users/{email}/approve", json={"groups": []}, headers=boss).status_code == 200
        c.post("/auth/local/logout", headers=boss)
    assert c.post("/auth/local/login", json={"email": email, "password": "pw123456"}).status_code == 200
    return {"X-CSRF-Token": c.cookies.get("hwax_csrf")}


def _chat(c, h, **body):
    with c.stream("POST", "/agent/chat", json={"message": "폴더 훑어줘", **body}, headers=h) as r:
        return r.status_code, "".join(r.iter_text())


_RES = {"id": "0123456789abcdef0123456789abcdef", "ok": True, "text": "a.txt (3 B)", "error": ""}


# ── 챗 중계 — 세 조건이 다 맞을 때만 싣는다 ──────────────────────────────────────────────────────────────────────

def test_세_조건이_맞으면_local_folder_를_그대로_싣는다(kit):
    c, ag = kit()
    h = _login(c, "boss@corp.com")
    code, text = _chat(c, h, local_folder={"name": "보고서 폴더", "write": True})
    assert code == 200 and "event: done" in text
    assert ag.chat[-1]["local_folder"] == {"name": "보고서 폴더", "write": True}
    _chat(c, h, local_folder={"name": "보고서 폴더"})
    assert ag.chat[-1]["local_folder"] == {"name": "보고서 폴더", "write": False}, "쓰기는 기본 끔"
    _chat(c, h)
    assert "local_folder" not in ag.chat[-1], "폴더를 열지 않은 턴은 칸이 없다(종전 요청 그대로)"


def test_스위치가_끄면_말없이_버린다(kit):
    c, ag = kit(on=False)
    h = _login(c, "boss@corp.com")
    code, _t = _chat(c, h, local_folder={"name": "f", "write": True})
    assert code == 200 and "local_folder" not in ag.chat[-1]


def test_권한이_없으면_말없이_버린다(kit):
    c, ag = kit()
    boss = _login(c, "boss@corp.com")
    h = _login(c, "plain@corp.com", boss=boss)
    code, _t = _chat(c, h, local_folder={"name": "f", "write": False})
    assert code == 200 and "local_folder" not in ag.chat[-1], "feat:local-folder 없음"


def test_PAT_로_온_챗은_싣지_않는다(kit):
    """스크립트 · 개인 Claude 의 챗에는 폴더를 가진 화면이 없다 — 패널 표지(HA-20)와 같은 자세."""
    c, ag = kit()
    h = _login(c, "boss@corp.com")
    pat = c.post("/auth/pat", json={"name": "t", "ttl_days": 1}, headers=h).json()["token"]
    code, _t = _chat(c, {**h, "Authorization": f"Bearer {pat}"}, local_folder={"name": "f", "write": True})
    assert code == 200 and "local_folder" not in ag.chat[-1]


@pytest.mark.parametrize("bad", [{"name": "x" * 201}, {"name": ""}, {"name": "f", "write": "true"}, {"name": "f", "path": "/etc"}])
def test_칸의_꼴이_틀리면_422(kit, bad):
    c, ag = kit()
    h = _login(c, "boss@corp.com")
    code, _t = _chat(c, h, local_folder=bad)
    assert code == 422 and ag.chat == []


# ── 결과 창구 ────────────────────────────────────────────────────────────────────────────────────────────────

def test_결과는_주체_이메일을_붙여_넘기고_답을_그대로_돌려준다(kit):
    c, ag = kit()
    h = _login(c, "boss@corp.com")
    r = c.post("/agent/local/result", json=_RES, headers=h)
    assert r.status_code == 200 and r.json() == {"ok": True}
    assert ag.results == [{**_RES, "user_email": "boss@corp.com"}]


def test_본문의_user_email_은_받지_않는다(kit):
    """누구의 답인지는 검증된 세션 주체에서만 — 본문에 실어 오면 422(남의 호출에 답하는 길을 열지 않는다)."""
    c, ag = kit()
    h = _login(c, "boss@corp.com")
    r = c.post("/agent/local/result", json={**_RES, "user_email": "other@corp.com"}, headers=h)
    assert r.status_code == 422 and ag.results == []


@pytest.mark.parametrize("status,body", [(404, {"code": "unknown_call"}), (409, {"code": "already"}), (200, {"ok": True})])
def test_에이전트_서버의_상태와_본문을_그대로(kit, status, body):
    c, _ag = kit(agent=_Agent(status=status, body=body))
    h = _login(c, "boss@corp.com")
    r = c.post("/agent/local/result", json=_RES, headers=h)
    assert (r.status_code, r.json()) == (status, body)


def test_에이전트_서버가_죽었으면_502(kit):
    c, _ag = kit(agent=_Agent(down=True))
    h = _login(c, "boss@corp.com")
    r = c.post("/agent/local/result", json=_RES, headers=h)
    assert r.status_code == 502 and r.json()["detail"]["code"] == "agent_unreachable"


def test_에이전트_서버의_답이_JSON_이_아니면_502(kit):
    c, _ag = kit(agent=_Agent(status=500, raw=b"<html>oops</html>"))
    h = _login(c, "boss@corp.com")
    r = c.post("/agent/local/result", json=_RES, headers=h)
    assert r.status_code == 502 and r.json()["detail"]["code"] == "agent_bad_reply"


def test_글의_길이에_상한이_없다(kit):
    """사용자 결정 12-01(LW-13) — 큰 파일도 자르지 않고 그대로 넘긴다. 오류 글만 2,000자다."""
    c, ag = kit()
    h = _login(c, "boss@corp.com")
    big = "가" * 3_000_000
    r = c.post("/agent/local/result", json={**_RES, "text": big}, headers=h)
    assert r.status_code == 200 and len(ag.results[-1]["text"]) == 3_000_000
    assert c.post("/agent/local/result", json={**_RES, "ok": False, "error": "x" * 2001}, headers=h).status_code == 422


def test_Bearer_는_받지_않는다(kit):
    c, ag = kit()
    h = _login(c, "boss@corp.com")
    pat = c.post("/auth/pat", json={"name": "t", "ttl_days": 1}, headers=h).json()["token"]
    with_cookie = c.post("/agent/local/result", json=_RES, headers={**h, "Authorization": f"Bearer {pat}"})
    c.cookies.clear()
    only = c.post("/agent/local/result", json=_RES, headers={"Authorization": f"Bearer {pat}"})
    assert (with_cookie.status_code, only.status_code) == (401, 401) and ag.results == []


def test_CSRF_가_없거나_틀리면_403(kit):
    c, ag = kit()
    _login(c, "boss@corp.com")
    assert c.post("/agent/local/result", json=_RES).status_code == 403
    assert c.post("/agent/local/result", json=_RES, headers={"X-CSRF-Token": "forged"}).status_code == 403
    assert ag.results == []


def test_권한이_없으면_403(kit):
    c, ag = kit()
    boss = _login(c, "boss@corp.com")
    h = _login(c, "plain@corp.com", boss=boss)
    r = c.post("/agent/local/result", json=_RES, headers=h)
    assert r.status_code == 403 and "feat:local-folder" in r.text and ag.results == []


def test_본문은_인증_CSRF_권한을_본_뒤에_읽는다(kit):
    """본문 칸을 함수 인자로 두면 FastAPI 가 의존성보다 먼저 통째로 읽고 풀어, 로그인하지 않은 요청도 상한 없는 본문을 포털 메모리에 올릴 수 있었다
    (12-04 반대 검토) — 인증 전의 깨진 본문이 422 가 아니라 401 이면 본문을 읽기 전에 막은 것이다."""
    c, ag = kit()
    bad = {"content": b"{not json", "headers": {"content-type": "application/json"}}
    assert c.post("/agent/local/result", **bad).status_code == 401
    h = _login(c, "boss@corp.com")
    assert c.post("/agent/local/result", content=b"{not json", headers={**h, "content-type": "application/json"}).status_code == 422
    assert c.post("/agent/local/result", json=_RES, headers=h).status_code == 200 and len(ag.results) == 1


def test_스위치가_끄면_인증보다_먼저_404(kit):
    c, ag = kit(on=False)
    anon = c.post("/agent/local/result", json=_RES)
    h = _login(c, "boss@corp.com")
    full = c.post("/agent/local/result", json=_RES, headers=h)
    assert (anon.status_code, full.status_code) == (404, 404) and anon.text == full.text and ag.results == []


# ── 상태 창구 ────────────────────────────────────────────────────────────────────────────────────────────────

def test_상태는_스위치와_권한을_말한다(kit):
    c, _ag = kit()
    boss = _login(c, "boss@corp.com")
    assert c.get("/agent/local/status").json() == {"enabled": True, "reason": None}
    _login(c, "plain@corp.com", boss=boss)
    assert c.get("/agent/local/status").json() == {"enabled": False, "reason": "permission"}
    c2, _ag2 = kit(on=False)
    _login(c2, "boss@corp.com")
    assert c2.get("/agent/local/status").json() == {"enabled": False, "reason": "off"}


def test_상태는_로그인해야_본다(kit):
    c, _ag = kit()
    assert c.get("/agent/local/status").status_code == 401


# ── 박스 설정 · 권한표 ───────────────────────────────────────────────────────────────────────────────────────

def test_스위치_기본은_켬이고_권한은_보통_권한이다():
    assert Settings().local_folder_enabled is True
    raw = yaml.safe_load((_ROOT / "backend/config/access.yaml").read_text(encoding="utf-8"))
    feat = next(f for f in raw["features"] if f["id"] == "local-folder")
    assert feat["label"] and feat["desc"] and not feat.get("grant_only"), "보통 권한 — \"*\" 에 딸려 온다"
    assert LF.FEATURE == "feat:local-folder"


def test_infra_env_의_스위치를_포털_컨테이너에_넘긴다():
    """infra/.env 에 끈 값이 포털에 닿지 않으면 끈 줄 아는데 켜져 있다 — start.sh 가 값이 있을 때만 명시해서 넘긴다(다른 스위치와 같다)."""
    start = (_ROOT / "infra/scripts/start.sh").read_text(encoding="utf-8")
    loop = start.split("LF_ENVS=()", 1)[1].split("done", 1)[0]
    assert "LOCAL_FOLDER_ENABLED" in loop and '[ -n "${!k:-}" ] && LF_ENVS+=' in loop
    assert '${LF_ENVS[@]+"${LF_ENVS[@]}"}' in start.split('"$APPTAINER" instance start', 1)[1].split('"$PORTAL_SIF"', 1)[0]
    ex = (_ROOT / "infra/.env.example").read_text(encoding="utf-8")
    assert "# LOCAL_FOLDER_ENABLED=0" in ex and "\nLOCAL_FOLDER_ENABLED" not in ex, "env-sync 가 끈 값을 옮겨 적지 않게 — 기본 켬"


def test_에이전트_서버_요청_칸과_결과_창구가_있다():
    """형제 에이전트 서버에 A-서버 반쪽(local_folder.py)이 들어왔으면 ChatRequest 에 같은 칸과 /local/result 창구가 있어야 한다 — 없으면 칸이 조용히
    버려져 폴더를 연 턴이 보통 챗으로 돈다."""
    ag = Path(os.environ.get("HWAX_AGENT_REPO") or _ROOT.parent / "HWAXAgentServer")
    if not (ag / "local_folder.py").exists():
        pytest.skip(f"형제 에이전트 서버에 폴더 도구가 아직 없다({ag}) — 실어도 그쪽 ChatRequest 가 버린다")
    src = (ag / "app.py").read_text(encoding="utf-8")
    cls = next(n for n in ast.parse(src).body if isinstance(n, ast.ClassDef) and n.name == "ChatRequest")
    assert "local_folder" in {s.target.id for s in cls.body if isinstance(s, ast.AnnAssign) and isinstance(s.target, ast.Name)}
    assert '"/local/result"' in src
