# 앱 서버가 부른 사람의 자격으로 StepForge · DynaForge 를 부르는 중계(docs/forge-cad/person-credential)
"""GET · HEAD · POST /systems/{앱}/link/{step-forge | dyna-forge}/{경로}

부품 앱은 자기 서버에서 StepForge 의 STEP 과 DynaForge 의 덱을 가져온다. 앱에 토큰을 적어 두면 모두가 그 토큰 주인의 것을 본다. 이 길은
앱이 받은 요청의 자격(화면이면 세션 쿠키와 CSRF 값, 스크립트면 포털 토큰)을 그대로 받아, 포털이 그 사람의 짧은 토큰을 만들어 게이트웨이의
REST 다리로 잇는다. 앱은 토큰을 받지 않는다. 무엇을 부를 수 있는지는 게이트웨이와 그 사이트가 정한다 — 그 사람이 스스로 부를 때와 같다.
"""
import logging
from urllib.parse import quote

import httpx
from fastapi import APIRouter, Depends, Request
from starlette.requests import ClientDisconnect

from app.agent.routes import _site_pat
from app.agent.wda_deck import _DeckFileStream
from app.auth.errors import AuthError
from app.auth.jwt_service import JWTService
from app.auth.pat_verify import is_read_only
from app.auth.provider import Principal
from app.catalog.registry import CatalogRegistry
from app.catalog.routes import token_person, visible_systems
from app.config import Settings, get_settings
from app.deps import get_catalog, get_current_principal, get_jwt_service, require_csrf

logger = logging.getLogger("hwax.link")
router = APIRouter(prefix="/systems", tags=["catalog"])

SITES = ("step-forge", "dyna-forge")
_UP = ("accept", "accept-encoding", "content-type", "range")
_DOWN = ("content-type", "content-length", "content-encoding", "content-disposition", "content-range", "accept-ranges", "etag")
_WAIT = httpx.Timeout(115, connect=10)      # 게이트웨이가 위층을 기다리는 110초(REST_PROXY_UPSTREAM_TIMEOUT_S)보다 조금 길다 — 까닭이 먼저 온다


def person(
    system_id: str,
    site: str,
    request: Request,
    settings: Settings = Depends(get_settings),
    jwt_service: JWTService = Depends(get_jwt_service),
    catalog: CatalogRegistry = Depends(get_catalog),
) -> tuple[Principal, bool]:
    """부른 사람과 읽기 전용인지. 세션으로 오면 읽기에도 CSRF 값을 받는다 — 주소를 여는 것만으로는 불리지 않는다."""
    if site not in SITES:
        raise AuthError("이 길로 갈 수 없는 곳입니다", status_code=404, code="unknown_site")
    if request.headers.get("authorization", "")[:7].lower() == "bearer ":
        who, claims = token_person(request, settings)
        read_only = is_read_only(claims)
    else:
        who, read_only = get_current_principal(request, jwt_service, settings), False
        require_csrf(request, settings)
    if system_id not in {s.id for s in visible_systems(request, catalog, who)}:
        raise AuthError("이 앱을 쓸 권한이 없습니다", status_code=403, code="permission_denied")
    if "@" not in who.email:
        raise AuthError("이메일을 알 수 없는 계정입니다", status_code=403, code="no_email")
    return who, read_only


@router.api_route("/{system_id}/link/{site}/{path:path}", methods=["GET", "HEAD", "POST"])
async def link(
    system_id: str,
    site: str,
    path: str,
    request: Request,
    caller: tuple[Principal, bool] = Depends(person),
    settings: Settings = Depends(get_settings),
):
    who, read_only = caller
    if ".." in path.split("/"):          # httpx 가 접어 게이트웨이의 다른 주소로 간다
        raise AuthError("경로에 .. 를 쓸 수 없습니다", status_code=400, code="bad_path")
    token = _site_pat(request.app.state.keystore, settings, who, site, name=f"link-{system_id}", scopes=("read",) if read_only else ("link",))
    if not token:
        raise AuthError("사용자 자격증명을 만들지 못했습니다", status_code=502, code="no_credential")
    url = f"{settings.mcp_gateway_url.rstrip('/')}/api/{site}/{quote(path, safe='/')}"
    headers = {k: v for k in _UP if (v := request.headers.get(k))} | {"Authorization": f"Bearer {token}"}
    cli = httpx.AsyncClient(timeout=_WAIT)
    try:
        for again in (request.method != "POST", False):
            up = await cli.send(cli.build_request(request.method, url, params=request.query_params.multi_items(), headers=headers,
                                                  content=request.stream() if request.method == "POST" else None), stream=True)
            # 게이트웨이가 낡은 DynaForge 토큰을 막 버렸다 — 다시 부르면 새 토큰으로 간다. 본문을 이미 흘린 POST 는 다시 보내지 못한다
            if not (again and up.status_code == 401 and up.headers.get("x-gateway-token-evicted") == "1"):
                break
            await up.aclose()
        logger.info("app=%s site=%s %s /%s by=%s status=%s", system_id, site, request.method, path[:200], who.email, up.status_code)
        if up.status_code == 401:
            # 자격은 포털이 만들었다 — 그대로 401 로 넘기면 앱이 로그인이 끊긴 것으로 읽는다
            said = (await up.aread())[:2000].decode("utf-8", "replace")
            raise AuthError(f"{site} 가 이 사람의 자격을 받지 않았습니다 — {said}", status_code=502, code="site_refused")
    except BaseException as exc:
        await cli.aclose()
        if not isinstance(exc, (httpx.HTTPError, ClientDisconnect)):
            raise
        logger.warning("app=%s site=%s %s /%s by=%s %r", system_id, site, request.method, path[:200], who.email, exc)
        if isinstance(exc, httpx.TimeoutException) and not isinstance(exc, httpx.ConnectTimeout):
            raise AuthError(f"{site} 가 제때 답하지 않았습니다", status_code=504, code="site_timeout") from exc
        raise AuthError(f"{site} 로 가는 게이트웨이에 닿지 못했습니다", status_code=502, code="site_unreachable") from exc
    # 앱 서버가 읽는 답이다. 브라우저가 포털의 화면으로 열지 못하게 한다
    kept = {k: v for k in _DOWN if (v := up.headers.get(k))} | {"X-Content-Type-Options": "nosniff", "Content-Security-Policy": "sandbox"}
    return _DeckFileStream(up, cli, up.aiter_raw(), status_code=up.status_code, headers=kept)
