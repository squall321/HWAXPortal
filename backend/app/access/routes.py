# 소속·허가 API — 내 권한·허가 요청(사용자), 소속·허가 편집·요청 결정(관리자), 게이트웨이 조회
from __future__ import annotations

import hmac
import json
import logging
import re
from pathlib import Path

import httpx
from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field

from app.access.hub_view import AREAS_MAX, HEADER_NAME, HEADER_PORTAL, MODES, format_view, parse_view
from app.access.policy import ADMIN_GROUP, compute
from app.auth.errors import AuthError
from app.auth.provider import Principal
from app.auth.routes.connections import _invalidate_gateway_cache
from app.auth.user_store import norm_email
from app.config import Settings, get_settings
from app.deps import get_current_principal, require_csrf, require_role

logger = logging.getLogger(__name__)
router = APIRouter(tags=["access"])


def _store(request: Request):
    return request.app.state.user_store


def _policy(request: Request):
    return request.app.state.access.get()


def _hidden(request: Request, policy) -> set[str]:
    """이 박스에서 안 열리는 사내 전용 플랫폼(예: Knox 연계) — 권한 표·요청에서 뺀다. 표시만 가린다."""
    catalog = getattr(request.app.state, "catalog", None)
    return policy.hidden_keys(catalog.live_ids()) if catalog is not None else set()


def _reason_text(reason: str, policy, affiliation: str) -> str:
    """사람에게 보일 허가 이유."""
    if reason == "admin":
        return "관리자"
    if reason == "grant":
        return "개별 허가"
    if reason == "affiliation":
        label = (policy.affiliations.get(affiliation) or {}).get("label") or affiliation
        return f"소속 기본({label})"
    if reason == "default":
        return "모든 사용자 기본"
    if reason.startswith("implied:"):
        src = policy.item(reason.split(":", 1)[1])
        return f"{src.label if src else reason}에 포함"
    return reason


def _taglines(request: Request) -> dict[str, str]:
    """앱 타일 id → 한 줄 소개(systems.yaml tagline). 권한 표의 플랫폼 줄에 설명이 없어 무엇을 요청하는지 알 수 없었다
    (docs/ui-refresh 단계 4) — access.yaml 에 desc 가 없으면 그 플랫폼 타일의 소개를 빌린다."""
    catalog = getattr(request.app.state, "catalog", None)
    if catalog is None:
        return {}
    return {s.id: s.tagline for s in catalog.all() if getattr(s, "tagline", None)}


def _table(policy, ents, pending: dict[str, dict], hidden: set[str], taglines: dict[str, str] | None = None) -> dict:
    def row(i):
        allowed = i.key in ents.keys
        desc = i.desc or next((taglines[s] for s in i.systems if s in (taglines or {})), "")
        return {"key": i.key, "id": i.id, "label": i.label, "desc": desc, "allowed": allowed,
                "reason": (_reason_text(ents.reasons[i.key], policy, ents.affiliation)
                           if allowed else ""),
                "request": pending.get(i.key),
                # 게이트웨이 백엔드가 딸린 항목 — PAT(개인 Claude) 로 열리는 것이 이것들이다(TokenPage).
                "tools": bool(i.gateway)}
    return {"features": [row(i) for i in policy.items if i.kind == "feature"],
            "platforms": [row(i) for i in policy.items if i.kind == "platform" and i.key not in hidden]}


@router.get("/auth/access")
def my_access(request: Request, principal: Principal = Depends(get_current_principal),
              settings: Settings = Depends(get_settings)) -> dict:
    """내 권한 — 모든 기능·플랫폼에 대해 쓸 수 있나, 왜, 요청했으면 그 상태."""
    policy = _policy(request)
    ents = getattr(request.state, "entitlements", None) or compute(
        policy, groups=principal.groups, row=_store(request).get(principal.email),
        admin_emails=settings.portal_admin_email_set)
    pending = {}
    for r in _store(request).list_requests(email=principal.email, limit=500):
        if r["key"] not in pending:           # 최신순 — 키마다 가장 최근 요청만
            pending[r["key"]] = {"id": r["id"], "status": r["status"],
                                 "created_at": r["created_at"]}
    aff = policy.affiliations.get(ents.affiliation)
    return {"affiliation": ents.affiliation, "affiliation_label": (aff or {}).get("label") or "",
            "is_admin": ents.is_admin, **_table(policy, ents, pending, _hidden(request, policy), _taglines(request))}


class AccessRequestIn(BaseModel):
    key: str = Field(min_length=6, max_length=80)
    note: str = Field(default="", max_length=500)


@router.post("/auth/access/requests")
def request_access(body: AccessRequestIn, request: Request,
                   principal: Principal = Depends(get_current_principal),
                   _csrf: None = Depends(require_csrf)) -> dict:
    policy = _policy(request)
    if policy.item(body.key) is None or body.key in _hidden(request, policy):
        raise AuthError("모르는 권한입니다", status_code=404)
    if body.key in principal.groups:
        raise AuthError("이미 쓸 수 있는 권한입니다", status_code=409)
    return _store(request).create_request(email=principal.email, key=body.key, note=body.note)


# ── 허브에 보일 앱(개인 MCP 시야에서 끄기 — docs/mcp-app-toggle) ─────────────────────
# 끄기는 권한이 아니라 선호다: 게이트웨이가 **개인 PAT** 의 tools/list·search_tools·list_tool_apps 에서만 숨기고,
# 이름을 주면 invoke_tool 로는 여전히 부른다(D-3). 웹 챗·웹 심의·절차는 영향 없다(D-2). Claude Code 에서 돌리는 심의
# 워크플로는 개인 PAT 라 적용된다 — 파이프라인이 필수 도구(보고서 저장·근거 조회)는 이름으로 부른다(D-7).
_APP_KEY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$")
_HUB_NOTE = ("끈 앱은 개인 Claude(Code·Desktop 등)의 허브 도구 목록과 search_tools 에서 빠진다. search_tools 는 바로, "
             "열려 있는 Claude 세션의 도구 목록은 재연결해야 바뀐다(Claude Code: /mcp 에서 hwax 재연결 또는 재시작 · "
             "Desktop: 완전히 종료 후 다시 실행). 포털 웹 챗·웹 심의에는 영향이 없다.")


async def _gateway_tools_map(settings: Settings) -> dict | None:
    """게이트웨이 `/tools-map` 전체(무인증 — 브라우저는 못 닿는다, nginx 404). 못 닿거나 꼴이 틀리면 None — '모름'이다(502)."""
    base = (settings.mcp_gateway_url or "").rstrip("/")
    try:
        async with httpx.AsyncClient(timeout=10) as cli:
            r = await cli.get(f"{base}/tools-map")
        if r.status_code != 200:
            return None
        body = r.json()
    except Exception:  # noqa: BLE001 — 게이트웨이 불통은 '목록 없음'이 아니라 '모름'이다(502)
        return None
    return body if isinstance(body, dict) else None


async def _gateway_apps(settings: Settings) -> list[dict] | None:
    """게이트웨이 `/tools-map` 의 apps[](라벨·도구 수·연결) — `_gateway`(허브 자체 도구)는 끌 수 없으므로 뺀다. 못 닿으면 None."""
    tm = await _gateway_tools_map(settings)
    if tm is None:
        return None
    return [a for a in tm.get("apps") or [] if isinstance(a, dict) and a.get("app") and a.get("app") != "_gateway"]


def _hub_apps_view(policy, ents, apps: list[dict], muted: set[str]) -> dict:
    rows, known = [], set()
    for a in apps:
        key = str(a["app"])
        known.add(key)
        need = policy.keys_for_gateway([key])
        rows.append({"app": key, "label": str(a.get("label") or key),
                     "description": str(a.get("description") or "")[:300],
                     "tool_count": int(a.get("tool_count") or 0), "reachable": bool(a.get("reachable")),
                     # 포털 권한 표 기준(게이트웨이도 같은 표로 막는다). 권한 없는 앱은 끄지 않아도 안 보인다.
                     "allowed": (not need) or bool(set(need) & set(ents.keys)),
                     "muted": key in muted})
    # 지금 게이트웨이에 없는 앱을 끈 기록 — 조용히 사라지지 않게 보인다(내려간 앱이 돌아오면 그대로 꺼져 있다)
    for key in sorted(muted - known):
        rows.append({"app": key, "label": key, "description": "", "tool_count": 0, "reachable": False,
                     "allowed": True, "muted": True, "absent": True})
    return {"apps": rows, "muted": sorted(muted), "note": _HUB_NOTE}


@router.get("/auth/access/apps")
async def my_hub_apps(request: Request, principal: Principal = Depends(get_current_principal),
                      settings: Settings = Depends(get_settings)) -> dict:
    """허브에 보일 앱 — 앱마다 도구 수·연결·권한·끔 여부."""
    policy = _policy(request)
    row = _store(request).get(principal.email) or {}
    ents = getattr(request.state, "entitlements", None) or compute(
        policy, groups=principal.groups, row=row or None, admin_emails=settings.portal_admin_email_set)
    apps = await _gateway_apps(settings)
    if apps is None:
        raise AuthError("게이트웨이에 닿지 못해 앱 목록을 만들 수 없습니다 — 잠시 뒤 다시 여세요", status_code=502)
    return _hub_apps_view(policy, ents, apps, set(row.get("hub_muted_apps") or []))


class HubAppIn(BaseModel):
    muted: bool


@router.put("/auth/access/apps/{key}")
async def set_hub_app(key: str, body: HubAppIn, request: Request,
                      principal: Principal = Depends(get_current_principal),
                      settings: Settings = Depends(get_settings),
                      _csrf: None = Depends(require_csrf)) -> dict:
    """앱 **하나**를 끄거나 켠다(두 탭이 서로의 선택을 덮지 않게 — 저장소가 잠금 안에서 한 번에 고친다).
    끌 때는 지금 게이트웨이에 있는 앱만 받고, 켤 때는 언제든 받는다 — 게이트웨이에서 빠진 앱의 끈 기록도 지울 수 있게.
    바꾼 뒤 게이트웨이 캐시를 바로 깨서 search_tools 에 즉시 반영한다."""
    if key == "_gateway":
        raise AuthError("허브 자체 도구(_gateway)는 끌 수 없습니다", status_code=400)
    if not _APP_KEY.match(key):
        raise AuthError(f"모르는 앱입니다: {key[:80]}", status_code=400)
    apps = await _gateway_apps(settings)
    if apps is None:
        raise AuthError("게이트웨이에 닿지 못해 앱을 확인할 수 없습니다 — 잠시 뒤 다시 시도하세요", status_code=502)
    if body.muted and key not in {str(a["app"]) for a in apps}:
        raise AuthError(f"모르는 앱입니다: {key[:80]}", status_code=400)
    store = _store(request)
    new = store.set_hub_app_muted(principal.email, key, body.muted)
    if new is None:
        raise AuthError("계정 원장에 없는 사용자입니다 — 로그아웃 후 다시 로그인하세요", status_code=404)
    await _invalidate_gateway_cache(settings, principal.email)
    policy = _policy(request)
    ents = getattr(request.state, "entitlements", None) or compute(
        policy, groups=principal.groups, row=store.get(principal.email),
        admin_emails=settings.portal_admin_email_set)
    return _hub_apps_view(policy, ents, apps, set(new))


# ── 개인 Claude 보기(docs/request-1029 E-4 — 사용자 결정 10-31) ──────────────────────────────────────────
# 전체(지금 그대로) · 묶음(고른 영역 + 정본 읽기 도구 + 허브 자체 도구, 형제 허브 사본은 뺀다) · 가벼운(search_tools · invoke_tool + 패널 도구 ·
# verify_answer · list_tool_apps — docs/request-1125 G-1) · 목적(고른 목적들의 단계 도구 + 그 목적 앱의 패널 도구 + 허브 자체 도구 — docs/mcp-modernize
# M3, 게이트웨이 손잡이 GATEWAY_PURPOSE_VIEW). 게이트웨이가
# **개인 PAT 의 tools/list 에만** 얹는다 — 검색 · 부르기 · 이름 · 권한은 그대로다(선호이지 권한이 아니다). 끄기와 같은 길(권한 응답 · 같은 면제 ·
# 같은 캐시 깨기)이고, 연결 머리 X-HWAX-View 가 이 설정을 덮는다(리포 .mcp.json 은 늘 full — 리포 파이프라인은 늘 전체 목록으로 돈다).
# ⚠ 게이트웨이는 이 설정을 머리 `X-HWAX-View: portal` 로 청한 연결에만 얹는다 — 이 화면의 등록 배치 · 명령이 Claude Code · Desktop 에 단다. 머리 없는
#   연결(내 토큰으로 서버에서 도는 리스크 심사 · 위키 앱, 스크립트)은 늘 전체다. 모든 개인 PAT 에 얹던 때는 가벼운을 고른 사람의 리스크 심사가 도구가
#   없다고 읽어 live_denied 로 굳었다(검토 10-31, docs/request-1029 C-41).
_VIEW_NOTE = (f"보기는 이 화면의 등록 배치 · 명령으로 붙인 개인 Claude(Code · Desktop — 연결 머리 {HEADER_NAME}: {HEADER_PORTAL})의 허브 도구 "
              "목록(tools/list)만 줄인다 — 목록 밖 도구도 search_tools 로 찾아 invoke_tool 로 부르고, 권한은 그대로다. 그 머리가 없는 연결(이 기능 전에 "
              "등록한 Claude, 내 토큰으로 서버에서 도는 앱, 스크립트, Gemini · Codex)은 늘 전체다. 열려 있는 Claude 세션의 목록은 재연결해야 바뀐다. "
              "포털 웹 챗 · 웹 심의 · 절차와 리포 파이프라인(.mcp.json)도 늘 전체다. 보기를 고르지 않으면 허브가 정한 기본 보기가 간다(화면의 '기본' 표시).")


def _purpose_items(tm: dict) -> list[dict]:
    """게이트웨이 `/tools-map` 의 purposes.items — 목적 보기를 모르는 옛 게이트웨이 · 끈 박스(GATEWAY_PURPOSES=0)는 칸이 없어 빈 목록이다."""
    p = tm.get("purposes")
    items = p.get("items") if isinstance(p, dict) else None
    return [i for i in items or [] if isinstance(i, dict) and i.get("key")]


def _hub_view_body(policy, ents, tm: dict, view: str, muted: set[str]) -> dict:
    """보기 화면의 표 — 지금 보기 · 영역 골라 쓰기(영역마다 내 권한 안의 도구 수) · 목적 골라 쓰기(목적마다 제목 · 요약 · 관련 앱 · 내 권한 안의
    단계 도구 수) · 미분류 수. 셈은 게이트웨이 `/tools-map` 의 map · areas · purposes 와 포털 권한 표로 한다 — 끈 앱과 형제 허브 사본(apps[].role ==
    sibling — 묶음 보기가 싣지 않는다)과 허브 자체 도구(늘 실린다)는 세지 않는다.
    목적은 `/tools-map` 의 purposes(목적 72개 남짓 — 제목 · 요약 · 단계 이름)만 읽어 화면에 쓸 칸만 내린다 — 목적 묶음 전체를 글로 펴는
    list_tool_apps(by='purpose')(37K 자)는 부르지 않는다(docs/mcp-modernize M3). 트리거 · 질의 예 · 단계 차례는 브라우저로 보내지 않는다."""
    # 고르지 않았으면(또는 저장 값이 틀린 꼴이면) 게이트웨이가 포털 연결에 주는 기본 보기다 — `/tools-map` 의 default_view(docs/token-saving TS-22 — 역할
    # 「보고서 · 지식」 의 묶음). 그 칸이 없는 옛 게이트웨이는 고르지 않은 사람에게 전체를 준다(종전 그대로).
    picked = parse_view(view)
    default = parse_view(tm.get("default_view")) or ("full", [])
    mode, keys = picked or default
    areas = keys if mode == "bundle" else []
    purposes = keys if mode == "purpose" else []
    roles = {str(a.get("app")): a.get("role") for a in tm.get("apps") or [] if isinstance(a, dict)}
    labels = {str(a.get("app")): str(a.get("label") or a.get("app")) for a in tm.get("apps") or [] if isinstance(a, dict)}

    def usable(key: str) -> bool:                 # 내 권한 안이고 끄지 않은 백엔드 앱(허브 자체 도구는 늘 실려 세지 않는다)
        if key == "_gateway" or key in muted:
            return False
        need = policy.keys_for_gateway([key])
        return (not need) or bool(set(need) & set(ents.keys))

    def counted(key: str, area: str) -> bool:     # 묶음이 싣는 셈 — 형제 허브 사본은 읽기(지식 영역)만 든다(TS-22, 목적 보기는 단계에 있으면 싣는다)
        return (roles.get(key) != "sibling" or area == "knowledge") and usable(key)
    by_area: dict[str, int] = {}
    names_by_area: dict[str, set[str]] = {}
    unclassified = 0
    names_area = tm.get("areas") or {}
    tmap = tm.get("map") or {}
    for name, key in tmap.items():
        a = str(names_area.get(name) or "")
        if not counted(str(key), a):
            continue
        if a:
            by_area[a] = by_area.get(a, 0) + 1
            names_by_area.setdefault(a, set()).add(name)
        else:
            unclassified += 1
    # 어느 묶음에나 드는 도구(게이트웨이 `/tools-map` 의 bundle_base — 정본 허브 핵심 읽기 · bundle_always) — 역할 수가 게이트웨이 셈 · 실제 목록과 맞게
    # 더한다(12-04 반대 검토 — 지식 영역이 없는 역할마다 정본 읽기 수만큼 적었다). 칸이 없는 옛 게이트웨이는 영역 합 그대로다.
    base = {str(n) for n in tm.get("bundle_base") or [] if str(n) in tmap and usable(str(tmap[str(n)]))}
    meta = [m for m in tm.get("area_meta") or [] if isinstance(m, dict) and m.get("area")]
    known = {str(m["area"]) for m in meta}
    # 게이트웨이가 보기를 아나 — `/tools-map` 의 views 가 보기 셋을 다 말할 때만. 모르는 옛 게이트웨이는 권한 응답의 view 를 읽지 않아 늘 전체로 돈다 —
    # 저장은 하되 화면이 그렇다고 알린다(종전엔 '저장했습니다' 만 보였다, 검토 10-31).
    views = {str(v) for v in tm.get("views") or []} if isinstance(tm.get("views"), list) else set()
    items = _purpose_items(tm)

    def purpose_row(it: dict) -> dict:
        # 단계 도구 가운데 이 박스에 있고(노출 이름이 있다) 내 권한 안인 것 — 목적 보기가 실제로 더 싣는 셈(허브 자체 도구는 늘 실려 세지 않는다)
        names = {str(st.get("name")) for st in it.get("steps") or []
                 if isinstance(st, dict) and st.get("name") and usable(str(st.get("backend") or ""))}
        apps = [str(a) for a in it.get("apps") or [] if str(a) and str(a) != "_gateway"]
        return {"key": str(it["key"]), "title": str(it.get("title") or it["key"])[:120], "summary": str(it.get("summary") or "")[:300],
                "kind": str(it.get("kind") or ""), "apps": [{"app": a, "label": labels.get(a, a)} for a in apps],
                "live": bool(it.get("live")), "tool_count": len(names), "step_count": len(it.get("steps") or [])}
    known_p = {str(i["key"]) for i in items}
    # 역할 단추(TS-22) — 게이트웨이 `/tools-map` 의 roles(영역 위의 이름 붙은 묶음). 수는 그 역할 영역들의 내 권한 안 도구 수의 합(영역 칸과 같은 셈)
    role_opts = []
    for r in tm.get("roles") or []:
        if not isinstance(r, dict) or not r.get("key"):
            continue
        ra = [str(a) for a in r.get("areas") or [] if str(a) in known]
        if ra:
            role_opts.append({"key": str(r["key"])[:32], "label": str(r.get("label") or r["key"])[:60],
                              "description": str(r.get("description") or "")[:300], "areas": ra, "default": r.get("default") is True,
                              "tool_count": len(base.union(*(names_by_area.get(a, set()) for a in ra)))})
    return {"mode": mode, "areas": areas, "unknown_areas": [a for a in areas if a not in known],
            # 사람이 고른 보기인가 — 아니면 위 mode · areas 는 허브가 주는 기본 보기다(화면이 '기본' 이라고 보인다)
            "saved": picked is not None, "role_options": role_opts,
            "area_options": [{"area": str(m["area"]), "label": str(m.get("label") or m["area"]),
                              "description": str(m.get("description") or "")[:300], "tool_count": by_area.get(str(m["area"]), 0)}
                             for m in meta],
            "purposes": purposes, "unknown_purposes": [k for k in purposes if k not in known_p],
            "purpose_options": [purpose_row(i) for i in items],
            "unclassified": unclassified, "note": _VIEW_NOTE,
            # 앞 셋(E-4)과 목적(M3)을 따로 묻는다 — 목적 보기 손잡이(GATEWAY_PURPOSE_VIEW)를 끈 게이트웨이도 앞 셋은 안다
            "view_supported": {"full", "bundle", "light"} <= views,
            "purpose_supported": "purpose" in views and bool(items)}


@router.get("/auth/access/view")
async def my_hub_view(request: Request, principal: Principal = Depends(get_current_principal),
                      settings: Settings = Depends(get_settings)) -> dict:
    """내 개인 Claude 보기 — 지금 보기와 영역 골라 쓰기(영역마다 도구 수)."""
    policy = _policy(request)
    row = _store(request).get(principal.email) or {}
    ents = getattr(request.state, "entitlements", None) or compute(
        policy, groups=principal.groups, row=row or None, admin_emails=settings.portal_admin_email_set)
    tm = await _gateway_tools_map(settings)
    if tm is None:
        raise AuthError("게이트웨이에 닿지 못해 영역 목록을 만들 수 없습니다 — 잠시 뒤 다시 여세요", status_code=502)
    return _hub_view_body(policy, ents, tm, str(row.get("hub_view") or ""), set(row.get("hub_muted_apps") or []))


class HubViewIn(BaseModel):
    mode: str = Field(max_length=10)
    areas: list[str] = Field(default_factory=list, max_length=AREAS_MAX)
    purposes: list[str] = Field(default_factory=list, max_length=AREAS_MAX)   # 목적 보기의 목적 키(게이트웨이 tool_purposes.json)


@router.put("/auth/access/view")
async def set_hub_view(body: HubViewIn, request: Request,
                       principal: Principal = Depends(get_current_principal),
                       settings: Settings = Depends(get_settings),
                       _csrf: None = Depends(require_csrf)) -> dict:
    """보기를 바꾼다. 묶음은 영역이 하나 이상이고, 영역은 지금 게이트웨이의 영역 키(`/tools-map` 의 area_meta)만 받는다 — 오타가 빈 묶음이 되지
    않게. 목적은 목적 키(`/tools-map` 의 purposes)가 하나 이상이고, 이 박스에 단계가 있는 목적만 받는다(docs/mcp-modernize M3). 바꾼 뒤 게이트웨이 캐시를 바로 깬다(끄기와 같다 — 새 연결부터 먹는다, 열린 세션은 재연결). 게이트웨이가 보기를 모르면(옛 판) 저장은 하고
    응답의 view_supported 가 false 다 — 화면이 '아직 전체로 돈다' 고 알린다."""
    mode = body.mode.strip().lower()
    if mode not in MODES:
        raise AuthError(f"모르는 보기입니다: {body.mode[:10]} — {' · '.join(MODES)}", status_code=400)
    tm = await _gateway_tools_map(settings)
    if tm is None:
        raise AuthError("게이트웨이에 닿지 못해 영역을 확인할 수 없습니다 — 잠시 뒤 다시 시도하세요", status_code=502)
    areas = list(dict.fromkeys(a.strip().lower() for a in body.areas if a.strip())) if mode == "bundle" else []
    if mode == "bundle":
        known = {str(m.get("area")) for m in tm.get("area_meta") or [] if isinstance(m, dict) and m.get("area")}
        if not areas:
            raise AuthError("묶음 보기는 영역을 하나 이상 고릅니다", status_code=400)
        bad = [a for a in areas if a not in known]
        if bad:
            raise AuthError(f"모르는 영역입니다: {', '.join(bad)[:120]}", status_code=400)
    if mode == "purpose":
        # 목적 키는 지금 게이트웨이의 목적 표(`/tools-map` purposes)로만 받는다 — 오타 · 다른 박스의 키가 빈 목적이 되지 않게. 목적 보기를 모르는(또는
        # 손잡이를 끈) 게이트웨이는 그 글을 틀린 꼴(전체)로 읽으므로 저장하지 않는다 — 묶음 · 가벼운과 달리 '저장했지만 전체로 돈다' 를 만들지 않는다.
        views = tm.get("views") if isinstance(tm.get("views"), list) else []
        items = {str(i["key"]): i for i in _purpose_items(tm)}
        if "purpose" not in {str(v) for v in views} or not items:
            raise AuthError("지금 허브(게이트웨이)는 목적 보기를 모릅니다 — 게이트웨이를 새 판으로 올리거나 GATEWAY_PURPOSE_VIEW 를 켠 뒤 고르세요", status_code=400)
        areas = list(dict.fromkeys(a.strip().lower() for a in body.purposes if a.strip()))
        if not areas:
            raise AuthError("목적 보기는 목적을 하나 이상 고릅니다", status_code=400)
        bad = [a for a in areas if a not in items]
        if bad:
            raise AuthError(f"모르는 목적입니다: {', '.join(bad)[:120]}", status_code=400)
        dead = [a for a in areas if not items[a].get("live")]
        if dead:
            raise AuthError(f"이 박스에 단계가 하나도 없는 목적입니다: {', '.join(dead)[:120]}", status_code=400)
    text = format_view(mode, areas)
    if parse_view(text) is None:                  # 게이트웨이가 못 읽는 글은 저장하지 않는다(키 꼴 — hub_view.AREA_RE)
        raise AuthError("영역 · 목적 이름의 꼴이 틀렸습니다", status_code=400)
    store = _store(request)
    if store.set_hub_view(principal.email, text) is None:
        raise AuthError("계정 원장에 없는 사용자입니다 — 로그아웃 후 다시 로그인하세요", status_code=404)
    await _invalidate_gateway_cache(settings, principal.email)
    row = store.get(principal.email) or {}
    policy = _policy(request)
    ents = getattr(request.state, "entitlements", None) or compute(
        policy, groups=principal.groups, row=row or None, admin_emails=settings.portal_admin_email_set)
    return _hub_view_body(policy, ents, tm, text, set(row.get("hub_muted_apps") or []))


# ── 관리자 ──────────────────────────────────────────────────────────────────
@router.get("/auth/access/policy")
def access_policy(request: Request, _p: Principal = Depends(get_current_principal)) -> dict:
    """정책 표(기능·플랫폼·소속) — 관리자 화면의 체크 목록과 내 권한 페이지의 머리말."""
    policy = _policy(request)
    hidden = _hidden(request, policy)
    return {"features": [{"key": i.key, "label": i.label, "desc": i.desc,
                          "implies": list(i.implies)} for i in policy.items if i.kind == "feature"],
            "platforms": [{"key": i.key, "label": i.label, "desc": i.desc} for i in policy.items
                          if i.kind == "platform" and i.key not in hidden],
            "affiliations": [{"id": k, "label": v["label"], "grants": v["grants"]}
                             for k, v in policy.affiliations.items()],
            "default_grants": policy.default_grants}


@router.get("/auth/access/requests")
def list_access_requests(request: Request, status: str = Query(default="pending", max_length=20),
                         _admin: Principal = Depends(require_role(ADMIN_GROUP))) -> list[dict]:
    return _store(request).list_requests(status=status or None)


class DecideIn(BaseModel):
    approve: bool


@router.post("/auth/access/requests/{req_id}/decide")
def decide_access_request(req_id: int, body: DecideIn, request: Request,
                          admin: Principal = Depends(require_role(ADMIN_GROUP)),
                          _csrf: None = Depends(require_csrf)) -> dict:
    out = _store(request).decide_request(req_id, approve=body.approve, by=admin.email)
    if out is None:
        raise AuthError("대기 중인 요청이 아닙니다", status_code=404)
    return out


class UserAccessIn(BaseModel):
    affiliation: str | None = Field(default=None, max_length=40)
    grants: list[str] | None = Field(default=None, max_length=100)
    # 관리자 지정(true)·해제(false) — 안 주면 안 건드린다. 원장 groups 의 portal-admin 을 붙이거나 뗀다.
    admin: bool | None = None


def _set_admin(request: Request, settings: Settings, by: Principal, row: dict, on: bool) -> int:
    """관리자 지정·해제(10차 요청 §3) — 종전엔 활성 사용자의 관리자 여부를 바꾸는 라우트가 없었다. 폐기한 PAT 수를 돌려준다.

    거절하는 것 넷. 전부 **쓰기 전에** 본다(마지막 관리자만 저장소가 잠금 안에서 쓰기와 함께 본다).
      · 자기 자신 해제 — 실수 한 번으로 화면에서 스스로를 내보낸다.
      · 고정 관리자 해제 — PORTAL_ADMIN_EMAILS 는 박스 설정이라 원장을 고쳐도 그대로 관리자다. 됐다고 답하면 '해제했는데
        여전히 관리자' 가 된다 — 어디서 바꾸는지 말하고 거절한다.
      · 마지막 관리자 해제 — 아무도 이 화면을 못 열게 되면 되돌리는 길이 박스의 셸뿐이다.
      · 활성이 아닌 계정 지정 — 승인 대기는 '관리자로 승인' 으로, 정지는 다시 활성화한 뒤에.
    """
    target = row["email"]
    pinned = settings.portal_admin_email_set
    if on and row.get("status") != "active":
        raise AuthError("활성 계정만 관리자로 지정할 수 있습니다 — 승인 대기는 '관리자로 승인' 을 쓰고, "
                        "정지된 계정은 다시 활성화한 뒤에 지정하세요", status_code=409)
    if not on and target == norm_email(by.email or ""):
        raise AuthError("자기 자신의 관리자 권한은 해제할 수 없습니다 — 다른 관리자에게 요청하세요", status_code=409)
    if not on and target in pinned:
        raise AuthError("고정 관리자입니다 — 박스 설정 PORTAL_ADMIN_EMAILS 에 있는 주소라 화면에서 해제할 수 없습니다. "
                        "그 값에서 빼고 포털을 다시 띄워야 합니다", status_code=409)
    got = _store(request).set_admin(target, on, pinned=pinned)
    if got == "last":
        raise AuthError("마지막 관리자는 해제할 수 없습니다 — 먼저 다른 활성 사용자를 관리자로 지정하세요", status_code=409)
    if got != "set":
        return 0
    # ⚠ 해제는 그 사람의 PAT 까지 죽인다 — 정지 때와 같은 자리다(auth/routes/local.py). 관리자이던 때 받은 토큰에는 표지가
    # 박혀 있고(이 변경 전 발급분), 포털은 이제 그 표지를 안 믿지만 표지를 그대로 믿는 하위가 남아 있을 수 있다.
    revoked = 0
    if not on:
        ts = getattr(request.app.state, "token_store", None)
        revoked = ts.revoke_all_for(target) if ts is not None else 0
    # 누가 누구를 관리자로 만들거나 내렸는지는 남긴다 — WARNING 이어야 남는다(포털은 INFO 를 버린다).
    logger.warning("관리자 %s: %s by %s (PAT %d개 폐기)", "지정" if on else "해제", target, by.email, revoked)
    return revoked


@router.patch("/auth/access/users/{email}")
async def set_user_access(email: str, body: UserAccessIn, request: Request,
                          admin: Principal = Depends(require_role(ADMIN_GROUP)),
                          settings: Settings = Depends(get_settings),
                          _csrf: None = Depends(require_csrf)) -> dict:
    """소속·개별 허가·관리자 지정 편집. 표에 없는 키·소속은 거절한다 — 오타가 권한이 되지 않게.
    바꾼 뒤 게이트웨이의 그 사람 캐시를 깬다 — 게이트웨이는 권한(keys·is_admin)을 60초 들고 있어, 포털에서 거둔 권한이
    개인 Claude(PAT) 길로는 그동안 그대로 통했다(정지는 이미 깬다 — auth/routes/local.py). best-effort 다."""
    policy = _policy(request)
    if body.affiliation and body.affiliation not in policy.affiliations:
        raise AuthError(f"모르는 소속입니다: {body.affiliation}", status_code=422)
    if body.grants is not None:
        bad = [g for g in body.grants if policy.item(g) is None]
        if bad:
            raise AuthError(f"모르는 권한입니다: {', '.join(bad)}", status_code=422)
    store = _store(request)
    row = store.get(email)
    if row is None:
        raise AuthError("사용자가 없습니다", status_code=404)
    # 관리자 쪽을 먼저 한다 — 거절되면 소속·허가도 쓰지 않는다(반만 저장된 요청을 만들지 않는다).
    revoked = _set_admin(request, settings, admin, row, body.admin) if body.admin is not None else 0
    store.set_access(email, affiliation=body.affiliation, grants=body.grants)
    await _invalidate_gateway_cache(settings, row["email"])
    u = store.get(email) or {}
    return {"email": u.get("email"), "affiliation": u.get("affiliation") or "",
            "grants": u.get("grants") or [], "admin": ADMIN_GROUP in (u.get("groups") or []),
            "pats_revoked": revoked}


# ── 게이트웨이 내부 조회 — 공유 시크릿으로만 연다(connections 와 같은 문) ─────────────
def _internal(request: Request, settings: Settings) -> None:
    expected = settings.gateway_shared_token
    if not expected:
        raise AuthError("internal access disabled (GATEWAY_SHARED_TOKEN unset)", status_code=503)
    # 공유 시크릿은 **상수 시간**으로 본다 — `!=` 는 앞에서부터 갈려 길이·접두를 흘린다.
    # 같은 리포의 `require_csrf` 가 이미 `compare_digest` 를 쓴다(여기만 달랐다).
    if not hmac.compare_digest(request.headers.get("authorization", ""),
                               f"Bearer {expected}"):
        raise AuthError("forbidden", status_code=403)


@router.get("/internal/access/policy")
def internal_policy(request: Request, settings: Settings = Depends(get_settings)) -> dict:
    """게이트웨이 백엔드별 필요 권한 — 게이트웨이가 allowed_groups 로 쓴다(access-control D-4).

    `connections` 는 외부 연결 선언(박스 권한표의 connect: — docs/ext-connect)이다. 권한 행과 **같은 파싱 · 같은 응답**으로 낸다 — 게이트웨이가
    둘을 따로 받으면 행 없는 선언이나 선언 없는 행을 잠깐이라도 볼 수 있다. 선언 키는 늘 backends 에 있다(connect 는 그 항목의 gateway:
    안에서만 산다). backends 만 읽는 쪽(옛 게이트웨이 · update-collab · update-all)은 그대로 돈다."""
    _internal(request, settings)
    policy = _policy(request)
    return {"backends": policy.gateway_policy(), "connections": policy.gateway_connections()}


@router.get("/internal/access/entitlements")
def internal_entitlements(request: Request, email: str = Query(min_length=3, max_length=200),
                          groups: str = Query(default="", max_length=2000),
                          settings: Settings = Depends(get_settings)) -> dict:
    """이 사람의 **지금** 권한 — 게이트웨이가 PAT 에 박힌 옛 그룹 대신 쓴다(D-2).
    groups 는 토큰이 가진 로그인 그룹인데 **판정에 쓰지 않는다** — 관리자 여부도 원장만 본다(10차 요청 §4). 게이트웨이가
    계속 보내므로 받기만 한다.

    `is_admin` 은 게이트웨이가 하위로 넘기는 그룹에 `portal-admin` 을 붙일지 정하는 값이다. 게이트웨이는 PAT 에 박힌 표지를
    떼고 이 칸이 **불리언 참**일 때만 다시 붙인다 — 칸 이름을 바꾸면 관리자 표지가 하위로 가지 않는다(같은 배포로 나간다).

    `affiliation` 도 함께 낸다 — 앱이 **소속 단위 읽기 공유**를 하려면 이 값이 필요하다
    (DynaForge 자동 반입 리포트, W-93). 소속은 원장 한 곳(`users.affiliation`)에서만 나오고
    정지된 계정은 `compute` 가 빈 값으로 내린다 — 권한과 같은 문을 지난다.
    `label` 은 사람에게 보일 이름일 뿐이다. **범위 판정은 id 로 한다**(라벨은 바뀔 수 있다)."""
    _internal(request, settings)
    policy = _policy(request)
    base = [g for g in groups.split(",") if g]
    row = _store(request).get(email)
    ents = compute(policy, groups=base, row=row, admin_emails=settings.portal_admin_email_set)
    # ⚠ **표에 없는 소속 id 는 빈 값으로 내린다.** 조직 개편으로 access.yaml 에서 소속을 지워도
    # 원장 `users.affiliation` 에는 옛 값이 남는다. 포털 권한은 그 순간 끊기는데(`compute` 의
    # `aff in policy.affiliations`), 이 응답만 옛 id 를 계속 내면 앱은 **없어진 소속으로** 예전
    # 구성원끼리 서로의 문서를 계속 읽는다 — 권한은 거둬졌는데 공유만 살아 있는 상태다.
    known = policy.affiliations.get(ents.affiliation) or {}
    aff = ents.affiliation if known else ""
    return {"email": email, "keys": sorted(ents.keys), "affiliation": aff,
            "affiliation_label": str(known.get("label") or ""),
            "is_admin": ents.is_admin,
            # 허브에서 끈 앱 — 게이트웨이가 개인 PAT 시야에서 숨긴다(docs/mcp-app-toggle). 권한과 무관한 선호다.
            "muted_apps": sorted((row or {}).get("hub_muted_apps") or []),
            # 개인 Claude 보기(app/access/hub_view.py 의 글) — 게이트웨이가 개인 PAT 의 tools/list 에만 얹는다(docs/request-1029 E-4). 끄기처럼 선호다.
            # 칸 이름 · 글 꼴을 바꾸면 사람 설정이 조용히 전체로 떨어진다 — 게이트웨이 시험이 hub_view.py 를 읽어 맞댄다.
            # 고르지 않은 사람은 빈 글이다(docs/token-saving TS-22) — 게이트웨이가 포털 연결에 기본 묶음을 준다. 종전엔 'full' 을 실어 '전체를 골랐다' 와
            # 가를 수 없었다(옛 게이트웨이는 빈 글도 전체로 읽는다 — 종전과 같다).
            "view": str((row or {}).get("hub_view") or "")}


class AccessCheckIn(BaseModel):
    email: str = Field(min_length=3, max_length=200)
    need: list[str] = Field(default_factory=list, max_length=20)


@router.post("/internal/access/check")
def internal_access_check(body: AccessCheckIn, request: Request, settings: Settings = Depends(get_settings)) -> dict:
    """이 사람이 포털 원장에 있는 사람이고 need 가운데 하나를 **지금** 가졌나 — {known, allowed}. 게이트웨이가 자동 사슬에서 DynaForge 세션 주인의
    StepForge 권한을 볼 때만 부른다(docs/cad-revision-loop RL-D37).

    entitlements 와 따로 둔 까닭 둘 — ① 원장에 없는 이메일도 entitlements 에서는 기본 허가를 받아 '쓸 수 있다' 로 보인다(PAT 는 원장 사람만 받으니
    거기서는 괜찮다). ② 이메일이 주소에 실리면 접속 로그 · httpx 로그에 남는다 — 여기는 본문으로만 받는다."""
    _internal(request, settings)
    row = _store(request).get(body.email.strip().lower())
    if row is None:
        return {"known": False, "allowed": False}
    ents = compute(_policy(request), groups=[], row=row, admin_emails=settings.portal_admin_email_set)
    active = str(row.get("status") or "") == "active"      # 승인 전(pending) · 정지(disabled)는 아니다
    return {"known": True, "allowed": active and (not body.need or bool(set(body.need) & set(ents.keys)))}


@router.get("/internal/org-taxonomy")
def internal_org_taxonomy(request: Request, settings: Settings = Depends(get_settings)) -> dict:
    """전문가 조직도 라벨 정본 — 게이트웨이가 받아 MCP(클로드)에도 같은 계층을 보여 준다.

    ⚠ 정본은 `frontend/src/components/chat/orgTaxonomy.json` 파일 하나다. 프론트가 그 파일을
    import 하고 여기서는 같은 파일을 읽어 내보낸다 — 파이썬으로 옮겨 적으면 두 조직도가 갈린다
    (AIDataHub 는 도메인 **코드**만 주고 사람 이름표가 없어서 이 표가 필요하다)."""
    _internal(request, settings)
    path = Path(__file__).resolve().parents[3] / "frontend" / "src" / "components" / "chat" / "orgTaxonomy.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001 — 없으면 코드가 그대로 보이는 조직도가 된다(치명적이지 않다)
        raise AuthError(f"org taxonomy unavailable: {exc}", status_code=503) from exc
