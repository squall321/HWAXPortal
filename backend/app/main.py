"""HWAX Portal backend — application assembly.

Routers are wired in as each build phase lands.
Phase 0: health.  Phase 1: auth session + AuthProvider/JWTService on app.state.
"""

import asyncio
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi.exceptions import RequestValidationError
from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_redoc_html, get_swagger_ui_html
from fastapi.responses import HTMLResponse, JSONResponse

from app import changelog as changelog_routes
from app import setup_requests as setup_routes
from app import usage_fold     # 이용 통계의 날마다 접기(docs/ops-dashboard M2 — 손잡이 USAGE_FOLD_S, 0 이면 띄우지 않는다)
from app import routes_health
from app.access import routes as access_routes
from app.access.policy import ADMIN_GROUP, AccessPolicy, sso_default_problems
from app.agent import routes as agent_routes
from app.agent import panel as agent_panel   # MCP Apps 패널 호스트(docs/request-1027 HP-42 — 손잡이 MCP_APPS_HOST 기본 꺼짐)
from app.agent import local_folder as agent_local_folder  # 웹 챗 「내 PC 폴더」 결과 창구 · 상태(docs/local-workspace — 박스 스위치 LOCAL_FOLDER_ENABLED 기본 켬)
from app.agent import wda_deck as agent_deck  # 발표자료로 — RA 보고서를 WebDesignAgents 로(docs/wda-deck — 박스 스위치 WDA_DECK_ENABLED 기본 꺼짐)
from app.agent import report_figures as agent_figures  # 도구 그림을 그 사람 명의로 RA 보고서에(docs/report-figures)
from app.agent import risk_report as agent_risk_report  # 리스크 심사 종합 보고서 판을 그 사람 명의로 RA 초안으로(docs/risk-review-redesign — 리스크 앱의 스위치가 기본 꺼짐)
from app.agent import mcp_delib as agent_mcp_delib  # MCP 로 연 심의를 잡 주인의 포털 대화로 · 진행 카드 상태(docs/request-1125 WD-03 · WD-13)
from app.agent import team_routes as agent_teams  # 전문가 팀 — 미리 만든 주 1 + 보조 4 조합(docs/expert-teams — 저장소는 절차 저장소의 연결을 같이 쓴다)
from app.agent import pc_llm as agent_pc_llm  # PC 에이전트 GLM 길 — PC 의 Claude Code 가 부르는 Anthropic 창구 중계(docs/local-workspace §3.2 — 박스 스위치 PC_LLM_ENABLED 기본 꺼짐)
from app.agent.audit import AuditLog
from app.agent.conv_store import ConversationStore
from app.interactions import collector as interactions_collector  # 상호작용 기록 수집기(docs/interaction-data — 박스 스위치 INTERACTIONS_ENABLED 기본 꺼짐)
from app.interactions import process as interactions_process  # 상호작용 가공층 밤 배치(M5 — INTERACTIONS_PROCESS_S 기본 0 = 안 띄움)
from app.interactions import routes as interactions_routes
from app.auth.downstream import JwtDownstreamIssuer
from app.auth.errors import AuthError
from app.auth.keystore import KeyStore
from app.auth.routes import access_history as auth_access_history
from app.auth.routes import tool_search_review as auth_tool_search_review
from app.auth.routes import usage as auth_usage
from app.auth.routes import llm_status as auth_llm_status
from app.auth.routes import seat_review as auth_seat_review
from app.auth.routes import jwks as auth_jwks
from app.auth.routes import launch as auth_launch
from app.auth.routes import ste_credential as auth_ste_credential
from app.auth.routes import connections as auth_connections
from app.auth.routes import local as auth_local
from app.auth.routes import pat as auth_pat
from app.auth.routes import saml as auth_saml
from app.auth.routes import session as auth_session
from app.auth.routes import tlscert as auth_tlscert
from app.auth.token_store import TokenStore
from app.auth.user_store import UserStore
from app.catalog import link as catalog_link  # 앱 서버가 부른 사람의 자격으로 StepForge · DynaForge 를 부르는 중계(docs/forge-cad)
from app.catalog import routes as catalog_routes
from app.catalog.registry import CatalogRegistry
from app.config import get_settings, startup_problems, startup_warnings
from app.auth.provider import Principal
from app.deps import build_services, require_role
from app.mail import routes as mail_routes
from app.mail.service import build_mail_backend
from app.mcp import routes as mcp_routes
from app.mcp.registry import McpRegistry
from app.notices import poller as notice_poller
from app.notices import routes as notice_routes
from app.notices.store import NoticeStore

settings = get_settings()
_log = logging.getLogger(__name__)


def _agent_timeout(s) -> httpx.Timeout:
    """에이전트 서버로 가는 공유 클라이언트의 한도. read 만 따로다 — AGENT_STREAM_IDLE_TIMEOUT_S(침묵 한도), 0 이하는 끔(무제한)."""
    idle = s.agent_stream_idle_timeout_s
    return httpx.Timeout(s.agent_request_timeout, read=idle if idle > 0 else None)


def _tighten_sqlite(settings) -> list[str]:
    """포털 sqlite 다섯(+ -wal · -shm · -journal)을 0600 으로 맞춘다 → 바꾼 경로. 만드는 쪽이 umask 대로 644 로 두었다 — 10-27 cae00 에서
    users.sqlite 만 손질로 600 이고 나머지 넷은 644 였다(docs/request-1027 HP-05). 심볼릭 링크(/data 이관)는 대상의 권한을 바꾼다.
    못 바꾸면 경고만 — 기동은 막지 않는다."""
    changed: list[str] = []
    for attr in ("user_store_path", "conv_store_path", "token_store_path", "agent_audit_log_path", "procedures_store_path",
                 "interactions_store_path"):
        raw = getattr(settings, attr, None)
        if not raw:
            continue
        base = Path(settings.resolve(raw))
        cands = {base, base.resolve()}
        for b in list(cands):
            cands |= {Path(f"{b}{suf}") for suf in ("-wal", "-shm", "-journal")}
        for p in cands:
            try:
                if p.exists() and (p.stat().st_mode & 0o777) != 0o600:
                    os.chmod(p, 0o600)
                    changed.append(str(p))
            except OSError as exc:
                _log.warning("sqlite 권한을 0600 으로 맞추지 못했다: %s (%r)", p, exc)
    return changed


@asynccontextmanager
async def lifespan(app: FastAPI):
    # ⚠ 아무나 로그인되는 설정이면 **띄우지 않는다**(config.startup_problems 주석). 경고만 남기면
    #   정상 기동과 똑같이 생겨 아무도 모른다 — 실제로 공개 키로 몇 주를 돌았다.
    problems = startup_problems(settings)
    if problems:
        for p in problems:
            _log.critical("기동 거부: %s", p)
        raise RuntimeError("기동 거부 — " + " / ".join(problems))
    # 임시 허용(prod + mock) — 띄우되 조용히 두지 않는다. 로그 CRITICAL + /health/ready 의 temporary.
    warnings = startup_warnings(settings)
    for code, text in warnings:
        _log.critical("임시 허용(기동은 한다) [%s]: %s", code, text)
    app.state.startup_warnings = [code for code, _ in warnings]
    # Build the active auth provider + session token service + catalog once, from config.
    app.state.auth_provider, app.state.jwt_service = build_services(settings)
    app.state.catalog = CatalogRegistry(settings)
    # Downstream propagation: RS256 keystore (auto-gen in dev), launch-token issuer, jti store.
    app.state.keystore = KeyStore(settings)
    app.state.downstream_issuer = JwtDownstreamIssuer(settings, app.state.keystore)
    app.state.token_store = TokenStore(settings)
    app.state.user_store = UserStore(settings)
    # 활성 관리자가 0명인 채 뜨는 것을 조용히 두지 않는다. 관리자는 원장의 표지와 PORTAL_ADMIN_EMAILS 만 본다(D-3) — 관리자를 IdP
    # 그룹으로 받던 박스(mock·oidc)는 그 판정으로 올라온 순간 관리자 화면을 열 사람이 없어지는데, 첫 증상이 '메뉴가 사라졌다' 였고
    # 로그·/health/ready·update-all 어디에도 흔적이 없었다. 막지는 않는다(로그인·챗은 된다). 주소는 싣지 않는다.
    # /health/ready 는 이 값을 기동 때가 아니라 요청 때 다시 센다(routes_health) — 재기동 없이 풀리는 상태다.
    try:
        if app.state.user_store.no_active_admin(settings.portal_admin_email_set):
            _log.critical("활성 관리자 0명 [no_active_admin] — 원장에 사람은 있는데 관리자 화면을 열 사람이 없다. 관리자로 둘 사람의 "
                          "로그인 이메일을 PORTAL_ADMIN_EMAILS(infra/.env)에 적고 포털을 다시 띄운다(mock 박스면 MOCK_USER_EMAIL 의 주소)")
    except Exception:  # noqa: BLE001 — 세지 못해도 기동은 종전대로 간다
        _log.warning("활성 관리자 수를 원장에서 세지 못했다", exc_info=True)
    # 소속·허가 정책(access.yaml) — 요청마다 권한을 계산하는 입력(docs/access-control).
    app.state.access = AccessPolicy(settings)
    # SSO 기본 소속(SSO_DEFAULT_AFFILIATION) — 표에 없는 값이면 적용되지 않고, 전권 소속이면 IdP 를 통과한 누구나 전권이다.
    # 둘 다 막지는 않는다(config 주석). 대신 조용히 두지 않는다 — 여기 로그와 관리자의 배선 설정(setup_requests)에 남긴다.
    # 정책은 원래 첫 요청 때 읽는다 — 값이 있을 때만 여기서 당겨 읽고, 못 읽어도 기동은 종전대로 간다.
    if settings.sso_default_affiliation.strip():
        try:
            for code, text in sso_default_problems(app.state.access.get(), settings.sso_default_affiliation):
                _log.log(logging.CRITICAL if code == "wildcard" else logging.WARNING, "SSO 기본 소속 [%s]: %s", code, text)
        except Exception:  # noqa: BLE001
            _log.warning("SSO 기본 소속(SSO_DEFAULT_AFFILIATION)을 권한 표와 대조하지 못했다", exc_info=True)
    # Mail backend (console in dev; smtp/graph via MAIL_BACKEND env).
    app.state.mail_backend = build_mail_backend(settings)
    # MCP chat (Phase 1): server registry (PR-managed yaml), audit log (compliance), and a
    # concurrency cap (SSE connections hold a worker → Semaphore, 429 over the cap).
    app.state.mcp_registry = McpRegistry(settings)
    app.state.agent_audit = AuditLog(settings)
    # 서버 대화 저장소 — MCP 심의/웹 챗/GLM 이어가기가 공유하는 정본(SQLite, 재시작 내구성).
    app.state.conv_store = ConversationStore(settings)
    # 포털 알림 원장 — 대화 저장소 파일 안의 표 둘(app/notices/store.py 머리 — 새 파일을 레지스트리 · 백업 · 격리에 올리지 않는다). 못 열어도 포털은 뜬다.
    app.state.notice_store = None
    try:
        app.state.notice_store = NoticeStore(settings)
    except Exception:  # noqa: BLE001
        _log.error("알림 원장을 열지 못했다 — 알림만 끄고 포털은 계속 뜬다", exc_info=True)
    app.state.agent_semaphore = asyncio.Semaphore(settings.max_concurrent_chats)
    # One shared httpx client for relaying to the Agent Server — pooled keep-alive, not a
    # fresh TCP+TLS per request. connect/write/pool 은 짧게(죽거나 포화한 서버를 실행 전에 알아챈다), read 는
    # 침묵 한도다(_agent_timeout) — 바이트 사이 간격만 재므로 신호를 내는 스트림은 길이와 무관하게 끊기지 않는다.
    app.state.agent_client = httpx.AsyncClient(
        timeout=_agent_timeout(settings),
        limits=httpx.Limits(max_connections=settings.max_concurrent_chats,
                            max_keepalive_connections=20),
    )
    # 카드 대조 중계(/agent/card-review/*) 전용 — 챗과 연결·퍼밋을 다투지 않는다(config card_review_max_streams, P-14). run 은
    # 세마포어가 그 수에서 429 로 막고, 풀은 거기에 limits·pack·plan 몫 4 를 더한다. 한도는 챗과 같다(read 는 침묵 한도 —
    # 단발 셋은 요청마다 AGENT_UNARY_TIMEOUT_S 를 따로 준다).
    app.state.card_review_semaphore = asyncio.Semaphore(settings.card_review_max_streams)
    app.state.card_review_client = httpx.AsyncClient(
        timeout=_agent_timeout(settings),
        limits=httpx.Limits(max_connections=settings.card_review_max_streams + 4),
    )
    # PC 에이전트 GLM 길(/agent/pc-llm/*) 전용 — PC 의 Claude Code 요청이 몰려도 챗 중계의 연결을 빼앗지 않는다(카드 대조와 같은 까닭). 한도는
    # 요청마다 따로 준다(pc_llm.py — 챗 턴의 침묵 한도). 줄을 세우는 곳은 에이전트 서버(PC_LLM_MAX_INFLIGHT · PC_LLM_PER_USER)다.
    app.state.pc_llm_client = httpx.AsyncClient(
        timeout=_agent_timeout(settings),
        limits=httpx.Limits(max_connections=agent_pc_llm.POOL_MAX),
    )
    # 절차(업무 절차 인벤토리) — 챗과 자원을 공유하지 않는 격리 모듈(docs/procedures/PLAN.md §3).
    # ⚠ 여기서 터져도 포털은 떠야 한다. W-10 의 "영향 0" 은 런타임 자원 얘기이고 **기동 실패는
    #   공유되므로** 모듈만 끄고 챗 릴레이(/agent/)는 살린다.
    app.state.procedures_store = None
    app.state.procedures_runner = None
    app.state.routine_store = None      # 분석 루틴 — 절차 저장소의 연결을 같이 쓴다(docs/analysis-routines)
    app.state.insight_store = None      # 과제 인사이트 — 같은 연결(docs/project-insight-graph M2)
    app.state.team_store = None         # 전문가 팀 — 같은 연결(docs/expert-teams)
    try:
        from app.procedures.pat import mint as _wb_mint
        from app.procedures.runner import ProceduresRunner
        from app.procedures.store import ProceduresStore

        _wb = ProceduresStore(settings)
        _stale = _wb.close_stale()   # 프로세스와 함께 죽은 단계는 unknown 으로 마감한다
        if _stale:
            _log.warning("절차: 재기동으로 %d개 단계를 unknown 으로 마감했다", _stale)
        app.state.procedures_store = _wb
        from app.procedures.routine_store import RoutineStore

        app.state.routine_store = RoutineStore(_wb)
        from app.insights.store import InsightStore

        app.state.insight_store = InsightStore(_wb)
        from app.agent.teams import TeamStore

        app.state.team_store = TeamStore(_wb)
        app.state.procedures_runner = ProceduresRunner(
            settings=settings, store=_wb,
            mint_pat=lambda p, run, ix: _wb_mint(app.state.keystore, settings, p, run, ix),
            is_active=lambda email: (app.state.user_store.get(email) or {}).get(
                "status", "active") == "active",
        )
    except Exception as exc:  # noqa: BLE001
        app.state.procedures_error = f"{type(exc).__name__}: {exc}"
        _log.error("절차 기동 실패 — 모듈만 끄고 포털은 계속 뜬다", exc_info=True)
    # 자동 파이프라인(docs/auto-pipeline) — 원장은 절차 저장소의 연결을 같이 쓴다(꺼져 있어도 열어 규칙 편집 · 검증은 된다). 박자 작업은 켜져 있고
    # AUTO_PIPELINE_TICK_S > 0 일 때만 띄운다(engine.start). 못 열어도 포털은 뜬다.
    app.state.autopipe_store = None
    app.state.autopipe_engine = None
    if app.state.procedures_store is not None:
        try:
            from app.autopipe import engine as _ap_engine
            from app.autopipe import token as _ap_token
            from app.autopipe.store import AutoStore

            app.state.autopipe_store = AutoStore(app.state.procedures_store)
            app.state.autopipe_engine = _ap_engine.Engine(
                settings=settings, store=app.state.autopipe_store,
                mint=lambda run, step: _ap_token.mint(app.state.keystore, settings, run, step))
            _ap_engine.start(app, settings, app.state.autopipe_engine)
        except Exception:  # noqa: BLE001
            _log.error("자동 파이프라인 기동 실패 — 그 모듈만 끄고 포털은 계속 뜬다", exc_info=True)
    # 상호작용 기록(docs/interaction-data) — 켜진 박스에서만 원장을 연다(꺼지면 파일도 만들지 않는다 — 지금과 바이트까지 같다).
    # 못 열어도 포털은 뜬다 — 창구는 첫 요청에서 다시 열어 보고, /health/interactions 가 collector_dead 로 붉다.
    app.state.interaction_store = None
    app.state.interactions_task = None
    app.state.interactions_process_task = None
    if settings.interactions_enabled:
        try:
            app.state.interaction_store = interactions_routes.store_of(app, settings)
            app.state.interactions_task = interactions_collector.start(app, settings, app.state.interaction_store)
            app.state.interactions_process_task = interactions_process.start(app, settings, app.state.interaction_store)
        except Exception:  # noqa: BLE001
            _log.error("상호작용 원장 · 수집기를 열지 못했다 — 포털은 계속 뜬다(/health/interactions 가 붉다)", exc_info=True)
    # 저장소를 다 연 뒤에 — 각자 파일을 만들었다(HP-05). 연결 토큰은 UserStore 가 이미 암호문으로 바꿨다.
    _tight = _tighten_sqlite(settings)
    if _tight:
        _log.info("sqlite %d개를 0600 으로 맞췄다", len(_tight))
    # 심의 묶음 끝남 알림 — DELIB_BATCH_NOTICE_S 초마다 에이전트 서버의 끝난 묶음 창구를 묻는 백그라운드 작업(0 이면 띄우지 않는다). 요청을 막지 않는다.
    app.state.notice_poller = notice_poller.start(app, settings)
    # MCP 로 연 심의를 잡 주인의 대화로 — DELIB_CONV_SYNC_S 초마다 에이전트 서버의 대화 거리 창구를 묻는다(0 이면 띄우지 않는다, docs/request-1125 WD-03).
    app.state.delib_conv_poller = agent_mcp_delib.start(app, settings)
    # 이용 통계의 날마다 접기 — 기동 30초 뒤 한 번, 그 뒤 USAGE_FOLD_S 초마다 도는 백그라운드 작업(0 이면 띄우지 않는다). 제 연결로 쓰고 요청을 막지 않는다.
    # 띄우지 못해도 포털은 뜬다(관리자 이용 통계의 접는 칸만 채워지지 않는다).
    app.state.usage_fold = None
    try:
        app.state.usage_fold = usage_fold.start(app, settings)
    except Exception:  # noqa: BLE001
        _log.error("이용 통계 접기를 띄우지 못했다 — 포털은 계속 뜬다", exc_info=True)

    yield
    # Shutdown: close the pooled client + the audit sqlite connection.
    await notice_poller.stop(app.state.notice_poller)     # 원장을 닫기 전에 — 도는 틱이 닫힌 연결에 쓰지 않게
    await agent_mcp_delib.stop(app.state.delib_conv_poller)
    await usage_fold.stop(app.state.usage_fold)           # 도는 접기를 접는다(제 연결이라 원장 닫기와 얽히지 않는다)
    await interactions_collector.stop(getattr(app.state, "interactions_task", None))   # 원장을 닫기 전에 — 도는 주기가 닫힌 연결에 쓰지 않게
    await interactions_process.stop(getattr(app.state, "interactions_process_task", None))
    if getattr(app.state, "autopipe_engine", None) is not None:      # 절차 저장소를 닫기 전에 — 도는 박자가 닫힌 연결에 쓰지 않게
        from app.autopipe import engine as _ap_engine

        await _ap_engine.stop(app.state.autopipe_engine)
    if getattr(app.state, "interaction_store", None) is not None:
        app.state.interaction_store.close()
    await agent_panel.close_all()          # 열린 패널의 게이트웨이 MCP 세션 — 게이트웨이는 세션 유휴 만료가 없다
    await app.state.agent_client.aclose()
    await app.state.card_review_client.aclose()
    await app.state.pc_llm_client.aclose()
    app.state.agent_audit.close()
    if app.state.notice_store is not None:
        app.state.notice_store.close()
    if app.state.procedures_runner is not None:
        await app.state.procedures_runner.aclose()
    if app.state.procedures_store is not None:
        app.state.procedures_store.close()


app = FastAPI(
    title="HWAX Portal API",
    version="0.1.0",
    description="SSO broker + system catalog + mail for hwax.sec.samsung.net",
    lifespan=lifespan,
    # 기본 문서 셋은 끄고 아래에서 같은 경로에 관리자 문을 단다(_openapi_doc — 사용자 결정 2026-12-12)
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)


# API 문서(/openapi.json · /docs · /redoc)는 로그인한 관리자에게만(사용자 결정 2026-12-12 — docs/access-control/context-notes.md D-10). 포털 nginx 가 0.0.0.0 이라
# 로그인 없이 API 지도 전체(경로 · 칸 · 관리 창구)가 보였다 — 엔드포인트는 인증으로 막혀 있지만 바깥 스캐너가 dev 를 훑은 일이 있다(12-12 DynaForge 보안 긴급).
# 세션 쿠키로 판정하니(require_role → get_current_principal) 브라우저에서 포털에 로그인한 관리자는 그대로 연다. SPA 폴백보다 먼저 등록해야 이 경로가 산다.
@app.get("/openapi.json", include_in_schema=False)
def _openapi_doc(_admin: Principal = Depends(require_role(ADMIN_GROUP))) -> JSONResponse:
    return JSONResponse(app.openapi())


@app.get("/docs", include_in_schema=False)
def _swagger_doc(request: Request, _admin: Principal = Depends(require_role(ADMIN_GROUP))) -> HTMLResponse:
    root = str(request.scope.get("root_path") or "").rstrip("/")
    return get_swagger_ui_html(openapi_url=f"{root}/openapi.json", title=f"{app.title} — docs")


@app.get("/redoc", include_in_schema=False)
def _redoc_doc(request: Request, _admin: Principal = Depends(require_role(ADMIN_GROUP))) -> HTMLResponse:
    root = str(request.scope.get("root_path") or "").rstrip("/")
    return get_redoc_html(openapi_url=f"{root}/openapi.json", title=f"{app.title} — redoc")

# Same-origin in prod; dev permits the Vite origin so the SPA can call the API with cookies.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,  # required for httpOnly session cookie
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RequestValidationError)
async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    """검증 오류에서 입력 원문을 떼어 낸다.

    pydantic 은 detail[i].input 에 거부한 값을 그대로 싣는다. 큰 페이로드를 상한으로
    거부하면 그 페이로드가 통째로 응답에 실려 나가 — 거부가 렌더보다 비싸진다(실측:
    5MB 요청에 5MB 응답). 사람이 읽을 msg 와 위치만 남긴다.
    """
    slim = [{"loc": e.get("loc"), "msg": e.get("msg"), "type": e.get("type")}
            for e in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": slim})


@app.exception_handler(AuthError)
async def _auth_error_handler(_request: Request, exc: AuthError) -> JSONResponse:
    detail = {"code": exc.code, "message": exc.message} if exc.code else exc.message
    return JSONResponse(status_code=exc.status_code, content={"detail": detail})


app.include_router(routes_health.router)
app.include_router(changelog_routes.router)
app.include_router(setup_routes.router)
app.include_router(auth_session.router)
app.include_router(auth_local.router)
app.include_router(access_routes.router)
app.include_router(auth_connections.router)
app.include_router(auth_saml.router)
app.include_router(auth_jwks.router)
# 자체서명 인증서 배포 — 개인 Claude(Node)가 포털을 신뢰하려면 로그인 전에도 받아야 한다.
app.include_router(auth_tlscert.router)
app.include_router(catalog_routes.router)
app.include_router(catalog_link.router)
app.include_router(auth_launch.router)
app.include_router(auth_access_history.router)
app.include_router(auth_tool_search_review.router)
app.include_router(auth_usage.router)
app.include_router(auth_llm_status.router)
app.include_router(auth_seat_review.router)
app.include_router(auth_ste_credential.router)
app.include_router(auth_pat.router)
app.include_router(mail_routes.router)
app.include_router(mcp_routes.router)
app.include_router(agent_routes.router)
app.include_router(agent_panel.router)
app.include_router(agent_local_folder.router)
app.include_router(agent_deck.router)
app.include_router(agent_figures.router)
app.include_router(agent_risk_report.router)
app.include_router(agent_teams.router)
app.include_router(agent_mcp_delib.router)
app.include_router(agent_pc_llm.router)       # 꺼진 박스에서는 404(PC_LLM_ENABLED)
app.include_router(notice_routes.router)
app.include_router(interactions_routes.router)   # 꺼진 박스에서는 모든 창구가 404(contract §1)

# 절차 — SPA 폴백보다 위. 등록이 실패해도 포털(챗 릴레이)은 뜬다.
try:
    from app.procedures import routes as procedures_routes

    app.include_router(procedures_routes.router)
    from app.procedures import routine_routes

    app.include_router(routine_routes.router)
    from app.insights import routes as insight_routes

    app.include_router(insight_routes.router)
except Exception as exc:  # noqa: BLE001
    app.state.procedures_error = f"{type(exc).__name__}: {exc}"
    _log.error("절차 라우터 등록 실패 — 포털은 계속 뜬다", exc_info=True)
# 자동 파이프라인 창구(docs/auto-pipeline) — 절차와 따로 등록한다(이것이 실패해도 절차 · 루틴은 산다).
try:
    from app.autopipe import routes as autopipe_routes

    app.include_router(autopipe_routes.router)
    app.include_router(autopipe_routes.internal_router)
except Exception:  # noqa: BLE001
    _log.error("자동 파이프라인 라우터 등록 실패 — 포털은 계속 뜬다", exc_info=True)

# Dev-only mock SAML IdP — a real signing IdP fixture to exercise the SP path.
if settings.app_env == "dev" and settings.saml_mock_idp_enabled:
    from app.auth.routes import mock_idp

    app.include_router(mock_idp.router)

# Dev-only mock OIDC OP — a real RS256-signing OP fixture to exercise the RP path.
if settings.app_env == "dev" and settings.oidc_mock_idp_enabled:
    from app.auth.routes import oidc_mock_idp

    app.include_router(oidc_mock_idp.router)

# Dev-only fake downstream — proves the launch token verifies via JWKS + replay defense.
if settings.app_env == "dev":
    from app.auth.routes import dev_downstream

    app.include_router(dev_downstream.router)


# Single-origin deploy: serve the built SPA from the backend so the portal is one process
# at the real domain. Registered LAST so all API routes match first; unknown paths fall back
# to index.html (client-side routing).
if settings.serve_frontend:
    from pathlib import Path

    from fastapi import Request, Response
    from fastapi.responses import FileResponse, JSONResponse
    from fastapi.staticfiles import StaticFiles

    from app.config import BACKEND_DIR

    dist = Path(settings.frontend_dist)
    if not dist.is_absolute():
        dist = (BACKEND_DIR / dist).resolve()
    app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    # index.html 은 항상 재검증(no-cache) — 안 하면 브라우저가 옛 index.html(=옛 해시 번들)을
    # 계속 로드해 새 배포가 사용자에게 반영되지 않는다. 해시 번들(/assets)은 캐시해도 안전.
    _NO_CACHE = {"Cache-Control": "no-cache"}

    # 없는 **API** 경로는 SPA 로 흘리지 않는다. 그냥 두면 `/auth/오타` 가 200 + HTML 로
    # 돌아오고, 호출부는 res.ok 를 보고 성공으로 알았다가 JSON 파싱에서 엉뚱한 곳에서
    # 터진다 — "실패가 정상 응답과 똑같이 생긴" 바로 그 모양이다.
    # 접두사는 손으로 적지 않고 **등록된 라우트에서 유도**한다(라우터를 더해도 안 어긋난다).
    # SPA 경로(/login·/deliberate·/procedures·/apps·/updates·/tokens·/launch·/admin·
    # /risk·/access)와는 한 칸도 겹치지 않아 깊은 링크 새로고침은 그대로 산다.
    _API_SEGMENTS = frozenset(
        getattr(r, "path", "").split("/")[1]
        for r in app.routes
        if getattr(r, "path", "").startswith("/") and "{full_path" not in getattr(r, "path", "")
    ) - {""}

    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa_fallback(full_path: str, request: Request) -> Response:
        # API routers are registered above and match first; this catches SPA routes only.
        candidate = (dist / full_path).resolve()
        if full_path and candidate.is_file() and dist in candidate.parents:
            hdrs = _NO_CACHE if candidate.name == "index.html" else None
            return FileResponse(candidate, headers=hdrs)  # real static file (favicon, etc.)
        if full_path.split("/")[0] in _API_SEGMENTS:
            return JSONResponse({"detail": f"없는 API 경로입니다: /{full_path}"}, status_code=404)
        return FileResponse(dist / "index.html", headers=_NO_CACHE)  # SPA route → client router
