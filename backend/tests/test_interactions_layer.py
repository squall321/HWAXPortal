# 상호작용 가공층(M5) · 용량(M7) — 규칙 칸(가림 · 가명 · 앱 · 결과 신호) · 자리 · LLM(바쁘면 안 부름 · 동시 수 · 실패 시도) · 임베딩 · 지우기 연쇄 · 상태 코드
"""원장 · 원천은 임시 폴더, LLM · 에이전트 서버 · AIDataHub 는 HTTP 대역(MockTransport)이다 — 떠 있는 서비스를 부르지 않는다. 글은 가짜다."""
import asyncio
import json
import time
import types

import httpx
import pytest

from app.agent import conv_search
from app.config import Settings
from app.interactions import capacity, collector, process
from app.interactions.store import InteractionStore

KEY = "pseudo-key-test"


@pytest.fixture()
def s(tmp_path):
    return Settings(_env_file=None, interactions_enabled=True, interactions_store_path=str(tmp_path / "ix.sqlite"),
                    conv_store_path=str(tmp_path / "conv.sqlite"), procedures_store_path=str(tmp_path / "proc.sqlite"),
                    mcp_gateway_url="http://gw.test", gateway_shared_token="sek", interactions_ingest_s=60,
                    interactions_process_s=3600, interactions_process_hours="", interactions_pseudo_key=KEY,
                    interactions_llm_url="http://llm.test/v1", interactions_llm_model="glm-test", interactions_llm_concurrency=2,
                    agent_server_url="http://agent.test", embed_base_url="http://aidh.test")


@pytest.fixture()
def st(s):
    store = InteractionStore(s)
    yield store
    store.close()


def _app(store=None):
    return types.SimpleNamespace(state=types.SimpleNamespace(interaction_store=store))


def conv(ref, seq, role, text, *, ts=1000, cid="c1", meta=None, actor="me@example.com", surface="web_chat"):
    user = role == "user"
    return {"ts": ts, "surface": surface, "actor": actor, "affiliation": "CAEG", "conv_id": cid, "turn_id": str(seq),
            "input": text if user else None, "output": None if user else text, "meta": {"role": role, **(meta or {})},
            "source": "conversations", "source_ref": ref}


def _eid(st, ref):
    return next(i["id"] for i in st.search(limit=200)["items"] if st.get(i["id"])["source_ref"] == ref)


# ── 규칙 ────────────────────────────────────────────────────────────────────────
def test_가명은_키마다_같고_키_없이는_되돌릴_수_없다():
    a = process.pseudonym(KEY, "Me@Example.com")
    assert a == process.pseudonym(KEY, " me@example.com ") and a.startswith("p-") and len(a) == 18
    assert a != process.pseudonym("other-key", "me@example.com") and "example" not in a
    assert process.pseudonym(KEY, None) is None


def test_규칙_칸은_가리고_신호를_세운다(s, st):
    st.put_events([
        conv("u1", 1, "user", "힌지 강도 봐 줘 gildong.hong@example.com", ts=1000),
        conv("a1", 2, "assistant", "답 — 담당 koo.park01", ts=1010, meta={"turn": {"self_check": {"status": "fixed"}, "confirm": [{"tool": "x"}]}}),
        conv("u2", 3, "user", "취소", ts=1020),
        conv("u3", 4, "user", "힌지 강도를 봐 줘요", ts=1030),
        conv("u4", 5, "user", "힌지 강도를 봐 줘", ts=1040),
        conv("p1", 6, "persona", "좌석 발언", ts=1050, surface="web_delib"),
        {"ts": 1100, "surface": "mcp_call", "actor": "me@example.com", "app": "step_forge", "tool": "describe_part", "status": "error",
         "input": {"q": 1}, "output": "error: unknown tool describe_part", "source": "gateway", "source_ref": "g1"},
        {"ts": 1110, "surface": "mcp_call", "actor": "me@example.com", "app": "step_forge", "tool": "measure", "status": "error",
         "output": "timeout", "source": "gateway", "source_ref": "g2"},
        {"ts": 1120, "surface": "tool_search", "input": "단면 보기", "output": "", "meta": {"top": ["step_forge:section"], "outcomes": []},
         "source": "tool_search", "source_ref": "q1"},
        {"ts": 1130, "surface": "tool_search", "input": "적층", "output": "", "source": "tool_search", "source_ref": "q2",
         "meta": {"top": ["step_forge:stackup"], "outcomes": [{"t": "step_forge:stackup", "r": 1, "ok": True}]}},
    ])
    assert process.rules_step(s, st) == 10
    g = lambda ref: st.processed_get(_eid(st, ref))  # noqa: E731
    u1 = g("u1")
    assert "[가림:메일]" in u1["masked_input"] and "gildong" not in u1["masked_input"]
    assert u1["pseudo"] == process.pseudonym(KEY, "me@example.com") and u1["affiliation"] == "CAEG" and u1["day"] == "1970-01-01"
    assert u1["signals"] == ["ok"] and u1["llm_state"] == "pending" and u1["role"] == "user"
    a1 = g("a1")
    assert a1["masked_input"] == u1["masked_input"], "답 줄은 바로 앞 사람 발화(가린 것)를 싣는다"
    assert "[가림:계정]" in a1["masked_output"] and a1["signals"] == ["ok", "self_check_fixed"]
    assert "confirm_rejected" in g("u2")["signals"] and "ok" not in g("u2")["signals"]
    assert g("u4")["signals"] == ["re_asked"], "앞 질문과 비슷하게 다시 물었다"
    assert g("p1")["llm_state"] == "skip", "좌석 발언은 LLM 에 보내지 않는다"
    assert g("g1")["signals"] == ["tool_not_found"] and g("g1")["app"] == "step_forge" and g("g1")["llm_state"] == "skip"
    assert g("g2")["signals"] == ["tool_error"] and g("g2")["role"] == "call"
    assert g("q1")["signals"] == ["tool_not_found"] and g("q1")["app"] == "step_forge"
    assert g("q2")["signals"] == ["ok"]
    assert process.rules_step(s, st) == 0, "가공본이 있는 사건은 다시 짓지 않는다"


def test_자리는_넣은_차례로_밀고_끝_줄이_지워져_다시_쓰인_rowid_도_되돌아본다(s, st, monkeypatch):
    monkeypatch.setattr(process, "RULE_BATCH", 3)
    st.put_events([conv(f"r{i}", i, "user", f"질문 {i}", ts=1000 + i) for i in range(1, 8)])
    assert process.rules_step(s, st) == 7 and int(st.cursor("process")) >= 7
    st.erase("me@example.com")                       # 끝 줄까지 지운다 — 다음 rowid 가 다시 쓰인다
    st.put_events([conv("late", 1, "user", "늦게 온 질문", ts=int(time.time()) + 10, cid="c2")])
    assert process.rules_step(s, st) == 1, "rowid 가 되쓰여도 놓치지 않는다"


# ── LLM · 임베딩 ────────────────────────────────────────────────────────────────
def _handler(calls, *, health=None, llm=None, embed=None):
    def h(req: httpx.Request):
        if req.url.host == "agent.test":
            return httpx.Response(200, json=health if health is not None else {"delib_active": 0, "delib_queued": 0, "review_active": 0})
        if req.url.host == "llm.test":
            calls.append(json.loads(req.content))
            return llm(req) if llm else httpx.Response(200, json={"choices": [{"message": {"content":
                    '설명 앞말 {"summary": "힌지 강도 질문", "topic": "힌지", "intent": "해석", "no_evidence": true} 끝'}}]})
        if req.url.host == "aidh.test":
            body = json.loads(req.content)
            return embed(req) if embed else httpx.Response(200, json={"model": "BAAI/bge-m3", "dim": 3,
                                                                       "vectors": [[0.1, 0.2, 0.3] for _ in body["texts"]]})
        raise AssertionError(f"모르는 곳: {req.url}")
    return h


def _run(app, s, st, handler, now=None):
    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as cli:
            return await process.run_once(app, s, st, client=cli, now=now)
    return asyncio.run(go())


def test_한가하면_LLM_이_요지_주제_의도를_채우고_임베딩한다(s, st, monkeypatch):
    monkeypatch.setitem(conv_search._LAST, "tag", conv_search._LAST["tag"])       # 공간 표지는 프로세스 전역 — 시험 뒤 되돌린다

    async def embed(texts, base, kind="passage", timeout=60.0):
        assert base == "http://aidh.test" and kind == "passage"
        async with httpx.AsyncClient(transport=httpx.MockTransport(_handler([]))) as cli:
            r = await cli.post(f"{base}/api/embed", json={"texts": texts, "kind": kind})
        data = r.json()
        conv_search._LAST["tag"] = conv_search.tag_of(data, data["vectors"])
        return data["vectors"]
    monkeypatch.setattr(conv_search, "embed", embed)
    st.put_events([conv("u1", 1, "user", "힌지 강도 봐 줘 a@b.co"), conv("a1", 2, "assistant", "120 MPa 입니다")])
    calls: list = []
    out = _run(_app(st), s, st, _handler(calls))
    assert out["rules"] == 2 and out["llm"]["done"] == 2 and out["embed"] == 2
    assert all("a@b.co" not in json.dumps(c, ensure_ascii=False) for c in calls), "LLM 에는 가린 글만 간다"
    assert calls[0]["model"] == "glm-test" and calls[0]["temperature"] == 0
    u1, a1 = st.processed_get(_eid(st, "u1")), st.processed_get(_eid(st, "a1"))
    assert (u1["summary"], u1["topic"], u1["intent"], u1["llm_state"]) == ("힌지 강도 질문", "힌지", "해석", "done")
    assert u1["signals"] == ["ok"], "질문 줄은 근거 없음을 세지 않는다"
    assert a1["signals"] == ["no_evidence"], "근거 없는 답은 ok 를 빼고 no_evidence"
    assert st.vector_count() == 2 and st.layer_stats()["llm"] == {"done": 2}
    tag = st._conn.execute("SELECT DISTINCT tag FROM processed_vectors").fetchall()
    assert tag == [("aidh-BAAI_bge-m3-3",)], "벡터마다 임베딩 공간 표지"


@pytest.mark.parametrize("health", [{"delib_active": 1, "delib_queued": 0}, {"delib_active": 0, "delib_queued": 2},
                                    {"delib_active": 0, "delib_queued": 0, "review_active": 3}, {"status": "ok"}])
def test_심의_카드대조가_돌거나_모르면_LLM_을_부르지_않는다(s, st, health):
    st.put_events([conv("u1", 1, "user", "질문")])
    calls: list = []
    app = _app(st)
    out = _run(app, s, st, _handler(calls, health=health))
    assert calls == [] and out["llm"]["done"] == 0 and out["llm"]["busy"]
    assert app.state.interactions_process["llm"]["state"] == "busy"
    assert st.processed_get(_eid(st, "u1"))["llm_state"] == "pending", "다음 주기에 다시"


def test_이_포털에_도는_챗_턴이_있으면_바쁘다(s, st, monkeypatch):
    from app.agent import routes as agent_routes
    st.put_events([conv("u1", 1, "user", "질문")])
    end = agent_routes._turn_begin("cid-x")
    try:
        calls: list = []
        out = _run(_app(st), s, st, _handler(calls))
        assert calls == [] and "챗 턴" in out["llm"]["busy"]
    finally:
        end()


def test_LLM_실패는_줄마다_시도를_세고_세_번이면_멈추며_모두_실패면_단계가_붉다(s, st):
    st.put_events([conv("u1", 1, "user", "질문")])
    app = _app(st)
    bad = lambda req: httpx.Response(200, json={"choices": [{"message": {"content": "JSON 이 아니다"}}]})  # noqa: E731
    for _ in range(3):
        out = _run(app, s, st, _handler([], llm=bad))
        assert "error" in out["llm"], out
    row = st.processed_get(_eid(st, "u1"))
    assert row["llm_state"] == "failed" and row["llm_tries"] == 3 and "JSON" in row["llm_error"]
    assert "failing:process_llm" in process.problems(types.SimpleNamespace(state=types.SimpleNamespace(
        interactions_process=app.state.interactions_process, interactions_process_task=types.SimpleNamespace(done=lambda: False))), s)
    assert _run(app, s, st, _handler([], llm=bad))["llm"] == {"done": 0, "failed": 0, "busy": None, "pending_seen": 0}


def test_LLM_동시_수는_손잡이를_넘지_않는다(s, st):
    st.put_events([conv(f"u{i}", i, "user", f"질문 {i}", cid=f"c{i}") for i in range(6)])
    live, peak = [0], [0]

    async def slow(req):
        live[0] += 1
        peak[0] = max(peak[0], live[0])
        await asyncio.sleep(0.02)
        live[0] -= 1
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"summary": "s", "topic": "t", "intent": "조회"}'}}]})

    def h(req):
        if req.url.host == "llm.test":
            return slow(req)
        return _handler([])(req)

    class T(httpx.AsyncBaseTransport):
        async def handle_async_request(self, request):
            got = h(request)
            return await got if asyncio.iscoroutine(got) else got

    async def go():
        async with httpx.AsyncClient(transport=T()) as cli:
            return await process.llm_step(_app(st), s, st, cli)
    process.rules_step(s, st)
    assert asyncio.run(go())["done"] == 6 and peak[0] == 2


def test_키가_없거나_창_밖이면_돌지_않는다(s, st):
    st.put_events([conv("u1", 1, "user", "질문")])
    app = _app(st)
    nokey = s.model_copy(update={"interactions_pseudo_key": ""})
    assert "INTERACTIONS_PSEUDO_KEY" in _run(app, nokey, st, _handler([]))["rules"]["off"]
    assert st.processed_count() == 0 and process.problems(app, nokey) == ["process_no_key"]
    night = s.model_copy(update={"interactions_process_hours": "1-5"})
    noon_kst = 3 * 3600                              # 1970-01-01 12:00 KST — 창 밖
    assert "창" in _run(app, night, st, _handler([]), now=noon_kst)["window"] and st.processed_count() == 0
    off = s.model_copy(update={"interactions_process_s": 0})
    assert process.problems(app, off) == [] and process.health_view(app, off) is None
    assert process.start(app, off, st) is None


def test_LLM_주소가_비면_규칙만_돌고_꺼짐이다(s, st):
    st.put_events([conv("u1", 1, "user", "질문")])
    out = _run(_app(st), s.model_copy(update={"interactions_llm_url": ""}), st, _handler([]))
    assert out["rules"] == 1 and "INTERACTIONS_LLM_URL" in out["llm"]["off"] and out["embed"] == 0


# ── 지우기 연쇄 ─────────────────────────────────────────────────────────────────
def test_본인_지우기는_가공본_임베딩_지식_후보까지_지운다(s, st):
    st.put_events([conv("u1", 1, "user", "질문"), conv("x1", 1, "user", "남의 질문", actor="peer@example.com", cid="c9")])
    process.rules_step(s, st)
    mine, peer = _eid(st, "u1"), _eid(st, "x1")
    st.put_vectors([(mine, "t", [0.1]), (peer, "t", [0.2])])
    unsent = st.knowledge_add(proposed_by="ana@example.com", title="t", question="q", answer="a", event_ids=[mine])["id"]
    sent = st.knowledge_add(proposed_by="ana@example.com", title="t2", question="q", answer="a", event_ids=[mine, peer])["id"]
    assert st.knowledge_set(sent, expect=("proposed",), state="sent")
    got = st.erase("me@example.com")
    assert got["events"] == 1 and got["processed"] == 1 and got["vectors"] == 1
    assert got["knowledge_dropped"] == 1 and got["knowledge_flagged"] == 1
    assert st.knowledge_get(unsent) is None
    kept = st.knowledge_get(sent)
    assert kept["source_erased"] is True and kept["event_ids"] == [peer], "보낸 후보는 지울 수 없어 표시만 · 남의 근거는 남는다"
    assert st.processed_get(peer) is not None and st.vector_count() == 1


# ── 용량(M7) ────────────────────────────────────────────────────────────────────
def test_용량은_날마다_한_줄이고_추세와_디스크_문턱을_낸다(s, st, monkeypatch):
    app = _app(st)
    monkeypatch.setattr(capacity, "disk", lambda store: (100 * capacity.GIB, 50 * capacity.GIB))
    day1 = 1_800_000_000
    assert capacity.maybe_snapshot(app, st, now=day1)["day"] == capacity.kst_day(day1)
    assert capacity.maybe_snapshot(app, st, now=day1 + 60) is None, "같은 날은 한 번"
    with st._lock, st._conn:
        st._conn.execute("UPDATE capacity_daily SET ts = ?, db_bytes = 1000, wal_bytes = 0", (day1 - 10 * 86400,))
    st.put_events([conv("u1", 1, "user", "질문 " * 1000)])
    assert capacity.maybe_snapshot(app, st, now=day1 + 86400)["events"] == 1
    tr = capacity.trend(s, st)
    assert len(tr["rows"]) == 2 and tr["growth_per_day"] > 0 and tr["days_to_full"] > 0 and tr["now"]["disk_free"] == 50 * capacity.GIB
    assert capacity.problems(s, st) == []
    monkeypatch.setattr(capacity, "disk", lambda store: (100 * capacity.GIB, 3 * capacity.GIB))
    assert capacity.problems(s, st) == ["disk_low"]
    assert capacity.problems(s.model_copy(update={"interactions_disk_min_free_gb": 0}), st) == []
    app.state.interactions_task = types.SimpleNamespace(done=lambda: False)
    app.state.interactions_process_task = types.SimpleNamespace(done=lambda: False)
    ok, body = collector.health(app, s)
    assert not ok and "disk_low" in body["problems"] and body["capacity"]["disk_free"] == 3 * capacity.GIB
    assert body["process"]["rules"]["state"] == "waiting" and "path" not in json.dumps(body)


@pytest.mark.parametrize(("raw", "kst_hour", "want"), [("", 13, True), ("0-7", 3, True), ("0-7", 7, False), ("22-6", 23, True),
                                                       ("22-6", 5, True), ("22-6", 12, False), ("밤", 3, False), ("5-5", 5, False)])
def test_창은_KST_시_시작_끝이고_꼴이_틀리면_돌지_않는다(s, raw, kst_hour, want):
    now = (kst_hour - 9) % 24 * 3600
    assert process.in_window(s.model_copy(update={"interactions_process_hours": raw}), now) is want
