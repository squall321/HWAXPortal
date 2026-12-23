# 자동 파이프라인 창구 /autopipe-api — 권한 전수(grant_only — 전권 소속 · 관리자도 403) · CSRF · 꺼짐일 때 409 · 상태 꼴 · 규칙 → 현황판 → 승인 흐름
"""포털을 TestClient 로 띄우고 원장 · 엔진만 임시 것으로 바꾼다. 게이트웨이 · 앱은 계약 꼴 가짜(MockTransport)다 — 공유 서비스를 부르지 않는다."""
from __future__ import annotations

import asyncio
import re

import httpx
import pytest
from autopipe_fakes import SPEC, SRC, T0, THERMAL, FakeAnalysis, FakeGateway, FakeSource
from fastapi.testclient import TestClient

from app.access.policy import compute, load_raw, parse_policy
from app.agent import ra_post as _ra_post
from app.auth.user_store import UserStore
from app.autopipe.engine import Engine
from app.autopipe.store import AutoStore
from app.config import BACKEND_DIR, Settings, get_settings
from app.main import app
from app.procedures.store import ProceduresStore

PREFIX = "/autopipe-api"
PW = "pw123456"
KEY = "feat:auto-pipeline"


def _login(c, email) -> dict:
    c.cookies.clear()
    assert c.post("/auth/local/login", json={"email": email, "password": PW}).status_code == 200
    return {"X-CSRF-Token": c.cookies.get("hwax_csrf")}


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.delenv("PORTAL_ADMIN_EMAILS", raising=False)
    monkeypatch.setattr(_ra_post, "PATH", tmp_path / "없는-ra-formats.json")
    s = Settings(_env_file=None, user_store_path=str(tmp_path / "users.sqlite"), token_store_path=str(tmp_path / "tok.sqlite"),
                 conv_store_path=str(tmp_path / "conv.sqlite"), procedures_store_path=str(tmp_path / "wb.sqlite"),
                 conn_key_path=str(tmp_path / "conn.key"), jwt_keys_dir=str(tmp_path / "keys"), local_bootstrap_admins="boss@example.com",
                 mcp_gateway_url="http://gw.test", auto_pipeline_enabled=False, auto_pipeline_tick_s=0)
    box = {"s": s, "t": T0}
    app.dependency_overrides[get_settings] = lambda: box["s"]
    from app.auth.routes.local import _rl
    _rl.clear()
    src, thermal = FakeSource(SRC), FakeAnalysis(THERMAL)
    gw = FakeGateway(src, thermal)
    loop_client = httpx.AsyncClient(transport=httpx.MockTransport(gw))
    with TestClient(app) as c:
        keep = (app.state.user_store, app.state.autopipe_store, app.state.autopipe_engine)
        app.state.user_store = UserStore(s)
        base = ProceduresStore(s)
        app.state.autopipe_store = AutoStore(base)
        app.state.autopipe_engine = Engine(settings=s, store=app.state.autopipe_store, mint=lambda run, step: "tok", client=loop_client,
                                           clock=lambda: box["t"])
        for email in ("boss@example.com", "caeg@example.com", "op@example.com"):
            assert c.post("/auth/local/signup", json={"email": email, "name": email.split("@")[0], "password": PW}).status_code < 300
        for email in ("caeg@example.com", "op@example.com"):
            assert app.state.user_store.approve(email, by="boss@example.com", groups=[])
        hb = _login(c, "boss@example.com")
        assert c.patch("/auth/access/users/caeg@example.com", json={"affiliation": "CAEG"}, headers=hb).status_code == 200
        assert c.patch("/auth/access/users/op@example.com", json={"grants": [KEY]}, headers=hb).status_code == 200
        c.cookies.clear()
        box.update(src=src, thermal=thermal, gw=gw)
        yield c, box
        app.state.user_store, app.state.autopipe_store, app.state.autopipe_engine = keep
        base.close()
    asyncio.run(loop_client.aclose())
    app.dependency_overrides.pop(get_settings, None)


def _routes() -> list[tuple[str, str]]:
    out = []
    for r in app.routes:
        path = getattr(r, "path", "")
        if path.startswith(PREFIX):
            out += [(m, path) for m in sorted(getattr(r, "methods", set()) - {"HEAD", "OPTIONS"})]
    return sorted(out)


def test_박스_스위치는_값이_있을_때만_넘기고_예시는_주석으로만_적는다():
    root = BACKEND_DIR.parent
    start = (root / "infra/scripts/start.sh").read_text(encoding="utf-8")
    assert re.search(r"for k in AUTO_PIPELINE_ENABLED AUTO_PIPELINE_TICK_S[^;]*; do\n\s+\[ -n \"\$\{!k:-\}\" \] && AP_ENVS\+=", start)
    assert '${AP_ENVS[@]+"${AP_ENVS[@]}"}' in start.split('"$APPTAINER" instance start', 1)[1].split('"$PORTAL_SIF"', 1)[0]
    ex = (root / "infra/.env.example").read_text(encoding="utf-8")
    assert "# AUTO_PIPELINE_ENABLED=1" in ex and not re.search(r"(?m)^AUTO_PIPELINE_", ex), "env-sync 가 켜서 옮겨 적지 않게 — 기본 꺼짐"
    assert Settings(_env_file=None).auto_pipeline_enabled is False


def test_권한은_grant_only_라_전권_소속과_관리자에게도_닫혀_있다():
    pol = parse_policy(load_raw(BACKEND_DIR / "config" / "access.yaml"))
    assert pol.item(KEY) is not None and pol.item(KEY).grant_only
    assert KEY in pol.keys and KEY not in pol.broad_keys
    assert KEY not in compute(pol, groups=[], row={"affiliation": "CAEG", "grants": [], "groups": []}).keys
    assert KEY not in compute(pol, groups=[], row={"groups": ["portal-admin"], "grants": []}).keys
    assert KEY in compute(pol, groups=[], row={"grants": [KEY]}).keys


def test_창구는_모두_권한을_본다(env):
    c, _ = env
    routes = _routes()
    assert len(routes) == 20, routes   # 19 · 20번째 — 개정 따라가기 GET /revision-follow · POST …/register(HB-RL2 · docs/cad-revision-loop RL-D22 · D37)
    for who in ("boss@example.com", "caeg@example.com"):
        h = _login(c, who)
        for method, path in routes:
            url = re.sub(r"\{[^}]+\}", "x", path)
            r = c.request(method, url, headers=h, json={"spec": {}, "enabled": True} if method == "POST" else None,
                          params={"step": "s"} if url.endswith("/report") else None)
            assert r.status_code == 403, (who, method, path, r.status_code, r.text[:200])
    c.cookies.clear()
    assert c.get(f"{PREFIX}/health").status_code == 401


def test_쓰기는_CSRF_를_본다(env):
    c, _ = env
    _login(c, "op@example.com")
    assert c.post(f"{PREFIX}/rules", json={"spec": SPEC}).status_code == 403
    assert c.post(f"{PREFIX}/validate", json={"spec": SPEC}).status_code == 200, "검증은 저장하지 않는다(문서 — CSRF 없음)"


def test_꺼져_있으면_tick_승인_취소는_409_이고_규칙_편집_검증은_된다(env):
    c, box = env
    h = _login(c, "op@example.com")
    hl = c.get(f"{PREFIX}/health").json()
    assert hl["enabled"] is False and "AUTO_PIPELINE_ENABLED=1" in hl["how_to_enable"]
    assert set(hl) == {"enabled", "how_to_enable", "engine", "sources", "ra", "counts", "revision_follow"}
    assert hl["revision_follow"]["effective"] == "off" and hl["revision_follow"]["counts"] == {}, "개정 따라가기 기본 꺼짐"
    assert {"running", "last_tick", "last_error"} <= set(hl["engine"]) and {"configured", "board"} <= set(hl["ra"])
    assert c.post(f"{PREFIX}/tick", headers=h).status_code == 409
    assert c.post(f"{PREFIX}/runs/x/approve", headers=h).status_code == 409
    assert c.post(f"{PREFIX}/runs/x/cancel", headers=h).status_code == 409
    assert c.post(f"{PREFIX}/runs/x/recheck", headers=h).status_code == 409
    assert c.post(f"{PREFIX}/rules/x/run", json={"project": "TASK-A", "revision": "dv1"}, headers=h).status_code == 409
    r = c.post(f"{PREFIX}/rules", json={"spec": SPEC}, headers=h)
    assert r.status_code == 200 and r.json()["version_no"] == 1
    rid = r.json()["id"]
    assert c.post(f"{PREFIX}/rules/{rid}/enabled", json={"enabled": True}, headers=h).json()["enabled"] is True
    bad = c.post(f"{PREFIX}/rules/{rid}/versions", json={"spec": {**SPEC, "stage": "live"}}, headers=h)
    assert bad.status_code == 422 and any("stage" in e for e in bad.json()["errors"])
    v = c.post(f"{PREFIX}/validate", json={"spec": {**SPEC, "steps": [{"id": "d", "kind": "deliberation"}]}}, headers=h).json()
    assert v["ok"] is False and any("M5" in e for e in v["errors"])
    assert box["gw"].calls == [], "꺼져 있으면 게이트웨이를 부르지 않는다"


def test_규칙에서_현황판_승인_보고서까지(env):
    c, box = env
    box["s"] = box["s"].model_copy(update={"auto_pipeline_enabled": True})
    app.state.autopipe_engine.settings = box["s"]
    h = _login(c, "op@example.com")
    rid = c.post(f"{PREFIX}/rules", json={"spec": {**SPEC, "stage": "approve"}}, headers=h).json()["id"]
    assert c.post(f"{PREFIX}/rules/{rid}/enabled", json={"enabled": True}, headers=h).status_code == 200
    box["src"].add("TASK-A", "dv1", at=box["t"] + 10)
    box["t"] += 20
    assert c.post(f"{PREFIX}/tick", headers=h).status_code == 200
    subs = c.get(f"{PREFIX}/subjects").json()["subjects"]
    assert subs[0]["project"] == "TASK-A" and subs[0]["state"] == "waiting_quiet" and "skey" not in subs[0]
    box["t"] += 700
    c.post(f"{PREFIX}/tick", headers=h)
    board = c.get(f"{PREFIX}/board", params={"rule": rid}).json()
    assert board["columns"] == ["thermal", "summary"]
    row = board["rows"][0]
    assert (row["project"], row["revision"], row["run_state"]) == ("TASK-A", "dv1", "awaiting_approval")
    assert row["steps"]["thermal"] == {"state": "ready", "verdict": None}
    run_id = row["run_id"]
    assert c.post(f"{PREFIX}/runs/{run_id}/approve", headers=h).json()["run"]["approved_by"] == "op@example.com"
    assert c.post(f"{PREFIX}/runs/{run_id}/approve", headers=h).status_code == 409
    for dt in (1, 120, 120):
        box["t"] += dt
        c.post(f"{PREFIX}/tick", headers=h)
    d = c.get(f"{PREFIX}/runs/{run_id}").json()
    assert d["run"]["state"] == "done" and {s["step_id"]: s["state"] for s in d["steps"]} == {"thermal": "done", "summary": "done"}
    assert all("report_md" not in s for s in d["steps"]) and [s["has_report"] for s in d["steps"]] == [False, True]
    assert "approved" in [e["kind"] for e in d["events"]]
    # 화면의 승인 확인이 앱 · 프로파일을 말하도록 그 실행이 돈 규칙 판의 스펙을 함께 싣는다
    assert {s["id"]: s.get("app") for s in d["spec"]["steps"]}["thermal"]
    md = c.get(f"{PREFIX}/runs/{run_id}/report", params={"step": "summary"})
    assert md.status_code == 200 and md.text.startswith("# [자동]") and md.headers["content-type"].startswith("text/markdown")
    assert c.get(f"{PREFIX}/runs/{run_id}/report", params={"step": "thermal"}).status_code == 404
    assert c.get(f"{PREFIX}/runs", params={"state": "done"}).json()["runs"][0]["id"] == run_id
    hl = c.get(f"{PREFIX}/health").json()
    assert hl["enabled"] is True and hl["how_to_enable"] is None and hl["sources"][0]["app"] == SRC and hl["counts"]["runs"] == {"done": 1}
    assert c.get(f"{PREFIX}/rules").json()["rules"][0]["stage"] == "approve"
    assert c.get(f"{PREFIX}/rules/{rid}").json()["versions"][0]["version_no"] == 1
    assert c.get(f"{PREFIX}/rules/없음").status_code == 404 and c.get(f"{PREFIX}/runs/없음").status_code == 404


def test_막힌_단계_다시_확인과_지금_돌리기_창구(env):
    """AP-24 · AP-25 — 거절은 409 와 까닭 글(화면이 그대로 보인다), 없는 실행 · 규칙은 404."""
    c, box = env
    box["s"] = box["s"].model_copy(update={"auto_pipeline_enabled": True})
    app.state.autopipe_engine.settings = box["s"]
    h = _login(c, "op@example.com")
    box["thermal"].check_answer = {"ready": False, "missing": [{"kind": "infra", "why": "공유 볼륨 없음"}], "inputs": []}
    rid = c.post(f"{PREFIX}/rules", json={"spec": SPEC}, headers=h).json()["id"]
    c.post(f"{PREFIX}/rules/{rid}/enabled", json={"enabled": True}, headers=h)
    box["src"].add("TASK-A", "dv1", at=box["t"] + 10)
    for dt in (20, 700):
        box["t"] += dt
        c.post(f"{PREFIX}/tick", headers=h)
    run_id = c.get(f"{PREFIX}/runs").json()["runs"][0]["id"]
    assert c.get(f"{PREFIX}/runs/{run_id}").json()["run"]["state"] == "failed"
    assert c.post(f"{PREFIX}/runs/{run_id}/recheck", json={}).status_code == 403, "쓰기는 CSRF 를 본다"
    assert c.post(f"{PREFIX}/runs/없음/recheck", json={}, headers=h).status_code == 404
    bad = c.post(f"{PREFIX}/runs/{run_id}/recheck", json={"step": "summary"}, headers=h)
    assert bad.status_code == 409 and "막힘이 아닙니다" in bad.json()["detail"]
    box["thermal"].check_answer = None
    got = c.post(f"{PREFIX}/runs/{run_id}/recheck", headers=h)
    assert got.status_code == 200 and got.json()["rechecked"] == ["thermal"], got.text
    again = c.post(f"{PREFIX}/runs/{run_id}/recheck", json={}, headers=h)
    assert again.status_code == 409 and "막힌 해석 단계가 없습니다" in again.json()["detail"]
    busy = c.post(f"{PREFIX}/rules/{rid}/run", json={"project": "TASK-A", "revision": "dv1"}, headers=h)
    assert busy.status_code == 409 and "도는 실행" in busy.json()["detail"]
    for dt in (1, 120, 120):
        box["t"] += dt
        c.post(f"{PREFIX}/tick", headers=h)
    d = c.get(f"{PREFIX}/runs/{run_id}").json()
    assert d["run"]["state"] == "done" and "recheck" in [e["kind"] for e in d["events"]]
    assert c.post(f"{PREFIX}/rules/없음/run", json={"project": "TASK-A", "revision": "dv1"}, headers=h).status_code == 404
    assert c.post(f"{PREFIX}/rules/{rid}/run", json={"project": "TASK-Z", "revision": "dv1"}, headers=h).status_code == 409
    assert c.post(f"{PREFIX}/rules/{rid}/run", json={"project": "", "revision": "dv1"}, headers=h).status_code == 422


def test_update_all_의_박자_기다림은_공유_시크릿_문이다(env):
    """AP-26 — 사람 세션이 아니라 GATEWAY_SHARED_TOKEN 으로만 연다(게이트웨이 내부 조회와 같은 문). 꺼진 박스도 같은 꼴로 답한다."""
    c, box = env
    url = "/internal/autopipe/quiesce"
    assert c.post(url, json={"wait_s": 0}).status_code == 503, "비밀이 없으면 문이 닫혀 있다"
    box["s"] = box["s"].model_copy(update={"gateway_shared_token": "s3cret-for-test"})
    assert c.post(url, json={"wait_s": 0}).status_code == 403
    assert c.post(url, json={"wait_s": 0}, headers={"Authorization": "Bearer wrong-secret"}).status_code == 403
    _login(c, "op@example.com")
    assert c.post(url, json={"wait_s": 0}).status_code == 403, "권한 있는 사람의 세션으로도 안 열린다"
    c.cookies.clear()
    auth = {"Authorization": "Bearer s3cret-for-test"}
    assert c.post(url, json={"wait_s": 0, "ttl_s": 99999}, headers=auth).status_code == 422
    r = c.post(url, json={"wait_s": 0, "ttl_s": 600}, headers=auth)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["enabled"] is False and d["idle"] is True and d["was_busy"] is False and d["paused_until"] == box["t"] + 600
    _login(c, "op@example.com")
    eng = c.get(f"{PREFIX}/health").json()["engine"]
    assert eng["paused_until"] == box["t"] + 600 and eng["paused_by"] == "update-all"
    assert box["gw"].calls == [], "기다림은 게이트웨이를 부르지 않는다"


def test_과제_인사이트_보기에_자동_실행이_붙는다_권한이_있는_사람에게만(env):
    """docs/auto-pipeline M5 「과제 인사이트 보기」 — 서비스 신원이 낸 실행이라 카드 시야가 없어 feat:auto-pipeline 을 가진 사람에게만 칸이 온다.
    권한이 없으면 칸이 아예 없다(종전 꼴 그대로)."""
    from app.insights import routes as IR
    from app.autopipe import FEAT
    assert IR.AUTO_FEAT == FEAT
    c, box = env
    box["s"] = box["s"].model_copy(update={"auto_pipeline_enabled": True})
    app.state.autopipe_engine.settings = box["s"]
    hb = _login(c, "boss@example.com")
    assert c.patch("/auth/access/users/op@example.com", json={"grants": [KEY, "feat:insights"]}, headers=hb).status_code == 200
    assert c.patch("/auth/access/users/caeg@example.com", json={"grants": ["feat:insights"]}, headers=hb).status_code == 200
    h = _login(c, "op@example.com")
    rid = c.post(f"{PREFIX}/rules", json={"spec": {**SPEC, "stage": "approve"}}, headers=h).json()["id"]
    assert c.post(f"{PREFIX}/rules/{rid}/enabled", json={"enabled": True}, headers=h).status_code == 200
    box["src"].add("TASK-A", "dv1", at=box["t"] + 10)
    box["t"] += 720
    c.post(f"{PREFIX}/tick", headers=h)
    run_id = c.get(f"{PREFIX}/board", params={"rule": rid}).json()["rows"][0]["run_id"]
    assert c.post(f"{PREFIX}/runs/{run_id}/approve", headers=h).status_code == 200
    for dt in (1, 120, 120):
        box["t"] += dt
        c.post(f"{PREFIX}/tick", headers=h)
    assert c.get(f"{PREFIX}/runs/{run_id}").json()["run"]["state"] == "done"

    body = c.get("/insights-api/project", params={"sp_task": "TASK-A"}).json()
    cell = next(x for x in body["rounds"] if x["round"] == "dv1")
    (row,) = cell["auto"]
    assert (row["id"], row["state"], row["revision"], row["version_no"]) == (run_id, "done", "dv1", 1)
    assert row["rule_title"] and row["reports"] == [{"step": "summary", "ra_report_id": None, "ra_state": row["reports"][0]["ra_state"]}]
    assert cell["cards"] == [] and cell["risk"] == []
    proj = {p["sp_task"]: p for p in c.get("/insights-api/projects").json()["projects"]}
    assert proj["TASK-A"]["auto"] == 1 and proj["TASK-A"]["total"] == 0

    _login(c, "caeg@example.com")             # 인사이트는 보지만 자동 파이프라인 권한은 없다 — 칸도 과제 줄도 없다
    body = c.get("/insights-api/project", params={"sp_task": "TASK-A"}).json()
    assert body["rounds"] == [] and all("auto" not in x for x in body["rounds"])
    assert "TASK-A" not in {p["sp_task"] for p in c.get("/insights-api/projects").json()["projects"]}


def test_개정_따라가기_창구는_줄을_쪽으로_주고_적은_값과_돌아가는_값이_다르면_까닭을_적는다(env):
    c, box = env
    st = app.state.autopipe_store
    for i in range(3):
        st.follow_put(watch="W1", session_id=f"s{i}", sf_project="sf-p1", state="would_register", reason=None, mode="shadow",
                      deck="model.k", deck_ref=f"r{i}", deck_sha256="a" * 64, n_decks=1, inputs_fp="f", now=T0 + i)
    st.follow_put(watch="W1", session_id="s9", sf_project="sf-p1", state="blocked", reason="main_deck_ambiguous", mode="shadow",
                  deck=None, deck_ref=None, deck_sha256=None, n_decks=2, inputs_fp="f", now=T0 + 9)
    h = _login(c, "op@example.com")
    r = c.get(f"{PREFIX}/revision-follow", params={"limit": 2}, headers=h).json()
    assert r["total"] == 4 and [x["session_id"] for x in r["rows"]] == ["s9", "s2"], "최근에 바뀐 차례 · 쪽 크기"
    assert r["rows"][0]["reason"] == "main_deck_ambiguous" and r["rows"][0]["events"][0]["kind"] == "seen"
    assert r["counts"] == {"W1": {"would_register": 3, "blocked": 1}} and r["effective"] == "off" and r["note"] is None
    r = c.get(f"{PREFIX}/revision-follow", params={"state": "would_register", "offset": 2}, headers=h).json()
    assert r["total"] == 3 and [x["session_id"] for x in r["rows"]] == ["s0"]
    box["s"] = box["s"].model_copy(update={"auto_pipeline_revision_follow": "auto"})
    r = c.get(f"{PREFIX}/revision-follow", headers=h).json()
    assert (r["mode"], r["effective"]) == ("auto", "auto") and "AUTO_PIPELINE_ENABLED" in r["note"]
    box["s"] = box["s"].model_copy(update={"auto_pipeline_revision_follow": "shadow"})
    r = c.get(f"{PREFIX}/health", headers=h).json()["revision_follow"]
    assert r["effective"] == "shadow" and "AUTO_PIPELINE_ENABLED" in r["note"], "엔진이 꺼져 있으면 따라가기도 안 돈다고 말한다"
    box["s"] = box["s"].model_copy(update={"auto_pipeline_revision_follow": "maybe"})
    r = c.get(f"{PREFIX}/health", headers=h).json()["revision_follow"]
    assert r["effective"] == "off" and "모르는 값" in r["note"]


def test_한_번_눌러_등록은_켠_박스의_등록할_수_있는_줄만_줄에_세운다(env):
    c, box = env
    st = app.state.autopipe_store
    for sid, state, reason, deck in (("s1", "would_register", None, "m.k"), ("s2", "blocked", "main_deck_ambiguous", None)):
        st.follow_put(watch="W1", session_id=sid, sf_project="p", state=state, reason=reason, mode="click", deck=deck, deck_ref=None,
                      deck_sha256=None, n_decks=1, inputs_fp="f", now=T0)
    url = f"{PREFIX}/revision-follow/register"
    h = _login(c, "op@example.com")
    press = lambda sid, hd=h: c.post(url, json={"session_id": sid, "sf_project": "p"}, headers=hd).status_code
    assert press("s1") == 409, "엔진이 꺼진 박스"
    box["s"] = box["s"].model_copy(update={"auto_pipeline_enabled": True, "auto_pipeline_revision_follow": "shadow"})
    assert press("s1") == 409 and st.follow_get(watch="W1", session_id="s1", sf_project="p")["state"] == "would_register", "그림자는 쓰기 0"
    box["s"] = box["s"].model_copy(update={"auto_pipeline_revision_follow": "click"})
    assert press("s1", {}) == 403, "CSRF 없이는 못 누른다"
    assert (press("s1"), press("s2"), press("none")) == (200, 409, 404)
    row = st.follow_get(watch="W1", session_id="s1", sf_project="p")
    assert row["state"] == "queued" and row["events"][-1]["by"] == "op@example.com"
    assert press("s1") == 409, "이미 줄에 선 것은 다시 세우지 않는다"
    _login(c, "caeg@example.com")
    assert c.post(url, json={"session_id": "s1", "sf_project": "p"}, headers=h).status_code in (401, 403)


def test_W2_한_번_눌러는_계획이_선_줄만_줄에_세운다(env):
    c, box = env
    st = app.state.autopipe_store
    from app.autopipe import revision as RF
    for d, state, reason, key in (("d1", "would_derive", None, "a" * 12), ("d2", "blocked", "carryover_failed", None),
                                  ("d3", "blocked", "not_current", "b" * 12), ("d4", "waiting", None, None)):
        st.follow_plan_put(session_id=f"deck:{d}", sf_project="p", state=state, reason=reason, mode="click", deck_id=d, plan_key=key,
                           extra={"review": 1}, now=T0, local=RF.PLAN_LOCAL_REASONS)
    box["s"] = box["s"].model_copy(update={"auto_pipeline_enabled": True, "auto_pipeline_revision_follow": "click"})
    h = _login(c, "op@example.com")
    press = lambda d, w="W2": c.post(f"{PREFIX}/revision-follow/register", json={"session_id": f"deck:{d}", "sf_project": "p", "watch": w}, headers=h).status_code
    assert [press(d) for d in ("d1", "d2", "d3", "d4", "d9")] == [200, 409, 200, 409, 404], "지금 판이 아닌 개정도 사람은 누를 수 있다"
    assert press("d1", "W1") == 404 and press("d1", "W3") == 422
    r = c.get(f"{PREFIX}/revision-follow", params={"watch": "W2", "state": "queued"}, headers=h).json()
    assert r["total"] == 2 and r["rows"][0]["extra"] == {"review": 1} and r["rows"][0]["plan_key"] and "extra_json" not in r["rows"][0]
