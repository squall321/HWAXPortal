# PC 의 Claude Code(hwax-glm 실행기)가 부르는 Anthropic Messages 창구 — PAT 를 확인해 에이전트 서버 번역기로 바이트 그대로 흘리는 중계
"""PC 에이전트 GLM 길의 포털 몫(docs/local-workspace PLAN §3.2 · LW-6 ~ LW-9).

PC 의 Claude Code 를 `hwax-glm` 실행기로 띄우면 ANTHROPIC_BASE_URL 이 `<포털>/agent/pc-llm` 이라 요청이 여기로 온다.

    POST /agent/pc-llm/v1/messages                  (stream 참 · 거짓 둘 다)
    POST /agent/pc-llm/v1/messages/count_tokens

포털은 **자격만** 본다 — 번역 · 한도 · 관문 · 사람별 토큰 셈은 에이전트 서버 몫이다(LW-7).

  · 박스 스위치 PC_LLM_ENABLED(기본 끔) — 꺼지면 404. 자격보다 먼저 본다(꺼진 박스는 이 길이 없는 것과 같게).
  · 자격은 `x-api-key` 또는 `Authorization: Bearer` 의 PAT(청중 pat_chat_audience — MCP 와 같은 토큰). 쿠키는 보지 않는다 — CSRF 없이 열린
    창구라 브라우저 세션을 받으면 다른 사이트가 그 사람 몰래 부를 수 있다. 두 머리가 다 오면 PAT 로 검증되는 쪽을 쓴다(사람 셸에 남은 진짜
    Anthropic 키가 x-api-key 로 함께 와도 막히지 않게).
  · 권한 feat:pc-llm(grant_only — 운영자가 사람마다). 권한은 요청마다 원장으로 다시 센다(entitled — 거둔 권한이 PAT 수명 동안 남지 않는다).
  · 막는 답은 Anthropic 오류 꼴 `{"type": "error", "error": {"type", "message"}}` — Claude Code 가 그 message 를 화면에 그대로 낸다.

본문 크기 상한은 두지 않는다(사용자 결정 12-01 — LW-13). 본문은 바이트 그대로 넘기고, 머리 `X-HWAX-User` 에 검증한 이메일을 싣는다(사람이 보낸 머리는 하나도 넘기지 않는다 —
같은 이름의 머리로 남을 사칭하지 못한다). 답은 상태 · 형식 · 바이트를 조각마다 흘린다(SSE 를 모으지 않는다). 질의 문자열(`?beta=true` 등)은
버린다. 감사는 요청마다 한 줄(사건 pc_llm — 모델 · stream · 상태)이고 본문은 남기지 않는다. 자격을 넘기 전의 거절(스위치 · 토큰)은 사람을
모르므로 남기지 않는다.

시간 한도는 챗 턴과 같은 침묵 한도(AGENT_CHAT_IDLE_TIMEOUT_S — 바이트 사이 간격)다. 에이전트 서버가 스트림에 15초마다 ping 을 싣고, 비스트리밍
답은 Claude Code 자신의 요청 한도(API_TIMEOUT_MS 기본 10분)가 먼저 걸린다. 연결 풀은 챗과 따로 둔다(main.py 의 pc_llm_client) — PC 요청이
몰려도 챗 중계의 연결을 빼앗지 않게.
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncIterator, Callable
from typing import Any

import anyio
import httpx
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, Response, StreamingResponse

from app.auth.errors import AuthError
from app.auth.pat_verify import verify_pat
from app.auth.provider import Principal
from app.config import Settings, get_settings
from app.deps import entitled

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/agent/pc-llm", tags=["agent-pc-llm"])

FEATURE = "feat:pc-llm"
POOL_MAX = 32                        # 에이전트 서버로 가는 전용 연결 수(main.py) — 에이전트 서버가 동시 4 · 사람당 2 로 줄 세운다
_JSON_IN_THREAD = 1024 * 1024        # 이보다 큰 본문은 스레드에서 푼다 — 이벤트 루프를 붙들지 않게

# Anthropic 오류 낱말 — 상태 코드마다(나머지는 api_error)
_ERR_TYPES = {400: "invalid_request_error", 401: "authentication_error", 403: "permission_error",
              404: "not_found_error", 429: "rate_limit_error"}


def error_response(status: int, message: str, headers: dict[str, str] | None = None) -> JSONResponse:
    """Anthropic 오류 꼴의 답."""
    return JSONResponse(status_code=status, headers=headers,
                        content={"type": "error", "error": {"type": _ERR_TYPES.get(status, "api_error"), "message": message}})


def _sse_error(message: str) -> bytes:
    """스트림이 이미 시작된 뒤의 실패 — Anthropic 스트림의 error 사건(머리를 이미 보내 상태 코드는 바꿀 수 없다)."""
    data = json.dumps({"type": "error", "error": {"type": "api_error", "message": message}}, ensure_ascii=False)
    return f"event: error\ndata: {data}\n\n".encode()


def _principal(request: Request, settings: Settings) -> Principal:
    """x-api-key · Authorization: Bearer 의 PAT 를 검증하고 지금 권한을 얹는다. 쿠키는 보지 않는다. 실패는 AuthError(401 · 정지 계정 403)."""
    cands: list[str] = []
    key = request.headers.get("x-api-key", "").strip()
    if key:
        cands.append(key)
    auth = request.headers.get("authorization", "")
    if auth[:7].lower() == "bearer " and auth[7:].strip():
        cands.append(auth[7:].strip())
    if not cands:
        raise AuthError("포털 개인 토큰(PAT)이 없다 — hwax-glm 실행기로 띄웠는지, 실행기의 ANTHROPIC_AUTH_TOKEN 이 비지 않았는지 본다",
                        status_code=401)
    revoked = request.app.state.token_store.revoked_jtis()
    for tok in cands:
        try:
            p = verify_pat(tok, keystore=request.app.state.keystore, revoked_jtis=revoked,
                           audience=settings.pat_chat_audience)
        except Exception:  # noqa: BLE001 — 어떤 검증 실패든 다음 후보로(모두 실패하면 401)
            continue
        return entitled(request, p, settings.portal_admin_email_set)
    raise AuthError("포털 개인 토큰(PAT)이 맞지 않는다(만료 · 폐기 · 다른 포털의 토큰) — 토큰 화면에서 새로 발급해 실행기 배치를 다시 받는다",
                    status_code=401)


class _RelayStream(StreamingResponse):
    """에이전트 서버의 답을 조각마다 흘린다. 끝나든 끊기든 상류를 닫고 감사를 한 번 남긴다.

    send 가 끊김으로 실패하면 Starlette 는 생성기를 yield 에 세워 둔 채 나가므로(routes._ReleasingStream 과 같은 까닭) 여기서 생성기와 상류를
    함께 닫는다 — 그래야 Claude Code 가 끊은(사람이 Esc) 요청이 에이전트 서버 · GLM 에서도 멈춘다."""

    def __init__(self, upstream: httpx.Response, *, sse: bool, on_done: Callable[[str], None], **kw: Any) -> None:
        self._up = upstream
        self._sse = sse
        self._on_done = on_done
        self._outcome = "cancelled"      # 끝까지 흘리면 ok, 상류가 끊기면 idle · broken
        super().__init__(self._pump(), **kw)

    async def _pump(self) -> AsyncIterator[bytes]:
        # aiter_bytes — 압축하지 말라고 청했으니(accept-encoding: identity) 받은 조각 그대로다. 그래도 상류가 압축해 보내면 풀어서 낸다 — 그 머리
        # (content-encoding)는 넘기지 않으므로 풀린 바이트가 맞다. 조각을 모으지 않는다(크기를 정하지 않은 chunker 는 받은 대로 낸다).
        try:
            async for chunk in self._up.aiter_bytes():
                if chunk:
                    yield chunk
            self._outcome = "ok"
        except httpx.ReadTimeout:
            self._outcome = "idle"
            if self._sse:
                yield _sse_error("에이전트 서버가 오래 아무 신호도 보내지 않아 답을 끊었다(AGENT_CHAT_IDLE_TIMEOUT_S) — 다시 시도하고, "
                                 "되풀이되면 관리자에게 알린다")
        except httpx.HTTPError as exc:
            self._outcome = "broken"
            logger.warning("PC 에이전트 GLM 길 — 에이전트 서버 답이 중간에 끊겼다: %s", type(exc).__name__)
            if self._sse:
                yield _sse_error("에이전트 서버와의 연결이 답 도중에 끊겼다 — 다시 시도한다")

    async def __call__(self, scope, receive, send) -> None:
        try:
            await super().__call__(scope, receive, send)
        finally:
            with anyio.CancelScope(shield=True):
                await self.body_iterator.aclose()  # type: ignore[attr-defined]
                await self._up.aclose()
            try:
                self._on_done(self._outcome)
            except Exception:  # noqa: BLE001 — 감사 실패가 응답 정리를 막지 않는다
                logger.warning("PC 에이전트 GLM 길 — 감사 줄을 남기지 못했다", exc_info=True)


async def _relay(request: Request, settings: Settings, path: str) -> Response:
    """스위치 → 자격 → 권한 → 본문 → 중계. path 는 에이전트 서버 /pc-llm/v1/ 아래(messages · messages/count_tokens)."""
    if not settings.pc_llm_enabled:
        return error_response(404, "이 포털 박스는 PC 에이전트 GLM 길을 켜지 않았다(PC_LLM_ENABLED) — 운영자에게 문의한다")
    try:
        principal = _principal(request, settings)
    except AuthError as exc:
        return error_response(exc.status_code, exc.message)
    audit = request.app.state.agent_audit
    kind = path.rsplit("/", 1)[-1]          # messages | count_tokens

    def _refuse(status: int, reason: str, message: str) -> JSONResponse:
        audit.record(principal=principal.subject, event="pc_llm", status="rejected",
                     meta={"path": kind, "http": status, "reason": reason})
        return error_response(status, message)

    if FEATURE not in principal.groups:
        return _refuse(403, "feature", "PC 에이전트 GLM 길 권한(feat:pc-llm)이 없다 — 운영자가 사람마다 준다. 포털의 '내 권한' 에서 요청한다")
    email = (principal.email or "").strip()
    if not email:
        return _refuse(403, "no_email", "이 토큰에는 사람 이메일이 없다 — 토큰 화면에서 새로 발급한다")

    # 본문 — 크기 상한 없이 다 읽는다(LW-13). 모델 · stream 을 감사에 적으려고 푼다 — 넘기는 것은 받은 바이트 그대로다
    raw = await request.body()
    try:
        body = await asyncio.to_thread(json.loads, raw) if len(raw) > _JSON_IN_THREAD else json.loads(raw)
    except ValueError:
        body = None
    if not isinstance(body, dict):
        return _refuse(400, "not_json", "요청 본문이 JSON 객체가 아니다")
    model = str(body.get("model") or "")[:100]
    stream = body.get("stream") is True

    client: httpx.AsyncClient = request.app.state.pc_llm_client
    idle = settings.agent_chat_idle_timeout_s
    req = client.build_request(
        "POST", f"{settings.agent_server_url.rstrip('/')}/pc-llm/v1/{path}", content=raw,
        # 사람이 보낸 머리는 넘기지 않는다 — 신원은 검증한 이메일 하나다. 압축하지 않게 청한다(바이트를 그대로 흘린다).
        headers={"content-type": "application/json", "accept-encoding": "identity", "x-hwax-user": email},
        timeout=httpx.Timeout(settings.agent_request_timeout, read=idle if idle > 0 else None),
    )
    meta: dict[str, Any] = {"path": kind, "model": model, "stream": stream}
    try:
        up = await client.send(req, stream=True)
    except httpx.PoolTimeout:
        audit.record(principal=principal.subject, event="pc_llm", status="error", meta={**meta, "http": 429, "reason": "pool"})
        return error_response(429, "포털의 PC 에이전트 연결이 모두 쓰이고 있다 — 잠시 뒤 다시 시도한다", headers={"retry-after": "10"})
    except httpx.ReadTimeout:
        audit.record(principal=principal.subject, event="pc_llm", status="error", meta={**meta, "http": 504, "reason": "agent_idle"})
        return error_response(504, f"에이전트 서버가 {idle:.0f}초 동안 답하지 않았다(AGENT_CHAT_IDLE_TIMEOUT_S) — 다시 시도한다")
    except httpx.HTTPError as exc:
        audit.record(principal=principal.subject, event="pc_llm", status="error",
                     meta={**meta, "http": 502, "reason": "agent_unreachable", "exc": type(exc).__name__})
        return error_response(502, "에이전트 서버에 닿지 못했다 — 잠시 뒤 다시 시도하고, 되풀이되면 관리자에게 알린다")

    ctype = up.headers.get("content-type", "application/json")
    sse = ctype.lower().startswith("text/event-stream")
    headers = {"content-type": ctype}
    if "retry-after" in up.headers:          # 에이전트 서버의 한도(429) — Claude Code 가 이 값만큼 쉬고 다시 낸다
        headers["retry-after"] = up.headers["retry-after"]
    if sse:
        headers.update({"cache-control": "no-cache", "x-accel-buffering": "no"})

    def _done(outcome: str) -> None:
        ok = up.status_code < 400 and outcome == "ok"
        audit.record(principal=principal.subject, event="pc_llm",
                     status="ok" if ok else "cancelled" if outcome == "cancelled" else "error",
                     meta={**meta, "http": up.status_code, "outcome": outcome})

    return _RelayStream(up, sse=sse, on_done=_done, status_code=up.status_code, headers=headers)


@router.post("/v1/messages")
async def messages(request: Request, settings: Settings = Depends(get_settings)) -> Response:
    """Anthropic Messages — 본문 · 답을 그대로 중계한다(stream 참이면 SSE 를 조각마다)."""
    return await _relay(request, settings, "messages")


@router.post("/v1/messages/count_tokens")
async def count_tokens(request: Request, settings: Settings = Depends(get_settings)) -> Response:
    """토큰 어림 — 에이전트 서버가 상류에 묻지 않고 센다."""
    return await _relay(request, settings, "messages/count_tokens")
