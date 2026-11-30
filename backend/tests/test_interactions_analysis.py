# 상호작용 활용층(M6) — 집계(가공층만 · 소속 5명 묶음) · 실패 지도와 요청서 초안 · 평가셋 내보내기 · 지식 후보(두 사람 승인 → AIDataHub) · 창구 권한 · 감사
"""원장은 임시 폴더, AIDataHub 는 HTTP 대역(MockTransport)이다 — 떠 있는 서비스를 부르지 않는다. 글은 가짜다."""
import asyncio
import json
import re

import httpx
import pytest
from tests.test_interactions import _login, env  # noqa: F401 — env 는 픽스처

from app.config import Settings
from app.interactions import analysis
from app.interactions.store import InteractionStore
from app.main import app


@pytest.fixture()
def s(tmp_path):
    return Settings(_env_file=None, interactions_enabled=True, interactions_store_path=str(tmp_path / "ix.sqlite"),
                    interactions_ingest_s=0, embed_base_url="http://aidh.test")


@pytest.fixture()
def st(s):
    store = InteractionStore(s)
    yield store
    store.close()


def _layer(st, rows):
    """가공본 줄들 — 사건(원문 자리)을 먼저 만들고 그 id 에 가공본을 단다 → 사건 id 목록."""
    import time
    now = int(time.time())
    st.put_events([{"ts": now, "surface": r.get("surface", "web_chat"), "actor": "x@example.com", "input": "q", "source": "t",
                    "source_ref": f"r{i}"} for i, r in enumerate(rows)])
    ids = {st.get(i["id"])["source_ref"]: i["id"] for i in st.search(limit=200)["items"]}
    st.put_processed([{"event_id": ids[f"r{i}"], "ts": now, "surface": r.get("surface", "web_chat"), **r} for i, r in enumerate(rows)])
    return [ids[f"r{i}"] for i in range(len(rows))]


# ── 집계 ────────────────────────────────────────────────────────────────────────
def test_집계는_가공층만_읽고_소속은_다섯_명_이상만_이름을_보인다(st):
    rows = [{"pseudo": f"p-a{i}", "affiliation": "CAEG", "intent": "조회", "topic": "힌지", "signals": ["ok"], "app": "step_forge"}
            for i in range(5)]
    rows += [{"pseudo": f"p-b{i}", "affiliation": "작은팀", "intent": "해석", "topic": "적층", "signals": ["tool_not_found"]} for i in range(2)]
    rows += [{"pseudo": "p-c0", "affiliation": "다른팀", "signals": ["tool_error"], "app": "step_forge"}]
    _layer(st, rows)
    ag = analysis.aggregate(st, 30)
    assert ag["events"] == 8 and ag["people"] == 8 and ag["k_min"] == 5
    assert ag["affiliations"] == [{"affiliation": "CAEG", "events": 5, "people": 5}], "5명 미만 소속은 이름을 보이지 않는다"
    assert ag["affiliations_hidden_events"] == 3, "접은 묶음도 5명 미만이면 숨기고 수만"
    assert ag["by_signal"]["tool_not_found"] == 2 and ag["by_signal"]["ok"] == 5 and ag["by_intent"] == {"조회": 5, "해석": 2}
    assert ag["topics"][0] == {"topic": "힌지", "events": 5, "people": 5}
    assert ag["demand"] == [{"topic": "적층", "not_found": 2, "events": 2}], "답할 도구가 없던 질문의 주제"
    assert "작은팀" not in json.dumps(ag, ensure_ascii=False) and "x@example.com" not in json.dumps(ag)


def test_소속_묶음이_다섯_명을_넘으면_한_칸으로_보인다(st):
    _layer(st, [{"pseudo": f"p-{i}", "affiliation": f"팀{i}", "signals": ["ok"]} for i in range(6)])
    ag = analysis.aggregate(st, 30)
    assert ag["affiliations"] == [{"affiliation": analysis.FOLDED, "events": 6, "people": 6}] and ag["affiliations_hidden_events"] == 0


# ── 실패 지도 ───────────────────────────────────────────────────────────────────
def test_실패_지도와_요청서_초안은_가린_사례만_싣는다(st):
    _layer(st, [{"app": "step_forge", "tool": "measure", "signals": ["tool_error"], "masked_output": "timeout [가림:메일] 끝"},
                {"app": "step_forge", "tool": "measure", "signals": ["ok"]},
                {"app": "step_forge", "tool": "describe", "signals": ["tool_not_found"]},
                {"app": "signalforge", "tool": "digest", "signals": ["ok"]}])
    fm = analysis.failure_map(st, 30)
    sf = fm["apps"][0]
    assert sf["app"] == "step_forge" and sf["total"] == 3 and sf["failures"] == 2 and sf["rate"] == round(2 / 3, 3)
    assert {t["tool"] for t in sf["tools"]} == {"measure", "describe"} and fm["apps"][1]["failures"] == 0
    md = analysis.request_draft(st, "step_forge", 30)
    assert md.startswith("# step_forge — 상호작용 실패 지도 요청서 초안") and "`measure`" in md and "timeout [가림:메일] 끝" in md
    assert "| tool_error | 1 |" in md and "원문 아님" in md
    with pytest.raises(LookupError):
        analysis.request_draft(st, "없는앱", 30)


# ── 평가셋 내보내기 ─────────────────────────────────────────────────────────────
def test_도구_검색_정답_후보는_게이트웨이_평가셋_줄_꼴이다(st):
    import time
    now = int(time.time())
    ev = lambda ref, q, outs: {"ts": now + int(ref), "surface": "tool_search", "input": q, "output": "", "source": "tool_search",  # noqa: E731
                               "source_ref": ref, "meta": {"outcomes": outs}}
    st.put_events([ev("1", "단면 보기 a@b.co", [{"t": "step_forge:section", "r": 2, "ok": True}, {"t": "step_forge:view", "r": 1, "ok": True}]),
                   ev("2", "단면   보기 a@b.co", [{"t": "step_forge:atlas", "r": 3, "ok": True}]),
                   ev("3", "실패만", [{"t": "x:y", "r": 1, "ok": False}]),
                   ev("4", "아무것도 안 부름", []),
                   ev("5", "꼴이 틀린 정답", [{"t": "콜론없음", "r": 1, "ok": True}])])
    pairs = analysis.search_pairs(st, 30)
    assert len(pairs) == 1
    p = pairs[0]
    assert p["query"] == "단면 보기 [가림:메일]" and p["gold"] == ["step_forge:view", "step_forge:section", "step_forge:atlas"]
    assert p["source"] == "interactions" and p["reviewed"] is False and re.fullmatch(r"ix-[0-9a-f]{10}", p["id"])
    assert set(p) >= {"id", "query", "gold", "source", "reviewed", "ref", "note"}, "게이트웨이 tool_search_eval/pairs.jsonl 의 줄 칸"
    assert all(re.fullmatch(r"[^:\s]+:\S+", g) for g in p["gold"]), "/search-review 의 정답 꼴"


def test_재생_질문은_대화마다_첫_사람_발화를_가려_한_줄씩(st):
    import time
    now = int(time.time())
    c = lambda ref, cid, seq, text, surface="web_delib": {"ts": now + int(ref), "surface": surface, "conv_id": cid, "turn_id": str(seq),  # noqa: E731
                                                         "input": text, "source": "conversations", "source_ref": ref}
    st.put_events([c("1", "d1", 2, "그럼 그건?"), c("2", "d1", 1, "/심의 힌지\n크랙 원인 gildong.hong@example.com"),
                   c("3", "d2", 1, "적층 비대칭 영향"), c("4", "d3", 1, "적층 비대칭 영향"), c("5", "d4", 1, "짧음"),
                   c("6", "w1", 1, "웹 챗 질문입니다", "web_chat")])
    qs = analysis.replay_questions(st, 30)
    assert qs[:2] == ["힌지 크랙 원인 [가림:메일]", "적층 비대칭 영향"] and qs[2] == "웹 챗 질문입니다" and len(qs) == 3
    assert analysis.replay_questions(st, 30, ("web_chat",)) == ["웹 챗 질문입니다"]
    text = analysis.replay_text(qs, 30)
    lines = [ln for ln in text.splitlines() if ln and not ln.startswith("#")]
    assert lines == qs, "delib_ab --questions 가 읽는 꼴 — 한 줄에 하나 · # 은 주석"


# ── 지식 후보 → AIDataHub ───────────────────────────────────────────────────────
def test_AIDataHub_로_보내는_기록은_승인자_머리와_외부_id_를_싣는다(s):
    cand = {"id": "c1", "title": "힌지 강도 FAQ", "question": "힌지 강도는?", "answer": "120 MPa", "agent_key": "mech-hinge",
            "decided_by": "ok@example.com", "decided_at": 5}
    seen = []

    def h(req):
        seen.append(req)
        return httpx.Response(200, json={"ok": 1, "results": [{"id": "DOC-HE-CAE-2026-0000000009", "action": "inserted"}]})

    async def go(settings):
        async with httpx.AsyncClient(transport=httpx.MockTransport(h)) as cli:
            return await analysis.send_knowledge(settings, cand, cli)
    with pytest.raises(analysis.SendOff):
        asyncio.run(go(s))
    keyed = s.model_copy(update={"interactions_aidh_api_key": "aidh-k", "interactions_aidh_record": {"group": "QA", "tags": ["faq"]}})
    assert asyncio.run(go(keyed)) == {"id": "DOC-HE-CAE-2026-0000000009", "action": "inserted"}
    req = seen[0]
    assert str(req.url).startswith("http://aidh.test/api/records/import?") and req.headers["x-api-key"] == "aidh-k"
    assert dict(req.url.params) == {"auto_seq": "true", "external_source": analysis.AIDH_SOURCE}
    rec = json.loads(req.content)["records"][0]
    assert rec["_external_id"] == "c1" and rec["group"] == "QA" and rec["team"] == "HE" and rec["status"] == "approved"
    assert rec["agents"] == ["mech-hinge"] and rec["tags"] == ["faq", "interactions"] and rec["content"]["approved_by"] == "ok@example.com"
    err = lambda req: httpx.Response(200, json={"results": [{"error": "title is required"}]})  # noqa: E731

    async def bad():
        async with httpx.AsyncClient(transport=httpx.MockTransport(err)) as cli:
            return await analysis.send_knowledge(keyed, cand, cli)
    with pytest.raises(RuntimeError, match="title is required"):
        asyncio.run(bad())


# ── 창구 ────────────────────────────────────────────────────────────────────────
NEW_ROUTES = [("GET", "/interactions/admin/aggregate"), ("GET", "/interactions/admin/failure-map"),
              ("GET", "/interactions/admin/failure-map/request?app=x"), ("GET", "/interactions/admin/export/search-pairs"),
              ("GET", "/interactions/admin/export/replay"), ("GET", "/interactions/admin/capacity"), ("GET", "/interactions/admin/knowledge"),
              ("POST", "/interactions/admin/knowledge"), ("POST", "/interactions/admin/knowledge/x/decide"),
              ("POST", "/interactions/admin/knowledge/x/send")]


def test_꺼진_박스는_새_창구도_404(env):  # noqa: F811
    c, box = env
    box["s"] = box["s"].model_copy(update={"interactions_enabled": False})
    h = _login(c, "me@example.com")
    for method, path in NEW_ROUTES:
        assert c.request(method, path, headers=h, json={}).status_code == 404, path


def test_집계는_관리자도_보고_내보내기는_분석가만_감사와_함께(env):  # noqa: F811
    c, box = env
    from app.interactions.routes import store_of
    st = store_of(app, box["s"])
    hb = _login(c, "boss@example.com")
    assert c.get("/interactions/admin/aggregate").status_code == 200, "관리자는 가공층 집계를 본다(원문 없음)"
    assert c.get("/interactions/admin/capacity").json()["now"]["db_bytes"] > 0
    assert c.get("/interactions/admin/export/search-pairs").status_code == 403, "가린 원문 조각이 실린 내보내기는 분석가만"
    assert c.patch("/auth/access/users/boss@example.com", json={"grants": ["feat:interaction-analyst"]}, headers=hb).status_code == 200
    _login(c, "me@example.com")
    assert c.get("/interactions/admin/aggregate").status_code == 403, "관리자도 분석가도 아니면 못 본다"
    _login(c, "boss@example.com")
    r = c.get("/interactions/admin/export/search-pairs")
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/x-ndjson") and "attachment" in r.headers["content-disposition"]
    assert c.get("/interactions/admin/export/replay", params={"surface": "web_delib"}).text.startswith("# 상호작용 원장에서 뽑은")
    assert c.get("/interactions/admin/export/replay", params={"surface": "mcp_call"}).status_code == 422
    assert c.get("/interactions/admin/failure-map/request", params={"app": "없는앱"}).status_code == 404
    assert [x["action"] for x in st.audit_rows()] == ["export_replay", "export_pairs"], "막히거나 없는 것을 낸 부름은 감사에 남지 않는다(낸 것이 없다)"
    detail = c.get("/interactions/status", params={"detail": 1}).json()
    assert detail["layer"] == {"processed": 0, "llm": {}, "vectors": 0} and "process" not in detail, "가공층을 안 켠 박스"


def test_지식_후보는_분석가가_올리고_다른_승인자가_승인해야_보낸다(env, monkeypatch):  # noqa: F811
    c, box = env
    from app.interactions import routes as ix_routes
    st = ix_routes.store_of(app, box["s"])
    st.put_events([{"ts": 10, "surface": "web_chat", "actor": "peer@example.com", "input": "질문", "source": "t", "source_ref": "k1"}])
    eid = st.search()["items"][0]["id"]
    hb = _login(c, "boss@example.com")
    for email, grants in (("boss@example.com", ["feat:interaction-analyst", "feat:interaction-knowledge-approver"]),
                          ("me@example.com", ["feat:interaction-knowledge-approver"])):
        assert c.patch(f"/auth/access/users/{email}", json={"grants": grants}, headers=hb).status_code == 200
    hb = _login(c, "boss@example.com")
    body = {"title": "힌지 FAQ", "question": "힌지 강도 문의 gildong.hong@example.com", "answer": "120 MPa Bearer tok-1", "event_ids": [eid]}
    assert c.post("/interactions/admin/knowledge", json=body).status_code == 403, "세션은 CSRF 없이 쓰지 못한다"
    r = c.post("/interactions/admin/knowledge", json=body, headers=hb)
    assert r.status_code == 200 and r.json()["sources"] == 1, r.text
    cid = r.json()["id"]
    cand = st.knowledge_get(cid)
    assert "[가림:메일]" in cand["question"] and "tok-1" not in cand["answer"] and cand["state"] == "proposed"
    assert c.post(f"/interactions/admin/knowledge/{cid}/decide", json={"verdict": "approve"}, headers=hb).status_code == 403, "올린 사람은 못 정한다"
    hm = _login(c, "me@example.com")
    assert c.get("/interactions/admin/knowledge").json()["send_ready"] is False
    assert c.post("/interactions/admin/knowledge", json=body, headers=hm).status_code == 403, "승인자는 올리지 못한다(분석가 몫)"
    r = c.post(f"/interactions/admin/knowledge/{cid}/decide", json={"verdict": "approve", "note": "좋다"}, headers=hm)
    assert r.json()["state"] == "approved" and r.json()["sent"] is False and "INTERACTIONS_AIDH_API_KEY" in r.json()["why"]
    assert c.post(f"/interactions/admin/knowledge/{cid}/decide", json={"verdict": "reject"}, headers=hm).status_code == 409
    sent = []

    async def fake_send(settings, cand, client=None):
        sent.append(cand["id"])
        return {"id": "DOC-HE-CAE-2026-0000000001", "action": "inserted"}
    monkeypatch.setattr(ix_routes.analysis, "send_knowledge", fake_send)
    r = c.post(f"/interactions/admin/knowledge/{cid}/send", headers=hm)
    assert r.json() == {"state": "sent", "sent": True, "record": {"id": "DOC-HE-CAE-2026-0000000001", "action": "inserted"}} and sent == [cid]
    got = st.knowledge_get(cid)
    assert got["state"] == "sent" and got["decided_by"] == "me@example.com" and got["aidh_record"]["id"].startswith("DOC-")
    assert c.post(f"/interactions/admin/knowledge/{cid}/send", headers=hm).status_code == 409, "보낸 것은 다시 보내지 않는다"
    assert st.erase("peer@example.com")["knowledge_flagged"] == 1 and st.knowledge_get(cid)["source_erased"] is True
