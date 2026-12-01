# PC 에이전트 GLM 길의 포털 창구(/agent/pc-llm/v1/messages · count_tokens) 시험 — 스위치 · 자격 · 권한 · 바이트 그대로 중계 · 조각 흘리기 · 감사
"""docs/local-workspace PLAN §3.2 · LW-6 ~ LW-9 · LW-13(본문 크기 상한 없음).

에이전트 서버는 httpx.MockTransport 대역이다(app.state.pc_llm_client 를 바꾼다). 조각마다 흘리는지는 TestClient 가 본문을 모아 버려 볼 수 없어
ASGI 를 직접 불러 `http.response.body` 메시지를 하나씩 받는다 — 상류는 첫 조각이 사람에게 닿은 뒤에야 다음 조각을 낸다(모으면 멈춘다).
"""
import asyncio
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.access.policy import compute, load_raw, parse_policy
from app.agent import pc_llm
from app.auth.user_store import UserStore
from app.config import Settings, get_settings
from app.main import app

ROOT = Path(__file__).resolve().parents[2]
URL = "/agent/pc-llm/v1/messages"
BODY = {"model": "hwax-glm", "max_tokens": 64, "stream": False,
        "messages": [{"role": "user", "content": "본문표식-7f3a 를 요약해 줘"}]}


def _settings(tmp_path, **kw) -> Settings:
    return Settings(user_store_path=str(tmp_path / "users.sqlite"), local_bootstrap_admins="boss@corp.com",
                    agent_server_url="http://agent.test", **{"pc_llm_enabled": True, **kw})


@pytest.fixture()
def make_client(tmp_path):
    """make_client(**설정) → TestClient(시작한 앱). 상류 대역은 up(handler) 로 건다."""
    stack = []

    def make(**kw):
        s = _settings(tmp_path, **kw)
        app.dependency_overrides[get_settings] = lambda: s
        from app.auth.routes.local import _rl

        _rl.clear()
        c = TestClient(app)
        c.__enter__()
        app.state.user_store = UserStore(s)      # 실 원장 오염 방지(test_access_control 과 같다)
        stack.append((c, app.state.pc_llm_client))
        return c

    yield make
    for c, real in reversed(stack):
        app.state.pc_llm_client = real
        c.__exit__(None, None, None)
    app.dependency_overrides.pop(get_settings, None)


def up(handler) -> list[httpx.Request]:
    """상류(에이전트 서버) 대역을 건다 → 받은 요청 목록."""
    seen: list[httpx.Request] = []

    async def h(req: httpx.Request):
        await req.aread()
        seen.append(req)
        out = handler(req)
        return await out if asyncio.iscoroutine(out) else out

    app.state.pc_llm_client = httpx.AsyncClient(transport=httpx.MockTransport(h))
    return seen


def _login(c, email):
    r = c.post("/auth/local/login", json={"email": email, "password": "pw123456"})
    assert r.status_code == 200, r.text
    return {"X-CSRF-Token": c.cookies.get("hwax_csrf")}


def _pat(c, grants: list[str]) -> str:
    """user@corp.com 에게 grants 를 주고 PAT 를 낸다. 끝나면 쿠키를 비운다(창구는 쿠키를 보지 않지만 섞이지 않게)."""
    for e, n in (("boss@corp.com", "Boss"), ("user@corp.com", "User")):
        c.post("/auth/local/signup", json={"email": e, "name": n, "password": "pw123456"})
    ha = _login(c, "boss@corp.com")
    assert c.post("/auth/local/users/user@corp.com/approve", json={"groups": []}, headers=ha).status_code == 200
    assert c.patch("/auth/access/users/user@corp.com", json={"grants": grants}, headers=ha).status_code == 200
    hu = _login(c, "user@corp.com")
    tok = c.post("/auth/pat", json={"name": "pc", "ttl_days": 30}, headers=hu).json()["token"]
    c.cookies.clear()
    return tok


def _err(r, status: int, kind: str):
    assert r.status_code == status, r.text
    j = r.json()
    assert j["type"] == "error" and j["error"]["type"] == kind and j["error"]["message"], j
    return j["error"]["message"]


def _audit_rows(since: int) -> list[dict]:
    rows = app.state.agent_audit._conn.execute(
        "SELECT id, principal, status, meta FROM agent_audit WHERE event='pc_llm' AND id > ? ORDER BY id", (since,)).fetchall()
    return [{"id": i, "principal": p, "status": s, "meta": json.loads(m or "{}")} for i, p, s, m in rows]


def _audit_mark() -> int:
    return app.state.agent_audit._conn.execute("SELECT COALESCE(MAX(id), 0) FROM agent_audit").fetchone()[0]


_OK = lambda r: httpx.Response(200, json={"id": "msg_1", "type": "message", "content": []})  # noqa: E731


# ── 스위치 · 자격 · 권한 ────────────────────────────────────────────────────────────
def test_switch_off_is_404_in_the_anthropic_envelope_even_without_a_token(make_client):
    c = make_client(pc_llm_enabled=False)
    seen = up(_OK)
    msg = _err(c.post(URL, json=BODY), 404, "not_found_error")
    assert "PC_LLM_ENABLED" in msg
    _err(c.post(URL + "/count_tokens", json=BODY, headers={"x-api-key": "anything"}), 404, "not_found_error")
    assert seen == []


def test_no_token_bad_token_and_cookie_only_are_401(make_client):
    c = make_client()
    tok = _pat(c, ["feat:api-token", "feat:pc-llm"])
    seen = up(_OK)
    _err(c.post(URL, json=BODY), 401, "authentication_error")
    _err(c.post(URL, json=BODY, headers={"Authorization": "Bearer not-a-pat"}), 401, "authentication_error")
    _err(c.post(URL, json=BODY, headers={"x-api-key": tok[:-4] + "AAAA"}), 401, "authentication_error")
    # 쿠키만(세션 + CSRF 머리까지) — CSRF 없이 열린 창구라 브라우저 세션은 받지 않는다
    h = _login(c, "user@corp.com")
    _err(c.post(URL, json=BODY, headers=h), 401, "authentication_error")
    assert seen == [], "자격이 없으면 에이전트 서버를 부르지 않는다"


def test_missing_feature_is_403_and_admin_does_not_get_it_by_default(make_client):
    c = make_client()
    tok = _pat(c, ["feat:api-token"])
    seen = up(_OK)
    mark = _audit_mark()
    msg = _err(c.post(URL, json=BODY, headers={"x-api-key": tok}), 403, "permission_error")
    assert "feat:pc-llm" in msg
    rows = _audit_rows(mark)
    assert [(r["status"], r["meta"]["reason"], r["meta"]["http"]) for r in rows] == [("rejected", "feature", 403)]
    # 관리자 전권에 딸려 오지 않는다(grant_only) — 관리자도 자기에게 개별 허가로 준다
    hb = _login(c, "boss@corp.com")
    btok = c.post("/auth/pat", json={"name": "b", "ttl_days": 1}, headers=hb).json()["token"]
    c.cookies.clear()
    _err(c.post(URL, json=BODY, headers={"Authorization": f"Bearer {btok}"}), 403, "permission_error")
    assert seen == []


def test_x_api_key_and_bearer_are_both_accepted_and_a_stray_key_does_not_block(make_client):
    c = make_client()
    tok = _pat(c, ["feat:api-token", "feat:pc-llm"])
    seen = up(_OK)
    assert c.post(URL, json=BODY, headers={"x-api-key": tok}).status_code == 200
    assert c.post(URL, json=BODY, headers={"Authorization": f"Bearer {tok}"}).status_code == 200
    # 사람 셸에 남은 진짜 Anthropic 키가 x-api-key 로 함께 와도 PAT 쪽으로 통과한다
    assert c.post(URL, json=BODY, headers={"x-api-key": "sk-ant-api03-xxxx", "Authorization": f"Bearer {tok}"}).status_code == 200
    assert len(seen) == 3


# ── 중계 — 바이트 그대로 ──────────────────────────────────────────────────────────
def test_body_is_forwarded_unchanged_with_the_verified_user_and_nothing_else(make_client):
    c = make_client()
    tok = _pat(c, ["feat:api-token", "feat:pc-llm"])
    answer = b'{"id":"msg_9","type":"message","content":[{"type":"text","text":"\xec\x95\x88\xeb\x85\x95"}]}'
    seen = up(lambda r: httpx.Response(200, content=answer, headers={"content-type": "application/json; charset=utf-8"}))
    raw = json.dumps(BODY, ensure_ascii=False, separators=(", ", ": ")).encode()   # 일부러 사람 꼴 — 다시 짓지 않는지
    r = c.post(URL + "?beta=true", content=raw, headers={
        "x-api-key": tok, "content-type": "application/json", "anthropic-version": "2023-06-01",
        "anthropic-beta": "x", "X-HWAX-User": "evil@corp.com", "Cookie": "hwax_session=forged"})
    assert r.status_code == 200 and r.content == answer and r.headers["content-type"] == "application/json; charset=utf-8"
    (q,) = seen
    assert str(q.url) == "http://agent.test/pc-llm/v1/messages", "질의 문자열(?beta=true)은 버린다"
    assert q.content == raw, "본문은 바이트 그대로"
    assert q.headers["x-hwax-user"] == "user@corp.com", "신원은 검증한 PAT 의 이메일 — 사람이 보낸 머리가 아니다"
    for h in ("authorization", "x-api-key", "anthropic-version", "anthropic-beta", "cookie"):
        assert h not in q.headers, f"{h} 를 넘겼다"
    assert q.headers["content-type"] == "application/json"
    # count_tokens 는 같은 길의 다른 끝
    c.post(URL + "/count_tokens", content=raw, headers={"Authorization": f"Bearer {tok}", "content-type": "application/json"})
    assert str(seen[-1].url) == "http://agent.test/pc-llm/v1/messages/count_tokens"


def test_upstream_status_type_and_retry_after_are_relayed_as_is(make_client):
    c = make_client()
    tok = _pat(c, ["feat:api-token", "feat:pc-llm"])
    lim = b'{"type":"error","error":{"type":"rate_limit_error","message":"busy"}}'
    up(lambda r: httpx.Response(429, content=lim, headers={"content-type": "application/json", "retry-after": "30"}))
    r = c.post(URL, json=BODY, headers={"x-api-key": tok})
    assert r.status_code == 429 and r.content == lim and r.headers["retry-after"] == "30"
    # 에이전트 서버가 Anthropic 꼴이 아닌 오류를 내도 그대로다(번역은 에이전트 서버 몫 — LW-7)
    up(lambda r: httpx.Response(404, json={"detail": "Not Found"}))
    r = c.post(URL, json=BODY, headers={"x-api-key": tok})
    assert r.status_code == 404 and r.json() == {"detail": "Not Found"}


def test_upstream_down_is_502_api_error(make_client):
    c = make_client()
    tok = _pat(c, ["feat:api-token", "feat:pc-llm"])

    def boom(req):
        raise httpx.ConnectError("refused", request=req)
    up(boom)
    mark = _audit_mark()
    _err(c.post(URL, json=BODY, headers={"x-api-key": tok}), 502, "api_error")
    (row,) = _audit_rows(mark)
    assert row["status"] == "error" and row["meta"]["reason"] == "agent_unreachable" and row["meta"]["http"] == 502


def test_not_json_is_400_and_there_is_no_size_cap(make_client):
    c = make_client()
    tok = _pat(c, ["feat:api-token", "feat:pc-llm"])
    seen = up(_OK)
    _err(c.post(URL, content=b"not json", headers={"x-api-key": tok}), 400, "invalid_request_error")
    _err(c.post(URL, content=b"[1, 2]", headers={"x-api-key": tok}), 400, "invalid_request_error")
    assert seen == []
    assert not hasattr(pc_llm, "MAX_BODY"), "본문 크기 상한은 두지 않는다(사용자 결정 12-01 — LW-13)"
    big = json.dumps({**BODY, "messages": [{"role": "user", "content": "x" * (33 * 1024 * 1024)}]}).encode()
    r = c.post(URL, content=big, headers={"x-api-key": tok, "content-type": "application/json"})
    assert r.status_code == 200, "종전 상한(32 MiB)을 넘는 본문도 413 없이 간다"
    assert len(seen) == 1 and seen[0].content == big


def test_one_audit_row_per_request_without_the_body(make_client):
    c = make_client()
    tok = _pat(c, ["feat:api-token", "feat:pc-llm"])
    up(_OK)
    mark = _audit_mark()
    c.post(URL, json={**BODY, "stream": False}, headers={"x-api-key": tok})
    c.post(URL + "/count_tokens", json=BODY, headers={"x-api-key": tok})
    rows = _audit_rows(mark)
    assert len(rows) == 2
    assert rows[0]["principal"] == "user@corp.com" and rows[0]["status"] == "ok"
    assert rows[0]["meta"] == {"path": "messages", "model": "hwax-glm", "stream": False, "http": 200, "outcome": "ok"}
    assert rows[1]["meta"]["path"] == "count_tokens"
    dump = json.dumps(rows, ensure_ascii=False)
    assert "본문표식-7f3a" not in dump and tok not in dump, "본문 · 토큰은 감사에 남기지 않는다"


# ── 조각마다 흘리기(ASGI 직접) ─────────────────────────────────────────────────────
def test_stream_is_relayed_chunk_by_chunk_with_the_upstream_status(make_client):
    c = make_client()
    tok = _pat(c, ["feat:api-token", "feat:pc-llm"])
    chunks = [b"event: message_start\ndata: {\"type\":\"message_start\"}\n\n",
              b"event: content_block_delta\ndata: {\"type\":\"content_block_delta\"}\n\n",
              b"event: message_stop\ndata: {\"type\":\"message_stop\"}\n\n"]
    body = json.dumps({**BODY, "stream": True}).encode()

    async def drive():
        first_out = asyncio.Event()
        done = asyncio.Event()

        async def gen():
            yield chunks[0]
            try:     # 첫 조각이 사람에게 닿은 뒤에야 다음을 낸다 — 중계가 모으면 여기서 멈춘다
                await asyncio.wait_for(first_out.wait(), 5)
            except asyncio.TimeoutError:
                yield b"BUFFERED"
                return
            yield chunks[1]
            yield chunks[2]

        up(lambda r: httpx.Response(201, headers={"content-type": "text/event-stream; charset=utf-8"}, content=gen()))
        sent: list[dict] = []
        got_req = False

        async def receive():
            nonlocal got_req
            if not got_req:
                got_req = True
                return {"type": "http.request", "body": body, "more_body": False}
            await done.wait()
            return {"type": "http.disconnect"}

        async def send(msg):
            sent.append(msg)
            if msg["type"] == "http.response.body" and msg.get("body") == chunks[0]:
                first_out.set()

        scope = {"type": "http", "asgi": {"version": "3.0", "spec_version": "2.0"}, "http_version": "1.1", "method": "POST",
                 "scheme": "http", "path": URL, "raw_path": URL.encode(), "query_string": b"beta=true", "root_path": "",
                 "headers": [(b"host", b"testserver"), (b"content-type", b"application/json"),
                             (b"authorization", f"Bearer {tok}".encode()), (b"content-length", str(len(body)).encode())],
                 "client": ("127.0.0.1", 50000), "server": ("testserver", 80)}
        try:
            await asyncio.wait_for(app(scope, receive, send), 20)
        finally:
            done.set()
        return sent

    mark = _audit_mark()
    sent = asyncio.run(drive())
    start = next(m for m in sent if m["type"] == "http.response.start")
    hdrs = {k.decode().lower(): v.decode() for k, v in start["headers"]}
    assert start["status"] == 201, "상류의 상태 코드 그대로"
    assert hdrs["content-type"] == "text/event-stream; charset=utf-8" and hdrs["x-accel-buffering"] == "no"
    bodies = [m for m in sent if m["type"] == "http.response.body"]
    data = [m["body"] for m in bodies if m.get("body")]
    assert data == chunks, "조각을 모으지도 다시 자르지도 않는다"
    assert all(m.get("more_body") for m in bodies[:-1]) and bodies[-1].get("more_body") is False
    (row,) = _audit_rows(mark)
    assert row["status"] == "ok" and row["meta"]["stream"] is True and row["meta"]["http"] == 201


# ── 화면이 읽는 박스 표지 ──────────────────────────────────────────────────────────
def test_token_page_box_flag_is_the_switch_and_the_persons_entitlement(make_client):
    c = make_client()
    _pat(c, ["feat:api-token", "feat:pc-llm"])
    _login(c, "user@corp.com")
    assert c.get("/auth/pat/pc-llm").json() == {"enabled": True, "eligible": True}
    _login(c, "boss@corp.com")
    assert c.get("/auth/pat/pc-llm").json() == {"enabled": True, "eligible": False}, "관리자 전권에 딸려 오지 않는다"
    c.cookies.clear()
    assert c.get("/auth/pat/pc-llm").status_code == 401


def test_token_page_box_flag_when_the_box_is_off(make_client):
    c = make_client(pc_llm_enabled=False)
    _pat(c, ["feat:api-token", "feat:pc-llm"])
    _login(c, "user@corp.com")
    assert c.get("/auth/pat/pc-llm").json() == {"enabled": False, "eligible": True}


# ── 권한 표 · 박스 설정 배선 ──────────────────────────────────────────────────────
def test_pc_llm_feature_is_grant_only():
    pol = parse_policy(load_raw(ROOT / "backend/config/access.yaml"))
    key = "feat:pc-llm"
    assert pol.item(key) is not None and pol.item(key).grant_only
    assert key not in compute(pol, groups=[], row={"affiliation": "CAEG", "grants": [], "groups": []}).keys
    assert key not in compute(pol, groups=[], row={"groups": ["portal-admin"], "grants": []}).keys
    assert key in compute(pol, groups=[], row={"affiliation": "CAEG", "grants": [key], "groups": []}).keys
    assert Settings.model_fields["pc_llm_enabled"].default is False


def test_start_sh_passes_the_switch_and_the_env_example_declares_it_off():
    start = (ROOT / "infra/scripts/start.sh").read_text(encoding="utf-8")
    assert re.search(r'for k in PC_LLM_ENABLED; do\n\s+\[ -n "\$\{!k:-\}" \] && PCLLM_ENVS\+=', start)
    assert '${PCLLM_ENVS[@]+"${PCLLM_ENVS[@]}"}' in start.split('"$APPTAINER" instance start', 1)[1].split('"$PORTAL_SIF"', 1)[0]
    ex = (ROOT / "infra/.env.example").read_text(encoding="utf-8")
    assert "# PC_LLM_ENABLED=1" in ex and not re.search(r"^PC_LLM_ENABLED=", ex, re.M), "주석으로만 — 기본 꺼짐"


@pytest.mark.skipif(not shutil.which("bash"), reason="bash 가 없다")
def test_nginx_streams_the_pc_llm_path_through_the_agent_location(tmp_path):
    """/agent/pc-llm/ 은 /agent/ 블록(버퍼링 끔 · gzip 끔 · 긴 침묵 한도)으로 간다 — 그 블록을 가로채는 정규식 · 더 긴 접두 location 이 없다.
    생성기를 임시 리포에서 실제로 돌린다(TLS 를 켜 두 서버 블록을 다 본다)."""
    repo = tmp_path / "HWAXPortal"
    (repo / "infra/scripts").mkdir(parents=True)
    (repo / "infra/nginx").mkdir()
    (repo / "backend/config").mkdir(parents=True)
    for f in ("gen-nginx-conf.sh", "_common.sh"):
        shutil.copy(ROOT / "infra/scripts" / f, repo / "infra/scripts" / f)
    shutil.copy(ROOT / "infra/nginx/hwax.conf.tmpl", repo / "infra/nginx/hwax.conf.tmpl")
    (repo / "infra/.env").write_text("HTTP_PORT=8088\nPORTAL_PORT=8723\nENABLE_TLS=true\nTLS_SERVER_NAME=hwax.example\n")
    (repo / "backend/config/routes.env").write_text("ai-data-hub=http://127.0.0.1:8001/\napps=http://127.0.0.1:4040/apps/\n"
                                                    "report-archive-mcp=http://127.0.0.1:3001/mcp/\n")
    r = subprocess.run(["bash", str(repo / "infra/scripts/gen-nginx-conf.sh")], capture_output=True, text=True, timeout=60,
                       env={"PATH": os.environ["PATH"], "HOME": str(tmp_path)})
    assert r.returncode == 0, r.stdout + r.stderr
    conf = (repo / "infra/nginx/hwax.conf").read_text(encoding="utf-8")
    path = "/agent/pc-llm/v1/messages"
    servers = re.split(r"\n    server \{", conf)[1:]
    assert len(servers) == 2, "HTTP · TLS 두 서버 블록"
    for srv in servers:
        locs = re.findall(r"^        location (?:(=|~\*?|\^~) )?(\S+) \{\n(.*?)^        \}", srv, re.S | re.M)
        assert not [loc for mod, loc, _ in locs if mod.startswith("~") and re.search(loc, path)], "정규식 location 이 가로챈다"
        assert not [loc for mod, loc, _ in locs if mod == "=" and loc == path]
        prefix = [(loc, body) for mod, loc, body in locs if mod in ("", "^~") and path.startswith(loc)]
        loc, body = max(prefix, key=lambda x: len(x[0]))
        assert loc == "/agent/", f"가장 긴 접두가 {loc} 다"
        for want in ("proxy_buffering off;", "gzip off;", "proxy_read_timeout"):
            assert want in body, want
