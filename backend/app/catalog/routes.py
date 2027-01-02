"""Catalog endpoints.

  GET  /systems            — tiles the current user may see (required_role + 플랫폼 허가 plat:*).
  GET  /systems/{id}       — one tile (404 if hidden/absent).
  GET  /systems/{id}/access — Bearer PAT 의 주인이 이 앱을 쓸 수 있나(앱 서버가 묻는다).
  POST /systems/reload     — re-read systems.yaml without restart (admin only, CSRF-guarded).
"""

from fastapi import APIRouter, Depends, Request

from app.access.policy import filter_tiles
from app.auth.errors import AuthError
from app.auth.pat_verify import is_read_only, pat_principal, verify_pat_claims
from app.auth.provider import Principal
from app.catalog.registry import CatalogRegistry
from app.config import Settings, get_settings
from app.deps import entitled, get_catalog, get_current_principal, require_csrf, require_role
from app.schemas.system import LinkedSystem, SystemRead

router = APIRouter(prefix="/systems", tags=["catalog"])


def _fill_host(url: str | None, request: Request) -> str | None:
    """external-url 의 {host} 를 요청 Host(브라우저가 보는 호스트)로 치환 — 박스별 하드코딩 없이
    다른 포트의 서비스(예: report-archive :3000)를 직결 링크로 열 수 있게 한다."""
    if not url or "{host}" not in url:
        return url
    host = (request.headers.get("x-forwarded-host") or request.headers.get("host") or "")
    host = host.split(",")[0].strip().split(":")[0]  # 첫 항목, 포트 제거
    return url.replace("{host}", host) if host else url


def visible_systems(request: Request, catalog: CatalogRegistry,
                    principal: Principal) -> list[LinkedSystem]:
    """이 사람에게 보이는 타일 — required_role 에 더해 그 타일의 플랫폼 허가(access-control)."""
    systems = catalog.visible_for(principal.groups)
    if "feat:upload" not in principal.groups:
        systems = [s for s in systems if s.id != "docforge"]
    access = getattr(request.app.state, "access", None)
    return systems if access is None else filter_tiles(access.get(), systems, principal.groups)


def _to_read(s: LinkedSystem, request: Request) -> SystemRead:
    return SystemRead(
        id=s.id,
        name=s.name,
        description=s.description,
        tagline=s.tagline,
        icon=s.icon,
        accent=s.accent,
        category=s.category,
        status=s.status,
        integration_type=s.integration_type,
        # external-url → expose the URL (tile opens it directly). proxy → hide it (the SPA opens
        # the same-origin /<id>/ path; nginx proxies internally). handoffs → /systems/{id}/launch.
        url=_fill_host(s.url, request) if s.integration_type == "external-url" else None,
    )


@router.get("", response_model=list[SystemRead])
def list_systems(
    request: Request,
    principal: Principal = Depends(get_current_principal),
    catalog: CatalogRegistry = Depends(get_catalog),
) -> list[SystemRead]:
    return [_to_read(s, request) for s in visible_systems(request, catalog, principal)]


@router.get("/{system_id}", response_model=SystemRead)
def get_system(
    system_id: str,
    request: Request,
    principal: Principal = Depends(get_current_principal),
    catalog: CatalogRegistry = Depends(get_catalog),
) -> SystemRead:
    visible = {s.id for s in visible_systems(request, catalog, principal)}
    system = catalog.get(system_id)
    if not system or system_id not in visible:
        raise AuthError("system not found", status_code=404)
    return _to_read(system, request)


def token_person(request: Request, settings: Settings) -> tuple[Principal, dict]:
    """`Authorization: Bearer` 로 온 포털 토큰의 주인과 클레임. 권한은 토큰에 박힌 값이 아니라 지금 원장으로 다시 계산한다."""
    auth = request.headers.get("authorization", "")
    if auth[:7].lower() != "bearer ":
        raise AuthError("Authorization: Bearer <포털 토큰> 이 필요합니다", status_code=401, code="token_required")
    try:
        claims = verify_pat_claims(auth[7:].strip(), keystore=request.app.state.keystore,
                                   revoked_jtis=request.app.state.token_store.revoked_jtis(),
                                   audience=settings.pat_chat_audience)
    except Exception as exc:  # noqa: BLE001 — 어떤 검증 실패든 401(principal_pat_or_session 과 같다)
        raise AuthError("포털 토큰이 유효하지 않습니다(만료 · 폐기 · 다른 용도)", status_code=401, code="token_invalid") from exc
    try:
        return entitled(request, pat_principal(claims), settings.portal_admin_email_set), claims
    except AuthError as exc:
        raise AuthError(exc.message, status_code=exc.status_code, code="account_disabled") from exc


@router.get("/{system_id}/access")
def app_access(
    system_id: str,
    request: Request,
    settings: Settings = Depends(get_settings),
    catalog: CatalogRegistry = Depends(get_catalog),
) -> dict:
    """앱이 받은 포털 토큰(PAT)을 확인한다 — 누구이고, 이 앱을 쓸 수 있고, 읽기 전용인가(docs/forge-rollout/rest-credential).

    앱 서버가 사람에게서 받은 `Authorization: Bearer` 를 그대로 넘겨 부른다. 쿠키는 보지 않는다(브라우저 화면은 세션으로
    `/systems/{id}` 를 쓴다). 권한은 토큰에 박힌 값이 아니라 지금 원장으로 다시 계산한다."""
    principal, claims = token_person(request, settings)
    if system_id not in {s.id for s in visible_systems(request, catalog, principal)}:
        raise AuthError("이 앱을 쓸 권한이 없습니다 — 내 권한 페이지에서 요청할 수 있습니다", status_code=403,
                        code="permission_denied")
    email = principal.email.strip().lower()
    if "@" not in email:  # 앱은 이메일로 고친 사람을 적는다 — 이메일이 없으면 누가 했는지 남지 않는다
        raise AuthError("토큰 주인의 이메일을 알 수 없습니다", status_code=403, code="no_email")
    return {"system": system_id, "email": email, "name": principal.display_name or email,
            "read_only": is_read_only(claims)}


@router.post("/reload")
def reload_catalog(
    catalog: CatalogRegistry = Depends(get_catalog),
    _admin: Principal = Depends(require_role("portal-admin")),
    _csrf: None = Depends(require_csrf),
) -> dict[str, int | str]:
    count = catalog.reload()
    return {"status": "reloaded", "count": count}
