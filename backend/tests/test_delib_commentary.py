# 심의 의장 해설(docs/delib-breadth W3) — 중계가 해설을 서버 사본에 남기고, 화면이 새로고침 · 다른 기기에서도 접힌 카드로 되살리는지
"""고정하는 것.
  · 중계 — 에이전트 서버의 delib {kind: commentary, text, model, by} 를 답 meta.delib_commentary 로 남긴다(글은 자르지 않는다 · by 는 claude · llm
    만 · 글이 없으면 남기지 않는다). 해설이 없는 심의 · 챗 답에는 칸이 없다.
  · 화면 — 서버 사본의 meta.delib_commentary 를 delib.commentary 로 되살리고(꼴이 틀리면 없다), 브라우저 사본도 그 칸을 잇는다. 결정문 본문에서는
    해설 절을 빼고(접힌 카드로만 그린다) 그 뒤에 붙은 글은 남긴다.
  · 권한 — feat:chat-claude 는 여전히 개별 허가(grant_only)이고 설명이 의장 해설도 Claude 로 간다고 말한다(DB-4).
"""
from pathlib import Path

import yaml

from tests.test_front_window_payload import _node, pytestmark  # noqa: F401 — 같은 도구가 없으면 같이 건너뛴다
from tests.test_wda_deck_relay import _answer, run  # noqa: F401 — run 은 중계 대역 fixture

_CONV = ["api/conversations.api.ts", "state/chatStore.ts"]
_HEAD = "\n\n---\n\n■ 의장 해설 — glm-test · 배경지식 포함(결정의 근거가 아니다)\n"
_TEXT = "### 1. 결론까지의 논리\n근거 → 결론.\n### 2. 배경지식으로 본 설명\n[배경지식] 일반적으로 그렇다."


# ── 중계 ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_해설을_답_meta_로_남긴다(run):
    msgs = run("/심의 x", [
        ("delib", {"kind": "commentary", "text": _TEXT, "model": "glm-test", "by": "llm"}),
        ("delib", {"kind": "decision", "text": "결정문" + _HEAD + _TEXT}),
        ("done", {}),
    ])
    a = _answer(msgs)
    assert a["content"] == "결정문" + _HEAD + _TEXT
    assert a["meta"]["delib_commentary"] == {"text": _TEXT, "model": "glm-test", "by": "llm"}


def test_꼴이_틀린_해설은_남기지_않거나_칸을_뺀다(run):
    msgs = run("/심의 x", [
        ("delib", {"kind": "commentary", "text": "  ", "model": "glm-test", "by": "llm"}),
        ("delib", {"kind": "decision", "text": "결정문"}),
        ("done", {}),
    ])
    assert "delib_commentary" not in (_answer(msgs)["meta"] or {})
    msgs = run("/심의 x", [
        ("delib", {"kind": "commentary", "text": "해설", "model": 7, "by": "gpt"}),
        ("delib", {"kind": "decision", "text": "결정문"}),
        ("done", {}),
    ])
    assert _answer(msgs)["meta"]["delib_commentary"] == {"text": "해설", "model": ""}


def test_해설이_없는_심의와_챗_답에는_칸이_없다(run):
    msgs = run("/심의 x", [("delib", {"kind": "decision", "text": "결정문"}), ("done", {})])
    assert "delib_commentary" not in (_answer(msgs)["meta"] or {})
    msgs = run("안녕", [("result", {"type": "text", "content": "답"}), ("done", {})])
    assert "delib_commentary" not in (_answer(msgs)["meta"] or {})


# ── 화면 ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def _local(server: list[dict]) -> list[dict]:
    return _node(_CONV, "const a = require('./api/conversations.api.js'); out(a.serverMessagesToLocal(input));", server)


def test_서버_사본에서_해설을_되살린다():
    got = _local([
        {"role": "user", "content": "/심의 x", "ts": 1},
        {"role": "persona", "content": "발언", "persona": "mech-a", "round": 1, "ts": 2},
        {"role": "assistant", "content": "결정문" + _HEAD + _TEXT, "ts": 3,
         "meta": {"delib_commentary": {"text": _TEXT, "model": "claude-opus-5-5", "by": "claude"}}},
    ])
    assert got[-1]["delib"]["commentary"] == {"text": _TEXT, "model": "claude-opus-5-5", "by": "claude"}
    odd = _local([{"role": "persona", "content": "발언", "persona": "p", "round": 1, "ts": 2},
                  {"role": "assistant", "content": "결정문", "ts": 3, "meta": {"delib_commentary": {"text": "해설", "by": "gpt", "model": 3}}}])
    assert odd[-1]["delib"]["commentary"] == {"text": "해설"}, "모르는 by · 글이 아닌 모델은 빼고 글만"
    for bad in ({"text": ""}, {"model": "x"}, ["해설"], "해설"):
        gone = _local([{"role": "persona", "content": "발언", "persona": "p", "round": 1, "ts": 2},
                       {"role": "assistant", "content": "결정문", "ts": 3, "meta": {"delib_commentary": bad}}])
        assert "commentary" not in gone[-1]["delib"], bad
    old = _local([{"role": "persona", "content": "발언", "persona": "p", "round": 1, "ts": 2},
                  {"role": "assistant", "content": "결정문", "ts": 3}])
    assert "commentary" not in old[-1]["delib"], "옛 사본은 종전대로 없다"


def test_브라우저_사본도_해설을_잇는다():
    got = _node(["state/chatStore.ts"], """const s = require('./state/chatStore.js');
s.saveConversations(input, 'p');
out(s.loadConversations('p')[0].messages[0].delib.commentary);""",
                [{"id": "c", "title": "t", "createdAt": 0, "updatedAt": 0, "serverId": "srv",
                  "messages": [{"id": "1", "role": "assistant", "text": "결정문",
                                "delib": {"decision": "결정문", "commentary": {"text": _TEXT, "model": "glm-test", "by": "llm"}}}]}])
    assert got == {"text": _TEXT, "model": "glm-test", "by": "llm"}


def test_결정문_본문에서_해설_절만_뺀다():
    run_js = "const c = require('./components/chat/commentary.js'); out(input.map(([d, k]) => c.withoutCommentary(d, k)));"
    tail = "\n\n📄 Report Archive 보고서 #58 에 저장했다."
    got = _node(["components/chat/commentary.ts"], run_js, [
        ["결정문" + _HEAD + _TEXT + tail, {"text": _TEXT, "model": "glm-test"}],
        ["결정문" + _HEAD + _TEXT, None],
        ["결정문 — 해설 없음", {"text": _TEXT}],
        ["결정문" + _HEAD + "다른 단의 해설", {"text": _TEXT}],
    ])
    assert got == ["결정문" + tail, "결정문" + _HEAD + _TEXT, "결정문 — 해설 없음", "결정문" + _HEAD + "다른 단의 해설"]


def test_화면은_해설_사건을_같은_함수로_읽고_접힌_카드로_그린다():
    src = Path(__file__).resolve().parents[2] / "frontend" / "src"
    ctx = (src / "state/ChatContext.tsx").read_text(encoding="utf-8")
    assert "case 'commentary'" in ctx and "commentaryFromRaw(e)" in ctx
    view = (src / "components/chat/DelibView.tsx").read_text(encoding="utf-8")
    assert '<details className="dv-commentary">' in view and "배경지식 포함 — 결정 근거 아님" in view
    assert "{ id: 'commentary', label: '의장 해설' }" in view


# ── 권한 ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_chat_claude_는_개별_허가이고_의장_해설도_말한다():
    cfg = yaml.safe_load((Path(__file__).resolve().parents[1] / "config/access.yaml").read_text(encoding="utf-8"))
    f = next(x for x in cfg["features"] if x["id"] == "chat-claude")
    assert f["grant_only"] is True and "의장 해설" in f["desc"]
