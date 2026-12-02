# 웹 챗 대화 대상 핀의 포털 몫(docs/request-1125 WD-10 (가)) — 찾기 · 채우기 창구 · 챗 요청 target 칸의 꼴 · 중계 조건 · 사람 발화 meta 에 남기기
"""받아들이는 기준(R25-32).
  · 찾기(GET /agent/target/projects) · 채우기(GET /agent/target/resolve) — 그 사람의 PAT 로 리스크 앱 도구(게이트웨이 호출 전용 별칭)를 한 번 부른다.
    권한 plat:risk 가 없으면 403 이고 게이트웨이를 부르지 않는다. 게이트웨이 불통은 502(빈 목록으로 바꾸지 않는다). 다른 과제의 답이면 404.
  · 채우기는 과제 · 전작 · ECAD 보드(odb_job_id · 이름 · 모델 · 판) · MCAD · 해석 모델 · 비교 쌍을 리스크 앱 답에서 옮긴다 — 가짜는 리스크 앱
    시험 하네스로 받아 적은 실제 답이다(tests/fixtures/chat_target/risk_answers.json).
  · 챗 요청 target 칸은 닫혀 있고(모르는 칸 · 상한 넘침 422), plat:risk 가 있을 때만 에이전트 서버에 싣고 사람 발화 meta.target 에 남긴다.
  · 칸 이름은 에이전트 서버 chat_target.FIELDS 와 같다(형제 리포를 읽어 견준다).
"""
import ast
import json
from pathlib import Path

import httpx
import pytest
from pydantic import ValidationError

from app.agent import chat_target as T
from app.agent import routes as R

_ROOT = Path(__file__).resolve().parents[2]
_AGENT = _ROOT.parent / "HWAXAgentServer"
_ANS = json.loads((Path(__file__).parent / "fixtures" / "chat_target" / "risk_answers.json").read_text(encoding="utf-8"))
PID = _ANS["risk_next_step"]["project"]["id"]


# ── 꼴 ─────────────────────────────────────────────────────────────────────────────────────

def test_채우기는_리스크_앱_답에서_과제_보드_설계를_옮긴다():
    t = T.target_of(_ANS["risk_next_step"])
    assert t == {"risk_project_id": PID, "code": "CAP-1", "name": "ECAD 자격", "stage": "DV1",
                 "ecad_job_id": "c839098f46a23a50", "ecad_name": "PRJ-ALPHA / SM-X100 / Main / 0.7", "ecad_model": "SM-X100",
                 "ecad_revision": "0.7", "mcad_project_id": "001a02ba21cd51064a68c35"}
    T.ChatTarget(**t)   # 채운 값은 그대로 챗 요청 칸이 된다


def test_찾기는_과제_행만_옮기고_넘치면_truncated():
    rows = T.project_rows(_ANS["risk_list_projects"])
    assert rows == {"rows": [{"id": PID, "code": "CAP-1", "name": "ECAD 자격", "stage": "DV1", "my_role": "owner"}],
                    "count": 1, "truncated": False}
    many = {"projects": [{"id": f"p{i}"} for i in range(T.PROJECTS_MAX + 3)] + ["x", {"code": "id 없음"}]}
    out = T.project_rows(many)
    assert len(out["rows"]) == T.PROJECTS_MAX and out["count"] == T.PROJECTS_MAX + 3 and out["truncated"] is True


@pytest.mark.parametrize("bad", [{"risk_project_id": ""}, {"risk_project_id": "p", "evil": 1}, {"risk_project_id": "p", "net": "n" * 121},
                                 {"code": "RX"}])
def test_챗_요청_대상_칸은_닫혀_있다(bad):
    with pytest.raises(ValidationError):
        R.ChatRequest(message="m", target=bad)


def test_칸_이름은_에이전트_서버와_같다():
    p = _AGENT / "chat_target.py"
    if not p.exists():
        pytest.skip("형제 에이전트 서버 리포 없음")
    tree = ast.parse(p.read_text(encoding="utf-8"))
    node = next(n for n in tree.body if isinstance(n, ast.AnnAssign) and getattr(n.target, "id", "") == "FIELDS")
    fields = ast.literal_eval(node.value)
    assert set(fields) == set(T.ChatTarget.model_fields)
    for k, cap in fields.items():
        meta = [m for m in T.ChatTarget.model_fields[k].metadata if hasattr(m, "max_length")]
        assert meta and meta[0].max_length == cap, k


# ── 찾기 · 채우기 창구 ─────────────────────────────────────────────────────────────────────────

@pytest.fixture()
def api(monkeypatch):
    from fastapi.testclient import TestClient

    from app.auth.provider import Principal
    from app.deps import principal_pat_or_session
    from app.main import app

    seen = []
    state = {"groups": ["feat:chat", "plat:risk"], "raise": None, "reply": None}
    app.dependency_overrides[principal_pat_or_session] = lambda: Principal(
        subject="u1", email="u1@hwax.local", display_name="U", groups=state["groups"])

    async def mcp(url, pat, tool, args, timeout=90.0):
        seen.append({"pat": pat, "tool": tool, "args": args})
        if state["raise"]:
            raise state["raise"]
        if state["reply"] is not None:
            return state["reply"]
        return _ANS["risk_list_projects"] if tool == T.LIST_CALL else _ANS["risk_next_step"]
    monkeypatch.setattr(R._upload, "mcp_call", mcp)
    monkeypatch.setattr(R, "_chat_user_pat", lambda *a, **k: "chat-pat")

    def get(path: str, **params):
        with TestClient(app) as c:
            return c.get(path, params=params)

    try:
        yield get, seen, state
    finally:
        app.dependency_overrides.pop(principal_pat_or_session, None)


def test_찾기와_채우기는_그_사람의_PAT_로_리스크_앱_도구를_부른다(api):
    get, seen, _ = api
    r = get("/agent/target/projects")
    assert r.status_code == 200, r.text
    assert r.json()["rows"][0]["id"] == PID and r.json()["tool"] == "heaxhwax_risk_risk_list_projects"
    r = get("/agent/target/resolve", project_id=f" {PID} ")
    assert r.status_code == 200, r.text
    assert r.json()["target"]["ecad_job_id"] == "c839098f46a23a50"
    assert seen == [{"pat": "chat-pat", "tool": "heaxhwax_risk_risk_list_projects", "args": {}},
                    {"pat": "chat-pat", "tool": "heaxhwax_risk_risk_next_step", "args": {"project_id": PID}}]


def test_리스크_권한이_없으면_403_이고_부르지_않는다(api):
    get, seen, state = api
    state["groups"] = ["feat:chat"]
    assert get("/agent/target/projects").status_code == 403
    assert get("/agent/target/resolve", project_id=PID).status_code == 403
    assert seen == []


def test_다른_과제의_답이면_404(api):
    get, _seen, state = api
    state["reply"] = {"projects": [], "next": []}       # 과제를 못 찾은 길잡이 답(과제 칸이 없다)
    assert get("/agent/target/resolve", project_id=PID).status_code == 404


@pytest.mark.parametrize("exc", [httpx.ConnectError("게이트웨이가 없다"), httpx.ReadTimeout("늦다"), json.JSONDecodeError("x", "<html>", 0)])
def test_게이트웨이_불통은_502(api, exc):
    get, _seen, state = api
    state["raise"] = exc
    for path, params in (("/agent/target/projects", {}), ("/agent/target/resolve", {"project_id": PID})):
        r = get(path, **params)
        assert r.status_code == 502 and "게이트웨이 응답 실패" in r.json()["detail"], path


def test_도구_오류는_그_까닭을_502_로(api):
    get, _seen, state = api
    state["raise"] = R.AuthError("heaxhwax_risk_risk_next_step: forbidden — 이 플랫폼 허가가 없다", status_code=502)
    r = get("/agent/target/resolve", project_id=PID)
    assert r.status_code == 502 and "forbidden" in r.json()["detail"]


class _Frames(httpx.AsyncByteStream):
    """SSE 몸통 — 중계는 aiter_raw 로 읽는다(content= 로 지은 답은 한 번 읽혀 다시 흐르지 않는다, test_local_folder 와 같다)."""

    def __init__(self, frames: list[bytes]):
        self.frames = frames

    async def __aiter__(self):
        for f in self.frames:
            yield f

    async def aclose(self):
        pass


# ── 중계 · 남기기 ───────────────────────────────────────────────────────────────────────────────

def test_중계는_리스크_권한이_있을_때만_target_을_싣는다():
    import asyncio
    import types

    from app.auth.provider import Principal

    sent = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        return httpx.Response(200, stream=_Frames([b"event: done\ndata: {}\n\n"]), headers={"content-type": "text/event-stream"})

    body = R.ChatRequest(message="이 보드 전원 넷 봐줘", target={"risk_project_id": PID, "ecad_job_id": "c839098f46a23a50", "net": "VBAT"})
    from app.config import Settings
    settings = Settings(agent_server_url="http://agent.test")

    async def run(groups):
        p = Principal(subject="u1", email="u1@hwax.local", display_name="U", groups=groups)
        audit = types.SimpleNamespace(record=lambda **_k: None)
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return [c async for c in R._relay_stream(body, p, audit, settings, client)]
    asyncio.run(run(["feat:chat", "plat:risk"]))
    asyncio.run(run(["feat:chat"]))
    assert sent[0]["target"] == {"risk_project_id": PID, "ecad_job_id": "c839098f46a23a50", "net": "VBAT"}
    assert "target" not in sent[1], "리스크 권한이 없으면 싣지 않는다"


def _fe():
    import shutil
    fe = _ROOT / "frontend"
    if not (fe / "node_modules/typescript").exists() or not shutil.which("node"):
        pytest.skip("frontend node_modules(typescript) 또는 node 가 없다")
    from tests.test_front_window_payload import _node
    return _node


def test_화면은_마지막_사람_발화의_핀을_아는_칸만_되살린다():
    node = _fe()
    files = ["api/conversations.api.ts", "state/chatStore.ts"]
    pin = {"risk_project_id": PID, "code": "CAP-1", "ecad_job_id": "c839098f46a23a50", "net": "VBAT", "evil": "x", "stage": 3}

    def conv(*metas):
        msgs = []
        for i, m in enumerate(metas):
            msgs += [{"id": f"u{i}", "role": "user", "content": "q", "meta": m, "created_at": 1},
                     {"id": f"a{i}", "role": "assistant", "content": "a", "meta": None, "created_at": 2}]
        return {"id": "c1", "title": "t", "kind": "chat", "source": "web", "created_at": 1, "updated_at": 2, "messages": msgs}
    script = "const c = require('./api/conversations.api.js'); out(c.serverConvToLocal(input).target ?? null);"
    assert node(files, script, conv({"target": pin})) == {"risk_project_id": PID, "code": "CAP-1", "ecad_job_id": "c839098f46a23a50",
                                                          "net": "VBAT"}, "모르는 칸 · 글이 아닌 값은 버린다(다시 보내면 422)"
    assert node(files, script, conv({"target": pin}, None)) is None, "뗀 뒤의 발화가 마지막이면 핀이 없다"
    assert node(files, script, conv({"target": {"code": "RX"}})) is None, "과제 id 가 없으면 없음"
    keys = node(files, "const c = require('./api/conversations.api.js'); out(c.TARGET_KEYS);", None)
    assert set(keys) == set(T.ChatTarget.model_fields), "화면이 옮기는 칸 = 포털 칸"


def test_핀은_사람_발화_meta_에_남는다():
    """고른 전문가와 같은 자리(_pin) — 다른 기기에서 열면 마지막 사람 발화의 것으로 되살린다(화면 conversations.api serverConvToLocal)."""
    src = (_ROOT / "backend" / "app" / "agent" / "routes.py").read_text(encoding="utf-8")
    i = src.index('_pin["target"] = body.target.model_dump(exclude_none=True)')
    assert "_chat_target.FEATURE in principal.groups" in src[i - 300:i]
    front = (_ROOT / "frontend" / "src" / "api" / "conversations.api.ts").read_text(encoding="utf-8")
    assert "meta.target" in front or "pin.target" in front
