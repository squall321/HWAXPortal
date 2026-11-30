# 자동 파이프라인 실행 → 심의 다리(챗 중계의 delib_opts.auto_run) — 서버가 결과 봉투 · 보고서를 근거로 싣고, 권한 · 리스크 심사 · 빈 실행은 거절한다
"""실패 · 경계 판정이 난 실행 화면의 '심의로 넘기기' 는 실행 id 만 보낸다(docs/auto-pipeline AP-32 · 사용자 결정 11-30 「사람이 눌러 시작」).
근거는 포털이 자동 파이프라인 원장에서 지어 싣고, 심의는 누른 사람의 이름으로 열린다. 서비스 신원이 심의를 여는 길은 없다.
"""
import json
import uuid

import httpx
import pytest

from app.auth.provider import Principal
from app.autopipe import handoff as H
from app.deps import principal_pat_or_session

_GROUPS = ["feat:deliberation", "feat:auto-pipeline"]
SPEC = {"title": "열충격 기본", "stage": "approve", "scope": {"all_projects": True, "exclude": []},
        "trigger": {"ready_when": ["step_forge.parsed"], "quiet_s": 600},
        "steps": [{"id": "thermal", "kind": "analysis", "app": "thermal_shock_mcp", "profile": "default"},
                  {"id": "summary", "kind": "report", "report": "summary", "needs": ["thermal"]}]}
ENV = {"run_ref": "ts-1", "subject": {"project": "TASK-A", "revision": "dv1", "refs": {}}, "profile": "default", "app_version": "1",
       "verdict": "fail", "metrics": [{"name": "solder_sed_max", "unit": "MJ/m3", "value": 1.3, "limit": 1.0, "verdict": "fail"}],
       "figures": [], "artifacts": [], "notes": ["SED 가 기준을 넘었다"]}


@pytest.fixture()
def portal():
    from fastapi.testclient import TestClient

    from app.main import app

    who = {"p": Principal(subject="u1", email="u1@hwax.local", display_name="U", groups=list(_GROUPS))}
    app.dependency_overrides[principal_pat_or_session] = lambda: who["p"]
    seen: list[dict] = []

    def upstream(req: httpx.Request) -> httpx.Response:
        if req.url.path.endswith("/chat"):
            seen.append(json.loads(req.read()))
        return httpx.Response(200, stream=httpx.ByteStream(b"event: done\ndata: {}\n\n"), headers={"content-type": "text/event-stream"})
    try:
        with TestClient(app, raise_server_exceptions=False) as c:
            real = app.state.agent_client
            app.state.agent_client = httpx.AsyncClient(transport=httpx.MockTransport(upstream))
            try:
                yield c, app, seen, who
            finally:
                app.state.agent_client = real
    finally:
        app.dependency_overrides.pop(principal_pat_or_session, None)


def _run(app, *, finished=True):
    st = app.state.autopipe_store
    rule = st.create_rule(spec=SPEC, by="op@hwax.local", now=1000)
    rid = st.create_run(rule_id=rule["id"], version_no=1, subject={"project": "TASK-A", "revision": "dv1", "refs": {}, "fingerprint": uuid.uuid4().hex},
                        stage="approve",
                        steps=[("thermal", "analysis"), ("summary", "report")], now=1000)
    if finished:
        st.set_step(rid, "thermal", 1100, state="done", result=ENV, verdict="fail")
        st.set_step(rid, "summary", 1100, state="done", report_md="# [자동] 열충격 기본 — TASK-A dv1\n\n판정 실패")
    return rid


def _chat(c, rid, *, message="/심의 열충격 SED 가 기준을 넘은 까닭", **opts):
    return c.post("/agent/chat", json={"message": message, "delib_opts": {"auto_run": rid, **opts}})


def test_실행_id_만_보내면_서버가_결과_봉투와_보고서를_근거로_싣는다(portal):
    c, app, seen, _ = portal
    rid = _run(app)
    r = _chat(c, rid, chair_template="diagnosis")
    assert r.status_code == 200, r.text
    do = seen[0]["delib_opts"]
    assert "auto_run" not in do, "엔진이 모르는 칸을 넘기지 않는다"
    assert do["chair_template"] == "diagnosis"
    ev = do["evidence"]
    assert [e["tool"] for e in ev] == ["thermal_shock_mcp:auto_result", "auto_pipeline:report"]
    assert ev[0]["result"].startswith("[단계 완료 · 판정 실패]") and '"solder_sed_max"' in ev[0]["result"]
    assert json.loads(ev[0]["args"]) == {"project": "TASK-A", "revision": "dv1", "profile": "default"}
    assert "열충격 기본" in ev[0]["source"] and "TASK-A" in ev[0]["source"] and ev[1]["result"].startswith("# [자동]")


def test_사람이_함께_실은_근거는_뒤에_남는다(portal):
    c, app, seen, _ = portal
    r = _chat(c, _run(app), evidence=[{"source": "붙인 문서", "result": "본문"}])
    assert r.status_code == 200, r.text
    assert [e["source"] for e in seen[0]["delib_opts"]["evidence"]][-1] == "붙인 문서" and len(seen[0]["delib_opts"]["evidence"]) == 3


def test_자동_파이프라인_권한이_없으면_403(portal):
    c, app, seen, who = portal
    rid = _run(app)
    who["p"] = Principal(subject="u1", email="u1@hwax.local", display_name="U", groups=["feat:deliberation"])
    assert _chat(c, rid).status_code == 403 and not seen


def test_리스크_심사로는_넘기지_않고_일반_챗_턴에도_싣지_않는다(portal):
    c, app, seen, _ = portal
    rid = _run(app)
    assert _chat(c, rid, chair_template="risk-review").status_code == 422
    assert _chat(c, rid, message="SED 가 왜 넘었나").status_code == 422
    assert not seen


def test_없는_실행은_404_끝난_단계가_없으면_422(portal):
    c, app, seen, _ = portal
    assert _chat(c, "0" * 32).status_code == 404
    assert _chat(c, _run(app, finished=False)).status_code == 422
    assert not seen


def test_요약은_판정을_세고_실패_경계면_넘기기를_권한다(portal):
    _c, app, _seen, _ = portal
    st = app.state.autopipe_store
    s = H.summary(st, st.get_run(_run(app)))
    assert s["evidence_count"] == 2 and s["verdicts"] == {"fail": 1} and s["escalate"] is True and s["dropped"] == 0
    s2 = H.summary(st, st.get_run(_run(app, finished=False)))
    assert s2["evidence_count"] == 0 and s2["escalate"] is False
