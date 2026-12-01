# '/보고서' 에 실을 사람이 올린 그림의 주인을 포털이 확인해 싣는지 — 그 사람의 그 대화 서버 사본에 남은 주소만(docs/report-figures RF-43)
"""왜 — RF-13 은 챗에 사람이 올린 그림(이력 사람 항목의 images)이 /보고서 에 실리지 않는다고 남겼다. 사용자 결정(12-01) 「짓는다」 — 단 그 사람
대화의 보고서에만(남의 대화 그림은 섞이지 않는다). 이력은 브라우저가 보내고 포털은 주소 꼴만 보므로, 남이 아는 주소를 이력에 넣으면 그대로 간다.
그래서 '/보고서' 턴에 포털이 이 대화의 서버 사본(주인만 — conv_store.get)의 답 meta.user_images 와 맞대 확인한 주소를 report_images 로 싣고,
에이전트 서버(HWAXAgentServer report_figures.upload_lines)는 그 안의 것만 그림 칸으로 싣는다. 고정하는 것.
  · 내 대화에서 올린 그림만 — 남의 대화 · 내 다른 대화 · 서버 사본에 없는 그림은 빠진다(빈 목록도 싣는다 — '확인했는데 없다').
  · '/보고서' 가 아니거나 이력에 그림이 없으면 칸을 싣지 않는다(요청 그대로).
  · 트리거는 에이전트 서버와 같고, 에이전트 서버 ChatRequest 가 그 칸을 받는다(형제 리포 대조).
"""
import ast
import asyncio
import json
from pathlib import Path

import httpx
import pytest

from app.agent import routes as R
from app.auth.provider import Principal
from app.config import Settings

_ENGINE = Path(__file__).resolve().parents[2].parent / "HWAXAgentServer" / "deliberation.py"
_AGENT_APP = Path(__file__).resolve().parents[2].parent / "HWAXAgentServer" / "app.py"
A = "/agent/artifacts/0a1b2c3d4e5f60718293.png"
B = "/agent/artifacts/ffffffffffffffffffff.jpg"


def test_보고서_트리거는_에이전트_서버와_같다():
    if not _ENGINE.exists():
        pytest.skip(f"형제 리포 없음: {_ENGINE}")
    tree = ast.parse(_ENGINE.read_text(encoding="utf-8"))
    (got,) = [ast.literal_eval(n.value) for n in tree.body
              if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) == "REPORT_TRIGGERS"]
    assert tuple(got) == R._REPORT_TRIGGERS


@pytest.mark.parametrize("msg, yes", [("/보고서", True), ("  /보고서 결론", True), ("/report x", True), ("/보고서정리", True),
                                      ("보고서 써 줘", False), ("/심의 x", False), ("", False), (None, False)])
def test_보고서_판정(msg, yes):
    assert R._is_report_message(msg) is yes


def test_에이전트_서버의_요청_꼴에_그_칸이_있다():
    """싣는 칸은 에이전트 서버 ChatRequest 가 받는 칸이어야 한다 — 없는 칸은 조용히 버려진다(pydantic 기본 extra=ignore)."""
    if not _AGENT_APP.exists():
        pytest.skip(f"형제 리포 없음: {_AGENT_APP}")
    tree = ast.parse(_AGENT_APP.read_text(encoding="utf-8"))
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "ChatRequest")
    fields = {s.target.id for s in cls.body if isinstance(s, ast.AnnAssign) and isinstance(s.target, ast.Name)}
    assert "report_images" in fields


def _payload(**kw) -> dict:
    seen: dict = {}

    def upstream(req: httpx.Request) -> httpx.Response:
        seen.update(json.loads(req.read()))
        return httpx.Response(200, stream=httpx.ByteStream(b"event: done\ndata: {}\n\n"), headers={"content-type": "text/event-stream"})

    class _Audit:
        def record(self, **_kw):
            pass

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(upstream)) as client:
            who = Principal(subject="u1", email="u1@hwax.local", display_name="U", groups=[])
            return [c async for c in R._relay_stream(R.ChatRequest(message="/보고서"), who, _Audit(), Settings(_env_file=None), client, **kw)]
    asyncio.run(go())
    return seen


def test_중계는_준_목록을_그대로_싣고_없으면_칸이_없다():
    assert _payload(report_images=[A])["report_images"] == [A]
    assert _payload(report_images=[])["report_images"] == [], "빈 목록도 뜻이 있다 — 확인했는데 없다"
    assert "report_images" not in _payload()


# ── 포털 /agent/chat 을 끝까지 — 진짜 대화 저장소 · 가짜 에이전트 서버 ─────────────────────────────────────────────────────
@pytest.fixture()
def portal():
    """(client, who, sent) — who["p"] 를 바꿔 사람을 바꾼다. 가짜 에이전트 서버는 받은 요청을 sent 에 적고, 그림을 올린 턴(images 가 있는 요청)에는
    user_images 사건으로 그 주소를 돌려준다 — 진짜 에이전트 서버처럼(포털이 답 meta.user_images 에 남긴다)."""
    from fastapi.testclient import TestClient

    from app.deps import principal_pat_or_session
    from app.main import app

    who = {"p": Principal(subject="u1", email="u1@hwax.local", display_name="U1", groups=[])}
    app.dependency_overrides[principal_pat_or_session] = lambda: who["p"]
    sent: list[dict] = []

    def agent(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.read())
        sent.append(body)
        frames = ""
        if body.get("images"):
            frames += f"event: user_images\ndata: {json.dumps({'urls': body['images'][0]['name'].split(',')})}\n\n"
        frames += 'event: result\ndata: {"type": "text", "content": "답"}\n\nevent: done\ndata: {}\n\n'
        return httpx.Response(200, stream=httpx.ByteStream(frames.encode()), headers={"content-type": "text/event-stream"})

    with TestClient(app) as c:
        real = app.state.agent_client
        app.state.agent_client = httpx.AsyncClient(transport=httpx.MockTransport(agent))
        try:
            yield c, who, sent
        finally:
            app.state.agent_client = real
            app.dependency_overrides.pop(principal_pat_or_session, None)


def _conv(c) -> str:
    return c.post("/agent/conversations", json={"title": "t"}).json()["id"]


def _upload_turn(c, cid: str, urls: list[str]) -> None:
    """그림을 올린 턴 — 가짜 에이전트 서버가 그 주소를 user_images 로 돌려주게 이름 칸에 싣는다(이 시험의 이음매)."""
    r = c.post("/agent/chat", json={"message": "이 사진 봐", "conversation_id": cid,
                                    "images": [{"name": ",".join(urls), "mime": "image/png", "data": "iVBORw0KGgo="}]})
    assert r.status_code == 200


def _report(c, cid: str | None, images: list[str], message: str = "/보고서") -> dict:
    hist = [{"role": "user", "content": "이 사진 봐", "images": images}, {"role": "assistant", "content": "답"}]
    r = c.post("/agent/chat", json={"message": message, "history": hist, **({"conversation_id": cid} if cid else {})})
    assert r.status_code == 200
    return r


def test_내_대화에서_올린_그림만_싣는다(portal):
    c, _who, sent = portal
    cid = _conv(c)
    _upload_turn(c, cid, [A])
    meta = [m["meta"] for m in c.get(f"/agent/conversations/{cid}").json()["messages"] if m["role"] == "assistant"]
    assert meta[0]["user_images"] == [A], "서버 사본이 그 주소를 남겼다(확인의 근거)"
    _report(c, cid, [A, B])
    assert sent[-1]["report_images"] == [A], "서버 사본에 없는 B 는 빠진다"
    assert sent[-1]["history"][0]["images"] == [A, B], "이력은 그대로 간다 — 가려내는 것은 에이전트 서버가 report_images 로"


def test_남의_대화_내_다른_대화의_그림은_섞이지_않는다(portal):
    c, who, sent = portal
    mine_a = _conv(c)
    _upload_turn(c, mine_a, [A])
    mine_b = _conv(c)
    _report(c, mine_b, [A])
    assert sent[-1]["report_images"] == [], "내 다른 대화에서 올린 그림은 이 대화의 보고서에 섞이지 않는다"
    who["p"] = Principal(subject="u2", email="u2@hwax.local", display_name="U2", groups=[])
    _report(c, mine_a, [A])
    assert sent[-1]["report_images"] == [], "남의 대화 id 를 대도 그 그림은 내 것이 아니다"
    theirs = _conv(c)
    _report(c, theirs, [A])
    assert sent[-1]["report_images"] == [], "같은 주소를 이력에 넣어도 내 서버 사본에 없으면 빠진다"


def test_대화_id_가_없으면_빈_목록이고_보고서가_아니거나_그림이_없으면_칸이_없다(portal):
    c, _who, sent = portal
    cid = _conv(c)
    _upload_turn(c, cid, [A])
    _report(c, None, [A])
    assert sent[-1]["report_images"] == []
    _report(c, cid, [A], message="이 그림 다시 봐")
    assert "report_images" not in sent[-1], "다른 턴은 요청 그대로"
    _report(c, cid, [])
    assert "report_images" not in sent[-1], "이력에 그림이 없으면 칸이 없다"


def test_저장소를_읽지_못하면_빈_목록이고_턴은_간다(portal, monkeypatch):
    c, _who, sent = portal
    cid = _conv(c)
    _upload_turn(c, cid, [A])
    from app.main import app

    def boom(*_a, **_k):
        raise RuntimeError("database is locked")
    monkeypatch.setattr(app.state.conv_store, "get", boom)
    _report(c, cid, [A])
    assert sent[-1]["report_images"] == []
