# 상호작용 기록 창구 — 공유(POST /interactions/share) · 내 기록 · 지우기 · 분석가 검색 · 원문 열기(contract §5 · §6)
"""박스 스위치 INTERACTIONS_ENABLED 가 꺼지면 모든 창구가 404 다(없는 것과 같다 — contract §1).

  · 공유 · 내 기록 · 지우기 — PAT(aud mcp-gateway) 또는 세션 + CSRF(principal_pat_or_session). 주인은 PAT sub · 세션 sub 의 이메일이다.
  · 분석가 — 세션만 · 권한 feat:interaction-analyst(grant_only — 관리자 전권에 딸려 오지 않는다). 검색 · 원문 열기마다 view_audit 한 줄.
저장소는 동기 sqlite 라 이벤트 루프 밖에서만 부른다(def 라우트 또는 to_thread — app/agent/routes.py 의 같은 경고)."""
from __future__ import annotations

import asyncio
import json
import logging
import threading
import time
import uuid

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import PlainTextResponse, Response

from app.auth.errors import AuthError
from app.auth.provider import Principal
from app.config import Settings, get_settings
from app.deps import ensure, get_current_principal, principal_pat_or_session, require_csrf
from app.interactions import ANALYST, APPROVER, NOTICE
from app.interactions import analysis, capacity, collector, pii, process
from app.interactions.redact import redact, redact_text
from app.interactions.store import SURFACES, InteractionStore
from app.interactions import transcript as tx

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/interactions", tags=["interactions"])

ERASE_CONFIRM = "전부 지웁니다"
_MSG_MAX = 20000           # 도구로 받는 메시지 수 상한
_open_lock = threading.Lock()


def enabled(settings: Settings = Depends(get_settings)) -> Settings:
    """꺼진 박스에서는 없는 창구다 — 404(contract §1)."""
    if not settings.interactions_enabled:
        raise AuthError("Not Found", status_code=404)
    return settings


def store_of(app, settings: Settings) -> InteractionStore:
    """기동이 연 원장 — 없으면(시험 · 기동 뒤 켠 설정) 여기서 열고 둔다."""
    st = getattr(app.state, "interaction_store", None)
    if st is None:
        with _open_lock:
            st = getattr(app.state, "interaction_store", None)
            if st is None:
                st = InteractionStore(settings)
                app.state.interaction_store = st
    return st


def _who(p: Principal) -> str:
    return (p.email or p.subject or "").strip().lower()


def _surface(v: str) -> str:
    if v and v not in SURFACES:
        raise AuthError(f"surface 는 {' · '.join(SURFACES)} 중 하나", status_code=422)
    return v


# ── 상태(화면이 메뉴 · 알림을 그릴지) ─────────────────────────────────────────────
@router.get("/status")
def status(request: Request, detail: bool = False, principal: Principal = Depends(principal_pat_or_session),
           settings: Settings = Depends(enabled)) -> dict:
    """켜졌을 때만 200 — 화면은 이 답이 있을 때만 '내 기록' 메뉴와 알림 문구를 그린다. detail=1 이면 분석가 · 관리자에게 수집 상태(코드)와 원장의 수를
    함께 준다(분석가 화면 머리 — 헤더가 화면마다 묻는 답에는 싣지 않는다. 수 세기는 표 전체를 훑는다)."""
    analyst = ANALYST in principal.groups
    out: dict = {"enabled": True, "notice": NOTICE, "analyst": analyst, "share_max_mb": settings.interactions_share_max_mb}
    if APPROVER in principal.groups:
        out["approver"] = True              # 지식 후보 승인자(M6) — 화면이 승인 단추를 그린다
    if detail and (analyst or "portal-admin" in principal.groups):
        ok, body = collector.health(request.app, settings)
        out["health"] = body
        out["counts"] = store_of(request.app, settings).counts()
        out["admin"] = "portal-admin" in principal.groups
        out["layer"] = store_of(request.app, settings).layer_stats()     # 가공층의 수(M5)
        pd = process.detail_view(request.app)
        if pd is not None:
            out["process"] = pd
    return out


# ── 공유(M2) ───────────────────────────────────────────────────────────────────
async def _read_capped(request: Request, cap: int) -> bytes:
    """본문을 상한까지만 읽는다 — Content-Length 가 넘으면 읽기 전에, 청크로 오면 넘는 순간 413."""
    cl = request.headers.get("content-length")
    if cl and cl.isdigit() and int(cl) > cap:
        raise AuthError(f"본문이 상한({cap // (1024 * 1024)} MB)을 넘는다", status_code=413)
    buf = bytearray()
    async for chunk in request.stream():
        buf += chunk
        if len(buf) > cap:
            raise AuthError(f"본문이 상한({cap // (1024 * 1024)} MB)을 넘는다", status_code=413)
    return bytes(buf)


def _str(v, n: int, what: str) -> str:
    if v is None:
        return ""
    if not isinstance(v, str):
        raise AuthError(f"{what} 는 글이어야 한다", status_code=422)
    return v.strip()[:n]


def share_work(store: InteractionStore, owner: str, data: dict) -> dict:
    """공유 본문 하나를 풀어 넣는다 → 답. 무거운 일(기록 파일 풀이 · 가림 · 압축)이라 스레드에서 돈다."""
    sid = _str(data.get("session_id"), 200, "session_id")
    title = _str(data.get("title"), 200, "title")
    client = _str(data.get("client"), 200, "client")
    msgs_in, text = data.get("messages"), data.get("transcript")
    if bool(msgs_in) == bool(text):
        raise AuthError("messages 또는 transcript 둘 중 하나만 싣는다", status_code=422)
    meta: dict = {}
    if text:
        if not isinstance(text, str):
            raise AuthError("transcript 는 Claude Code 기록 파일(JSONL) 글이어야 한다", status_code=422)
        p = tx.parse(text)
        msgs, raw, kind = p["messages"], p["raw"], "transcript"
        sid, title, client = sid or p["session_id"] or uuid.uuid4().hex, title or p["title"], client or p["client"]
        meta = {"lines": p["lines"], "skipped": p["skipped"]}
    else:
        if not isinstance(msgs_in, list) or len(msgs_in) > _MSG_MAX:
            raise AuthError(f"messages 는 {_MSG_MAX}개 이하의 목록이어야 한다", status_code=422)
        msgs = []
        for m in msgs_in:
            if not isinstance(m, dict) or m.get("role") not in ("user", "assistant") or not isinstance(m.get("content"), str):
                raise AuthError("messages 의 줄은 {role: user|assistant, content: 글} 이어야 한다", status_code=422)
            msgs.append({"role": m["role"], "content": redact_text(m["content"])})
        raw, kind = None, "tool"
        sid = sid or uuid.uuid4().hex
        title = title or next((m["content"].strip().splitlines()[0][:80] for m in msgs if m["role"] == "user" and m["content"].strip()), "")
        client = client or "share_conversation"
    msgs = redact(msgs)
    res = store.put_shared(owner=owner, session_id=sid, title=redact_text(title), client=client, messages=msgs, kind=kind, raw=raw,
                           event={"input": title, "output": tx.render(msgs), "meta": meta})
    return {"id": res["id"], "session_id": sid, "kind": kind, "messages": len(msgs), "chars": res["chars"],
            "created": res["created"], **meta}


@router.post("/share")
async def share(request: Request, principal: Principal = Depends(principal_pat_or_session),
                settings: Settings = Depends(enabled)) -> dict:
    """공유한 Claude 대화(contract §5) — 본문 {session_id?, title?, client?, messages? | transcript?}(둘 중 하나 · 50 MB). 같은 session_id 는
    덮어쓴다(주인마다). 서버도 가림을 한 번 더 건다. 기록 파일(transcript)은 사람 · 어시스턴트 글과 도구 호출을 꺼내고 원문도 가린 채 압축해 둔다."""
    owner = _who(principal)
    if not owner:
        raise AuthError("주인을 알 수 없는 자격이다(이메일 · subject 없음)", status_code=403)
    raw = await _read_capped(request, max(1, settings.interactions_share_max_mb) * 1024 * 1024)
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise AuthError("본문이 UTF-8 JSON 이 아니다", status_code=422) from exc
    if not isinstance(data, dict):
        raise AuthError("본문은 JSON 객체여야 한다", status_code=422)
    st = store_of(request.app, settings)
    out = await asyncio.to_thread(share_work, st, owner, data)
    logger.info("상호작용 — 공유 대화 %s: %s · %s · 메시지 %d", "새로" if out["created"] else "덮어씀", owner, out["kind"], out["messages"])
    return out


# ── 내 기록 · 지우기(M3 — 본인만) ─────────────────────────────────────────────────
def _with_shared(st: InteractionStore, ev: dict, owner: str | None, *, raw: bool = False) -> dict:
    sid = (ev.get("meta") or {}).get("shared_id") if ev.get("surface") == "shared_claude" else None
    if sid:
        ev["shared"] = st.shared(sid, owner, with_raw=raw)
    return ev


@router.get("/me")
def my_list(request: Request, q: str = Query("", max_length=200), surface: str = Query("", max_length=40),
            before: str = Query("", max_length=40), limit: int = Query(50, ge=1, le=200),
            principal: Principal = Depends(principal_pat_or_session), settings: Settings = Depends(enabled)) -> dict:
    out = store_of(request.app, settings).search(actor=_who(principal), q=q, surface=_surface(surface), before=before, limit=limit)
    return {**out, "notice": NOTICE}


@router.delete("/me")
async def my_erase(request: Request, principal: Principal = Depends(principal_pat_or_session),
                   settings: Settings = Depends(enabled)) -> dict:
    """내 기록 전부 지우기 청구 — 본문 {confirm: "전부 지웁니다"}. 사건 · 공유 대화를 지우고 지우기 표지를 남긴다(그 시각 전 줄은 다시 들어오지 않는다)."""
    try:
        body = json.loads((await request.body()).decode("utf-8") or "{}")
    except (UnicodeDecodeError, ValueError):
        body = {}
    if not isinstance(body, dict) or body.get("confirm") != ERASE_CONFIRM:
        raise AuthError(f"지우려면 본문에 confirm: '{ERASE_CONFIRM}' 을 싣는다", status_code=422)
    who = _who(principal)
    got = await asyncio.to_thread(store_of(request.app, settings).erase, who)
    logger.warning("상호작용 — 본인 지우기 청구: %s · 사건 %d · 공유 대화 %d", who, got["events"], got["shared"])
    return got


@router.get("/me/{eid}", response_model=None)
def my_get(eid: str, request: Request, raw: bool = False, principal: Principal = Depends(principal_pat_or_session),
           settings: Settings = Depends(enabled)) -> dict | PlainTextResponse:
    st = store_of(request.app, settings)
    who = _who(principal)
    ev = st.get(eid, who)
    if ev is None:
        raise AuthError("없는 기록이다", status_code=404)
    ev = _with_shared(st, ev, who, raw=raw)
    if raw:
        body = (ev.get("shared") or {}).get("raw")
        if body is None:
            raise AuthError("원문 파일이 없는 기록이다", status_code=404)
        return PlainTextResponse(body, media_type="application/x-ndjson; charset=utf-8")
    return ev


# ── 분석가(M3 — feat:interaction-analyst · 열람 감사) ─────────────────────────────
@router.get("/admin/search")
def admin_search(request: Request, q: str = Query("", max_length=200), actor: str = Query("", max_length=200),
                 surface: str = Query("", max_length=40), app: str = Query("", max_length=80), status: str = Query("", max_length=10),
                 days: int = Query(0, ge=0, le=3650), before: str = Query("", max_length=40), limit: int = Query(50, ge=1, le=200),
                 principal: Principal = Depends(get_current_principal), settings: Settings = Depends(enabled)) -> dict:
    """남의 기록 검색 — 결과의 미리보기도 원문 조각이라 검색마다 감사 한 줄(action search · owner 는 거른 사람)."""
    ensure(principal, ANALYST)
    st = store_of(request.app, settings)
    out = st.search(actor=actor or None, q=q, surface=_surface(surface), app=app, status=status,
                    since=int(time.time()) - days * 86400 if days else None, before=before, limit=limit)
    st.audit(viewer=_who(principal), owner=actor or None, action="search")
    return out


# ── 활용(M6) · 용량(M7) — 가공층만 읽는 집계는 관리자 · 분석가, 가린 사례 · 내보내기는 분석가(감사 한 줄) ───────────────────────────────
def _need_analyst_or_admin(p: Principal) -> None:
    if ANALYST not in p.groups and "portal-admin" not in p.groups:
        raise AuthError("관리자 또는 지정 분석가만 본다", status_code=403)


@router.get("/admin/aggregate")
def admin_aggregate(request: Request, days: int = Query(30, ge=1, le=365), principal: Principal = Depends(get_current_principal),
                    settings: Settings = Depends(enabled)) -> dict:
    """수요 지도 · 결과 신호 — 가공층만(원문 칸을 읽지 않는다) · 소속은 5명 이상 묶음만(analysis.aggregate)."""
    _need_analyst_or_admin(principal)
    return analysis.aggregate(store_of(request.app, settings), days)


@router.get("/admin/failure-map")
def admin_failure_map(request: Request, days: int = Query(30, ge=1, le=365), principal: Principal = Depends(get_current_principal),
                      settings: Settings = Depends(enabled)) -> dict:
    _need_analyst_or_admin(principal)
    return analysis.failure_map(store_of(request.app, settings), days)


@router.get("/admin/failure-map/request", response_class=PlainTextResponse)
def admin_failure_request(request: Request, app: str = Query(..., min_length=1, max_length=80), days: int = Query(30, ge=1, le=365),
                          principal: Principal = Depends(get_current_principal), settings: Settings = Depends(enabled)) -> PlainTextResponse:
    """그 앱 세션에 보낼 요청서 초안(마크다운) — 가린 사례 앞부분이 실려 분석가만 · 감사 한 줄(action export_request)."""
    ensure(principal, ANALYST)
    st = store_of(request.app, settings)
    try:
        body = analysis.request_draft(st, app, days)
    except LookupError as exc:
        raise AuthError(str(exc), status_code=404) from exc
    st.audit(viewer=_who(principal), owner=None, action=f"export_request:{app}"[:80])
    return PlainTextResponse(body, media_type="text/markdown; charset=utf-8")


@router.get("/admin/export/search-pairs")
def admin_export_pairs(request: Request, days: int = Query(30, ge=1, le=365), principal: Principal = Depends(get_current_principal),
                       settings: Settings = Depends(enabled)) -> Response:
    """도구 검색 정답 후보(JSONL — 게이트웨이 pairs.jsonl 줄 꼴, reviewed false). 분석가만 · 감사 한 줄(export_pairs)."""
    ensure(principal, ANALYST)
    st = store_of(request.app, settings)
    pairs = analysis.search_pairs(st, days)
    st.audit(viewer=_who(principal), owner=None, action="export_pairs")
    return Response("".join(json.dumps(p, ensure_ascii=False) + "\n" for p in pairs), media_type="application/x-ndjson; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="interactions-search-pairs-{days}d.jsonl"'})


@router.get("/admin/export/replay")
def admin_export_replay(request: Request, days: int = Query(30, ge=1, le=365), surface: str = Query("", max_length=40),
                        limit: int = Query(200, ge=1, le=2000), principal: Principal = Depends(get_current_principal),
                        settings: Settings = Depends(enabled)) -> Response:
    """A/B 재생 질문(글 — 한 줄에 하나 · # 머리). surface 를 주면 그 겉면만(web_delib · think · web_chat). 분석가만 · 감사 한 줄(export_replay)."""
    ensure(principal, ANALYST)
    if surface and surface not in ("web_delib", "think", "web_chat"):
        raise AuthError("surface 는 web_delib · think · web_chat 중 하나", status_code=422)
    st = store_of(request.app, settings)
    qs = analysis.replay_questions(st, days, (surface,) if surface else ("web_delib", "think", "web_chat"), limit)
    st.audit(viewer=_who(principal), owner=None, action="export_replay")
    return Response(analysis.replay_text(qs, days), media_type="text/plain; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="interactions-replay-{days}d.txt"'})


@router.get("/admin/capacity")
def admin_capacity(request: Request, days: int = Query(30, ge=2, le=365), principal: Principal = Depends(get_current_principal),
                   settings: Settings = Depends(enabled)) -> dict:
    _need_analyst_or_admin(principal)
    return capacity.trend(settings, store_of(request.app, settings), days)


# ── 지식 후보 큐(M6 — 분석가가 올리고 승인자가 승인해야 AIDataHub 로) ──────────────────────────────────────────────────────────
def _need_knowledge_reader(p: Principal) -> None:
    if ANALYST not in p.groups and APPROVER not in p.groups:
        raise AuthError("지정 분석가 또는 지식 후보 승인자만 본다", status_code=403)


@router.get("/admin/knowledge")
def admin_knowledge_list(request: Request, state: str = Query("", max_length=20), principal: Principal = Depends(get_current_principal),
                         settings: Settings = Depends(enabled)) -> dict:
    _need_knowledge_reader(principal)
    from app.interactions.store import KNOWLEDGE_STATES
    if state and state not in KNOWLEDGE_STATES:
        raise AuthError(f"state 는 {' · '.join(KNOWLEDGE_STATES)} 중 하나", status_code=422)
    return {"items": store_of(request.app, settings).knowledge_list(state), "send_ready": bool(settings.interactions_aidh_api_key.strip())}


def _kn_text(v, n: int, what: str, *, required: bool = True) -> str:
    s = _str(v, n, what)
    if required and not s:
        raise AuthError(f"{what} 가 비었다", status_code=422)
    return pii.mask_text(redact_text(s)) or ""


@router.post("/admin/knowledge")
async def admin_knowledge_add(request: Request, principal: Principal = Depends(get_current_principal), settings: Settings = Depends(enabled),
                              _csrf: None = Depends(require_csrf)) -> dict:
    """분석가가 후보를 올린다 — {title, question, answer, event_ids?, agent_key?, note?}. 글은 서버가 한 번 더 가린다(비밀 · 개인정보)."""
    ensure(principal, ANALYST)
    try:
        body = json.loads((await request.body()).decode("utf-8") or "{}")
    except (UnicodeDecodeError, ValueError) as exc:
        raise AuthError("본문이 UTF-8 JSON 이 아니다", status_code=422) from exc
    if not isinstance(body, dict):
        raise AuthError("본문은 JSON 객체여야 한다", status_code=422)
    ids = body.get("event_ids") or []
    if not isinstance(ids, list) or len(ids) > 50 or not all(isinstance(i, str) and 0 < len(i) <= 40 for i in ids):
        raise AuthError("event_ids 는 원장 id 50개 이하의 목록", status_code=422)
    st = store_of(request.app, settings)
    got = await asyncio.to_thread(st.knowledge_add, proposed_by=_who(principal), title=_kn_text(body.get("title"), 200, "title"),
                                  question=_kn_text(body.get("question"), 4000, "question"), answer=_kn_text(body.get("answer"), 20000, "answer"),
                                  event_ids=ids, agent_key=_str(body.get("agent_key"), 120, "agent_key") or None,
                                  note=_kn_text(body.get("note"), 1000, "note", required=False) or None)
    logger.info("상호작용 — 지식 후보 올림: %s by %s(근거 %d)", got["id"], _who(principal), got["sources"])
    return got


async def _send(st: InteractionStore, settings: Settings, cid: str, expect: tuple[str, ...]) -> dict:
    cand = await asyncio.to_thread(st.knowledge_get, cid)
    try:
        res = await analysis.send_knowledge(settings, cand)
    except analysis.SendOff as exc:
        return {"state": cand["state"], "sent": False, "why": str(exc)}
    except Exception as exc:  # noqa: BLE001 — 까닭을 후보에 남긴다(승인은 그대로)
        why = str(exc)[:300]
        await asyncio.to_thread(st.knowledge_set, cid, expect=expect, state="send_failed", send_error=why)
        return {"state": "send_failed", "sent": False, "why": why}
    await asyncio.to_thread(st.knowledge_set, cid, expect=expect, state="sent", sent_at=int(time.time()), aidh_record=res, send_error=None)
    logger.info("상호작용 — 지식 후보 %s 를 AIDataHub 기록 %s 로 보냈다(%s)", cid, res["id"], res.get("action"))
    return {"state": "sent", "sent": True, "record": res}


@router.post("/admin/knowledge/{cid}/decide")
async def admin_knowledge_decide(cid: str, request: Request, principal: Principal = Depends(get_current_principal),
                                 settings: Settings = Depends(enabled), _csrf: None = Depends(require_csrf)) -> dict:
    """승인자가 정한다 — {verdict: approve|reject, note?}. 올린 사람은 자기 후보를 승인하지 못한다(두 사람 — IX-27). 승인하면 AIDataHub 로 보낸다
    (키가 없으면 승인으로 남는다)."""
    ensure(principal, APPROVER)
    try:
        body = json.loads((await request.body()).decode("utf-8") or "{}")
    except (UnicodeDecodeError, ValueError):
        body = {}
    verdict = body.get("verdict") if isinstance(body, dict) else None
    if verdict not in ("approve", "reject"):
        raise AuthError("verdict 는 approve · reject 중 하나", status_code=422)
    st = store_of(request.app, settings)
    cand = await asyncio.to_thread(st.knowledge_get, cid)
    if cand is None:
        raise AuthError("없는 후보다", status_code=404)
    who = _who(principal)
    if cand["proposed_by"] == who:
        raise AuthError("올린 사람은 자기 후보를 승인 · 반려하지 못한다(다른 승인자가 정한다)", status_code=403)
    note = _kn_text(body.get("note"), 1000, "note", required=False) or None
    ok = await asyncio.to_thread(st.knowledge_set, cid, expect=("proposed",), state="approved" if verdict == "approve" else "rejected",
                                 decided_by=who, decided_at=int(time.time()), decide_note=note)
    if not ok:
        raise AuthError("이미 정한 후보다", status_code=409)
    logger.info("상호작용 — 지식 후보 %s %s by %s", cid, "승인" if verdict == "approve" else "반려", who)
    if verdict == "reject":
        return {"state": "rejected"}
    return await _send(st, settings, cid, ("approved",))


@router.post("/admin/knowledge/{cid}/send")
async def admin_knowledge_send(cid: str, request: Request, principal: Principal = Depends(get_current_principal),
                               settings: Settings = Depends(enabled), _csrf: None = Depends(require_csrf)) -> dict:
    """승인됐는데 보내지 못한(키가 없던 · 실패한) 후보를 다시 보낸다."""
    ensure(principal, APPROVER)
    st = store_of(request.app, settings)
    cand = await asyncio.to_thread(st.knowledge_get, cid)
    if cand is None:
        raise AuthError("없는 후보다", status_code=404)
    if cand["state"] not in ("approved", "send_failed"):
        raise AuthError("승인됐고 아직 보내지 않은 후보만 보낸다", status_code=409)
    return await _send(st, settings, cid, ("approved", "send_failed"))


# 한 마디 경로(/admin/{eid})는 맨 끝에 둔다 — 앞에 두면 /admin/aggregate · /admin/knowledge 같은 창구를 원장 id 로 먼저 집는다.
@router.get("/admin/{eid}", response_model=None)
def admin_get(eid: str, request: Request, raw: bool = False, principal: Principal = Depends(get_current_principal),
              settings: Settings = Depends(enabled)) -> dict | PlainTextResponse:
    """남의 원문 열기 — 열 때마다 view_audit 한 줄(contract §6). raw=1 은 공유 대화의 기록 파일 원문(가린 것)."""
    ensure(principal, ANALYST)
    st = store_of(request.app, settings)
    ev = st.get(eid)
    if ev is None:
        raise AuthError("없는 기록이다", status_code=404)
    ev = _with_shared(st, ev, None, raw=raw)
    viewer = _who(principal)
    st.audit(viewer=viewer, owner=ev.get("actor"), action="open_raw" if raw else "open", event_id=eid,
             shared_id=(ev.get("shared") or {}).get("id"))
    logger.info("상호작용 — 분석가 원문 열기: %s → %s(%s)%s", viewer, eid, ev.get("actor"), " 원문 파일" if raw else "")
    if raw:
        body = (ev.get("shared") or {}).get("raw")
        if body is None:
            raise AuthError("원문 파일이 없는 기록이다", status_code=404)
        return PlainTextResponse(body, media_type="application/x-ndjson; charset=utf-8")
    return ev
