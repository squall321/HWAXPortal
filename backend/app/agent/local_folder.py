# 웹 챗 「내 PC 폴더」의 포털 몫 — 챗 요청 칸(local_folder) · 중계 조건 · 브라우저 결과 창구 · 화면용 상태(docs/local-workspace §2.2 · §2.4)
"""브라우저가 연 PC 폴더에서 에이전트가 부른 도구(local_*)를 실행하고, 그 답을 이 창구로 돌려준다. 포털은 폴더 내용을 보지 않는다 — 칸을 옮기고 답을
그 사람의 것으로 붙여 넘길 뿐이다.

  GET  /agent/local/status    화면이 폴더 입구를 그릴지 — {enabled, reason}. 박스 스위치 문 밖이다(화면이 숨길 까닭을 알아야 한다).
  POST /agent/local/result    {id, ok, text, error} → 에이전트 서버 /local/result 에 user_email 을 붙여 넘기고 답의 상태 · 본문을 그대로 돌려준다.

결과 창구는 세션 쿠키 + CSRF 로만 받는다 — 폴더는 브라우저 탭에만 있다(패널 창구 · HA-20 과 같은 까닭). 박스 스위치가 꺼져 있으면 인증보다 먼저 404 다.
글의 길이에 상한을 두지 않는다(사용자 결정 12-01 — LW-13). 모델이 한 번에 볼 양은 에이전트 서버의 루프 맞추기가 창에 맞춘다.
"""
from __future__ import annotations

import logging

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, StrictBool, ValidationError

from app.auth.errors import AuthError
from app.auth.provider import Principal
from app.config import Settings, get_settings
from app.deps import ensure, get_current_principal, require_csrf

logger = logging.getLogger(__name__)

FEATURE = "feat:local-folder"

router = APIRouter(prefix="/agent/local", tags=["agent-local-folder"])

# 시험이 바꿔 끼우는 자리 — 에이전트 서버로 가는 클라이언트. 챗 중계의 공유 클라이언트(app.state.agent_client)를 쓰지 않는다 — 그 풀은 챗 퍼밋 수와
# 같아, 폴더 답을 기다리는 챗 턴이 풀을 다 쥐고 있으면 그 답을 넘길 연결을 못 얻어 턴이 기한까지 멈춘다.
_client_factory = lambda timeout: httpx.AsyncClient(timeout=timeout)  # noqa: E731


class LocalFolderIn(BaseModel):
    """챗 요청의 local_folder 칸 — 사람이 연 폴더의 이름과 「쓰기 허용」 스위치. 폴더가 열려 있을 때만 화면이 싣는다. 쓰기는 도구를 여는 일이라
    참거짓만 받는다("true" · 1 을 참으로 바꿔 열지 않는다)."""
    model_config = {"extra": "forbid"}

    name: str = Field(min_length=1, max_length=200)
    write: StrictBool = False


class LocalResultIn(BaseModel):
    """브라우저가 실행한 도구의 답. id 는 에이전트 서버가 낸 사건의 것(32자 hex — 꼴은 넓게 받고 판정은 에이전트 서버가 한다). text 는 길이 상한이
    없다(LW-13). 오류 글은 사람이 읽는 한 줄이라 2,000자에서 막는다."""
    model_config = {"extra": "forbid"}

    id: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_-]{1,64}$")
    ok: StrictBool
    text: str = ""
    error: str = Field(default="", max_length=2000)


def _bearer(request: Request) -> bool:
    return request.headers.get("authorization", "")[:7].lower() == "bearer "


def relay_value(request: Request, value: LocalFolderIn | None, principal: Principal, settings: Settings) -> dict | None:
    """에이전트 서버에 local_folder 를 실을까 — 박스 스위치가 켜져 있고, feat:local-folder 가 있고, 세션 쿠키 요청일 때만. PAT(스크립트 · 개인
    Claude)로 온 챗은 폴더를 가진 화면이 없다 — 말없이 버린다(패널 표지 _relay_ui_host 와 같은 자세)."""
    if value is None or not settings.local_folder_enabled or FEATURE not in principal.groups or _bearer(request):
        return None
    return {"name": value.name, "write": value.write}


def _knob(settings: Settings = Depends(get_settings)) -> None:
    """박스 스위치가 꺼져 있으면 없는 창구와 같은 404 다 — 인증 · CSRF 보다 먼저 본다(패널 창구 _knob 와 같다)."""
    if not settings.local_folder_enabled:
        raise HTTPException(status_code=404, detail="Not Found")


def _session_only(request: Request) -> None:
    if _bearer(request):
        raise AuthError("이 창구는 브라우저 세션으로만 받는다 — 폴더는 그 브라우저 탭에만 있다", status_code=401)


@router.get("/status")
def local_status(principal: Principal = Depends(get_current_principal), settings: Settings = Depends(get_settings)) -> dict:
    """화면이 「폴더 열기」를 그릴지. 꺼진 박스 · 권한 없음이면 그리지 않는다(까닭은 reason)."""
    if not settings.local_folder_enabled:
        return {"enabled": False, "reason": "off"}
    if FEATURE not in principal.groups:
        return {"enabled": False, "reason": "permission"}
    return {"enabled": True, "reason": None}


@router.post("/result", dependencies=[Depends(_knob), Depends(_session_only)])
async def local_result(
    request: Request,
    principal: Principal = Depends(get_current_principal),
    _csrf: None = Depends(require_csrf),
    settings: Settings = Depends(get_settings),
):
    """브라우저의 답을 에이전트 서버로 — 누구의 답인지는 검증된 세션 주체에서 채운다(본문의 값이 아니다). 에이전트 서버의 상태 코드와 본문을 그대로
    돌려준다(200 · 404 unknown_call · 409 already). 포털은 글을 남기지 않는다(감사에도 — 폴더 내용이다).

    본문은 세션 · CSRF · 권한을 본 뒤에 읽는다 — 본문 칸을 함수 인자로 두면 FastAPI 가 의존성보다 먼저 통째로 읽고 풀어, 로그인하지 않은 요청도 상한
    없는 본문(LW-13)을 포털 메모리에 올릴 수 있었다(12-04 반대 검토). 틀린 꼴은 종전과 같은 422 다."""
    ensure(principal, FEATURE)
    try:
        body = LocalResultIn.model_validate_json(await request.body())
    except ValidationError as exc:
        raise RequestValidationError(exc.errors()) from None
    payload = {"id": body.id, "user_email": principal.email, "ok": body.ok, "text": body.text, "error": body.error}
    try:
        async with _client_factory(httpx.Timeout(settings.agent_request_timeout)) as client:
            r = await client.post(f"{settings.agent_server_url}/local/result", json=payload)
    except httpx.HTTPError as exc:
        logger.warning("폴더 결과를 에이전트 서버에 넘기지 못했다(%s) sub=%s", type(exc).__name__, principal.subject)
        raise AuthError("에이전트 서버에 닿지 못해 폴더 결과를 넘기지 못했습니다 — 잠시 뒤 다시 물어보세요",
                        status_code=502, code="agent_unreachable") from exc
    try:
        data = r.json()
    except ValueError as exc:
        logger.warning("폴더 결과 — 에이전트 서버의 답이 JSON 이 아니다(HTTP %s)", r.status_code)
        raise AuthError("에이전트 서버의 답을 읽지 못했습니다", status_code=502, code="agent_bad_reply") from exc
    return JSONResponse(status_code=r.status_code, content=data)
