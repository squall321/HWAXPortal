# 상호작용 수집기의 원천 risk(S7 — 리스크 앱의 끝난 심사 잡 · 종합 보고서 판) — 계약 · 표본 쪽 넣기 · 꺼짐 · 기다림 · 까닭 있는 실패 · 쪽 넘기기
"""리스크 앱 창구(HWAXRisk app/interactions_feed.py)의 진짜 꼴로 본다 — 계약 줄은 형제 리포 소스에서 읽어 견주고, 창구 답은 그 리포가 실제 창구로
떠서 줄인 표본 쪽(HWAXRisk backend/tests/fixtures/interactions/feed_page.json — 그쪽 시험이 칸 모양을 지금 창구와 맞댄다)을 HTTP 대역이 그대로 낸다.
떠 있는 서비스를 부르지 않는다."""
import asyncio
import copy
import json
import re
import time
import types
from pathlib import Path

import httpx
import pytest

from app.config import Settings
from app.interactions import collector
from app.interactions.store import InteractionStore

_ROOT = Path(__file__).resolve().parents[2]
_RISK = _ROOT.parent / "HWAXRisk" / "backend"
HUB = "http://hub.test/apps"


def _sibling(rel: str) -> Path:
    p = _RISK / rel
    if not p.exists():
        pytest.skip(f"형제 리포(HWAXRisk)에 없다: {rel} — S7 창구가 들어간 판이 옆에 있어야 한다")
    return p


def _sample() -> dict:
    return json.loads(_sibling("tests/fixtures/interactions/feed_page.json").read_text(encoding="utf-8"))


@pytest.fixture()
def s(tmp_path):
    return Settings(_env_file=None, interactions_enabled=True, interactions_store_path=str(tmp_path / "ix.sqlite"),
                    conv_store_path=str(tmp_path / "conv.sqlite"), procedures_store_path=str(tmp_path / "proc.sqlite"),
                    mcp_gateway_url="http://gw.test", gateway_shared_token="sek", interactions_ingest_s=60,
                    interactions_risk_secret="risk-sek", interactions_risk_hub_token="heax_pat_gate")


@pytest.fixture()
def st(s):
    store = InteractionStore(s)
    yield store
    store.close()


def _app(apps: str | None = HUB):
    catalog = types.SimpleNamespace(route=lambda k: apps if k == "apps" else None)
    return types.SimpleNamespace(state=types.SimpleNamespace(catalog=catalog))


def _cli(handler):
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


def _run(app, s, st, handler):
    async def go():
        async with _cli(handler) as cli:
            return await collector._ingest_risk(app, s, st, cli, lambda e: "CAEG" if e else None)
    return asyncio.run(go())


# ── 계약 ────────────────────────────────────────────────────────────────────────
def test_계약은_리스크_앱과_같다():
    src = _sibling("app/interactions_feed.py").read_text(encoding="utf-8")
    assert f'CONTRACT = "{collector.RISK_CONTRACT}"' in src
    assert 'router = APIRouter(prefix="/api")' in src and f'PATH = "{collector.RISK_PATH.removeprefix("/api")}"' in src
    assert f'SECRET_HEADER = "{collector.RISK_SECRET_HEADER.lower()}"' in src
    limit_max = int(re.search(r"^LIMIT_MAX = (\d+)", src, re.M).group(1))
    assert limit_max >= collector.RISK_PAGE
    assert "app.include_router(interactions_router)" in _sibling("app/main.py").read_text(encoding="utf-8")


# ── 표본 쪽 ─────────────────────────────────────────────────────────────────────
def test_리스크_표본_쪽을_원장에_넣고_자리를_쓴_뒤_다시_읽어도_하나다(s, st):
    """잡은 요청자 · 메모(입력) · 그 잡이 낸 것(글 — 패널은 포털 대화 id 표지), 보고서 판은 제목(입력) · 마크다운(글). 리스크 앱이 앞부분만 보낸
    보고서는 원래 크기 · 전체 sha256 을 그대로 둔다. 허브 Caddy 길(<apps>/hwax_risk)로 비밀 머리와 허브 토큰만 싣고 사람 신원 머리는 싣지 않는다."""
    page = _sample()
    seen = []

    def handler(req: httpx.Request):
        seen.append(req)
        return httpx.Response(200, json=page)
    assert _run(_app(), s, st, handler) == len(page["items"])
    req = seen[0]
    assert str(req.url).startswith(f"{HUB}/hwax_risk/api/internal/interactions?")
    assert req.headers["x-hwax-interactions-secret"] == "risk-sek" and req.headers["authorization"] == "Bearer heax_pat_gate"
    assert not [h for h in req.headers if h.lower() in ("x-hwax-user", "x-hwax-delegate-email", "x-heax-sso-assertion", "cookie")]
    assert dict(req.url.params) == {"since": "0", "after": "", "limit": str(collector.RISK_PAGE), "purged_since": "0", "purged_after": ""}
    assert json.loads(st.cursor("risk")) == {"since": page["next_since"], "after": page["next_after"],
                                             "purged_since": page["next_purged_since"], "purged_after": page["next_purged_after"]}
    items = st.search(surface="risk")["items"]
    assert len(items) == len(page["items"]) and {i["app"] for i in items} == {"hwax_risk"}
    full = [st.get(i["id"]) for i in items]
    jobs = [f for f in full if f["meta"]["risk_kind"] == "job"]
    reports = [f for f in full if f["meta"]["risk_kind"] == "report"]
    assert len(jobs) == sum(1 for i in page["items"] if i["kind"] == "job") and reports
    issues = next(j for j in jobs if j["meta"]["mode"] == "issues")
    body = json.loads(issues["output"])
    assert body["panels"] and all(p["conv_id"] and p["decision"] is None for p in body["panels"]), "발언 · 결정문은 포털 대화(S1) — 표지만"
    assert issues["status"] == "ok" and issues["actor"] == "syn@example.com" and issues["affiliation"] == "CAEG"
    assert issues["meta"]["target"]["target_key"].startswith("diff:") and issues["source_ref"].startswith("job:")
    cancelled = next(j for j in jobs if j["meta"]["state"] == "cancelled")
    memo = next(i for i in page["items"] if i.get("state") == "cancelled")["memo"]
    assert cancelled["status"] is None and cancelled["input"] == memo["text"] and cancelled["meta"]["memo_sha256"] == memo["sha256"]
    rp = next(r for r in reports if r["meta"].get("text_truncated"))
    want = next(i for i in page["items"] if i["key"] == rp["source_ref"])["text"]
    assert rp["output"] == want["text"] and rp["output_chars"] == want["chars"] and rp["output_sha256"] == want["sha256"]
    assert "리스크 심사 보고서" in rp["input"] and rp["model"] is None
    assert _run(_app(), s, st, handler) == 0, "같은 쪽이 또 와도(경계 다시 읽기) 둘이 되지 않는다"


def test_리스크_쪽을_넘기며_자리를_민다(s, st):
    """끝나지 않은 쪽(complete false)이면 받은 next_since · next_after 로 이어 묻는다 — 리스크 앱 커서 꼴 그대로."""
    page = _sample()
    first = {**copy.deepcopy(page), "items": page["items"][:2], "complete": False,
             "next_since": page["items"][1]["at"], "next_after": page["items"][1]["key"]}
    second = {**copy.deepcopy(page), "items": page["items"][2:]}
    asked = []

    def handler(req):
        asked.append(dict(req.url.params))
        return httpx.Response(200, json=first if req.url.params["after"] == "" else second)
    assert _run(_app(), s, st, handler) == len(page["items"])
    assert asked[1]["since"] == str(first["next_since"]) and asked[1]["after"] == first["next_after"]
    assert json.loads(st.cursor("risk"))["after"] == page["next_after"]


# ── 꺼짐 · 기다림 · 실패 ────────────────────────────────────────────────────────
def test_리스크_비밀이_없거나_스위치가_꺼지면_부르지_않고_꺼짐이다(s, st):
    """꺼짐(off)은 실패도 기다림도 아니다 — 부르지 않고, 멈춤(stalled)으로도 세지 않으며 상태판에 off 로 보인다."""
    def boom(req):
        raise AssertionError("부르면 안 된다")
    for settings in (s.model_copy(update={"interactions_risk_secret": ""}), s.model_copy(update={"interactions_enabled": False})):
        with pytest.raises(collector.Off):
            _run(_app(), settings, st, boom)
    a = _app()
    off = s.model_copy(update={"interactions_risk_secret": ""})

    def gw(req):
        return httpx.Response(404) if req.url.host == "gw.test" else boom(req)

    async def go():
        async with _cli(gw) as cli:
            return await collector.run_once(a, off, st, client=cli)
    out = asyncio.run(go())
    assert "INTERACTIONS_RISK_SECRET" in out["risk"]["off"] and a.state.interactions_status["risk"]["fails"] == 0
    a.state.interactions_task = types.SimpleNamespace(done=lambda: False)
    a.state.interactions_started = time.time() - 100_000
    assert not [p for p in collector.problems(a, off) if p.endswith(":risk")], "켜지 않은 원천은 멈춤이 아니다"
    ok, body = collector.health(a, off)
    assert body["sources"]["risk"] == {"state": "off", "last_ok": None}
    assert "risk-sek" not in json.dumps(body) and "heax_pat_gate" not in json.dumps(body)


@pytest.mark.parametrize(("resp", "kind", "why"), [
    (httpx.Response(404), "pending", "창구가 없다"),
    (httpx.Response(405), "pending", "창구가 없다"),
    (httpx.Response(503, json={"error": {"code": "interactions_off", "message": "x"}}), "pending", "HWAXRISK_INTERACTIONS_SECRET"),
    (httpx.Response(502), "pending", "답하지 않는다"),
    (httpx.Response(503), "pending", "답하지 않는다"),
    (httpx.Response(401, json={"error": {"code": "interactions_secret_mismatch", "message": "x"}}), "error", "HWAXRISK_INTERACTIONS_SECRET"),
    (httpx.Response(401), "error", "INTERACTIONS_RISK_HUB_TOKEN"),
    (httpx.Response(403, json={"error": {"code": "service_only", "message": "x"}}), "error", "사람 신원"),
    (httpx.Response(403, json={"detail": "x"}), "error", "허브 권한"),
    (httpx.Response(200, json={"contract": "risk-interactions/0", "items": []}), "error", "계약이 다르다"),
    (httpx.Response(200, json={"contract": "risk-interactions/1", "items": [], "next_since": 0}), "error", "꼴이 다르다"),
])
def test_리스크_창구_답에_따라_기다리거나_까닭_있게_실패한다(s, st, resp, kind, why):
    """404 · 405 · 503 · 502 는 기다림(다음 주기) — 창구 없음 · 꺼짐 · 앱이 내려감. 401 · 403 은 리스크 앱의 답(본문 error.code)인지 허브 관문의
    답인지 갈라 고칠 곳을 말한다."""
    exc = collector.Pending if kind == "pending" else collector.IngestError
    with pytest.raises(exc, match=why):
        _run(_app(), s, st, lambda req: resp)


def test_리스크_앱이_내려가_있으면_기다린다(s, st):
    def down(req):
        raise httpx.ConnectError("refused", request=req)
    with pytest.raises(collector.Pending):
        _run(_app(), s, st, down)


def test_허브_길인데_허브_토큰이_없으면_까닭_있는_실패이고_주소를_주면_토큰_없이_부른다(s, st):
    """허브 Caddy 관문은 허브가 아는 토큰만 통과시킨다 — 비밀만 넣고 허브 토큰을 잊으면 부르기 전에 그렇게 말한다. 주소를 직접 주면(관문이 없는 길)
    허브 토큰 없이 부르고 Authorization 을 싣지 않는다. 주소도 apps 도 없으면 실패다."""
    no_hub = s.model_copy(update={"interactions_risk_hub_token": ""})
    with pytest.raises(collector.IngestError, match="INTERACTIONS_RISK_HUB_TOKEN"):
        _run(_app(), no_hub, st, lambda req: httpx.Response(200, json=_sample()))
    with pytest.raises(collector.IngestError, match="주소를 모른다"):
        _run(_app(None), s, st, lambda req: httpx.Response(500))
    seen = []

    def handler(req):
        seen.append(req)
        return httpx.Response(200, json={"contract": collector.RISK_CONTRACT, "items": [], "next_since": 0, "next_after": "",
                                         "complete": True})
    direct = no_hub.model_copy(update={"interactions_risk_url": "http://risk.test/"})
    assert _run(_app(), direct, st, handler) == 0
    assert str(seen[0].url).startswith("http://risk.test/api/internal/interactions?") and "authorization" not in seen[0].headers


# ── 폐기 전하기(IX-24) ──────────────────────────────────────────────────────────
def _risk_row(st, ref: str, project_id: str, target_key: str) -> tuple[str, str]:
    """폐기 전에 옮겨 둔 리스크 줄 하나(+ 가공본 · 임베딩 · 지식 후보) — (원장 id, 후보 id)."""
    st.put_events([{"ts": 100, "surface": "risk", "actor": "syn@example.com", "input": f"메모 {ref}", "output": "{}", "source": "risk",
                    "source_ref": ref, "meta": {"risk_kind": "job", "project": {"project_id": project_id}, "target": {"target_key": target_key}}}])
    eid = st.search(surface="risk", q=ref)["items"][0]["id"]
    st.put_processed([{"event_id": eid, "ts": 100, "surface": "risk", "signals": ["ok"], "llm_state": "skip"}])
    st.put_vectors([(eid, "aidh-test", [0.1, 0.2])])
    cid = st.knowledge_add(proposed_by="ana@example.com", title="t", question="q", answer="a", event_ids=[eid])["id"]
    return eid, cid


def test_리스크_앱이_폐기한_과제의_줄은_원문_가공본_임베딩까지_지운다(s, st):
    """표본 쪽의 폐기 목록(다른 과제 — prj-purged-sample)에 맞는 줄만 지운다. 같은 쪽의 항목은 넣은 뒤에 지우므로 그 쪽 항목은 남는다. 폐기 자리를
    커서에 남겨 다음 부름이 이어 묻고, 같은 목록이 또 와도 지울 것이 없을 뿐이다."""
    page = _sample()
    gone, cand = _risk_row(st, "job:old-purged", "prj-purged-sample", "diff:other")
    by_key, _ = _risk_row(st, "job:old-by-key", "prj-unknown", "diff:purged-sample-2")
    keep, _ = _risk_row(st, "job:old-kept", "prj-alive", "diff:alive")
    notes: dict = {}

    async def go():
        async with _cli(lambda req: httpx.Response(200, json=page)) as cli:
            return await collector._ingest_risk(_app(), s, st, cli, lambda e: None, notes)
    assert asyncio.run(go()) == len(page["items"])
    assert st.get(gone) is None and st.get(by_key) is None, "과제 id 로도 대상 열쇠로도 맞으면 지운다"
    assert st.get(keep) is not None and len(st.search(surface="risk")["items"]) == len(page["items"]) + 1
    assert st.processed_count() == 1 and st.vector_count() == 1, "지운 줄의 가공본 · 임베딩도 함께"
    assert st.knowledge_get(cand) is None, "보내지 않은 지식 후보는 근거와 함께 지운다"
    assert "과제 1개" in notes["risk"] and "지운 줄 2개" in notes["risk"]
    asked = []

    async def again():
        def h(req):
            asked.append(dict(req.url.params))
            return httpx.Response(200, json=page)
        async with _cli(h) as cli:
            return await collector._ingest_risk(_app(), s, st, cli, lambda e: None, {})
    assert asyncio.run(again()) == 0
    assert asked[0]["purged_since"] == str(page["next_purged_since"]) and asked[0]["purged_after"] == page["next_purged_after"]


def test_폐기_목록이_없는_옛_판이면_지우지_않고_그렇다고_적는다(s, st):
    page = {k: v for k, v in _sample().items() if not k.startswith(("purged", "next_purged"))}
    keep, _ = _risk_row(st, "job:old", "prj-purged-sample", "diff:purged-sample-1")
    notes: dict = {}

    async def go():
        async with _cli(lambda req: httpx.Response(200, json=page)) as cli:
            return await collector._ingest_risk(_app(), s, st, cli, lambda e: None, notes)
    assert asyncio.run(go()) == len(page["items"])
    assert st.get(keep) is not None and "옛 판" in notes["risk"]


def test_폐기_목록이_남았으면_항목이_끝나도_이어_묻는다(s, st):
    page = _sample()
    first = {**copy.deepcopy(page), "purged": [], "purged_complete": False, "next_purged_since": 5, "next_purged_after": "a"}
    second = {**copy.deepcopy(page), "items": []}
    asked = []

    def h(req):
        asked.append(dict(req.url.params))
        return httpx.Response(200, json=first if not asked[1:] else second)
    _run(_app(), s, st, h)
    assert len(asked) == 2 and asked[1]["purged_since"] == "5" and asked[1]["purged_after"] == "a"
