"""Application settings, loaded from environment / backend/.env.

Fields are added per build phase to keep the surface honest (Simplicity First).
Phase 0: app identity + CORS only.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.agent.panel_pat import PANEL_AUDIENCE  # 표준 라이브러리만 쓰는 작은 모듈 — config 를 읽지 않는다(순환 없음)

# backend/  (parent of the app package) — anchor .env here so it loads regardless of CWD.
BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",  # tolerate not-yet-wired env vars from .env.example
    )

    # Dev ports are deliberately uncommon (8723 / 5283) to avoid collisions on shared boxes.
    # public_base_url = the origin BROWSERS reach the portal at. In dev that is the Vite
    # proxy (5283), not the uvicorn bind port (8723) — so cookies and SAML Destination URLs
    # all live on one origin. In prod the SPA + API are same-origin (the real host).
    app_env: Literal["dev", "prod"] = "dev"
    public_base_url: str = "http://localhost:5283"
    frontend_url: str = "http://localhost:5283"

    # Single-origin deploy: let the backend serve the built SPA (dist/) so the whole portal
    # is one uvicorn process at the real domain — no separate web server / proxy needed.
    serve_frontend: bool = False
    frontend_dist: str = "../frontend/dist"

    # ── Session cookie / CSRF ────────────────────────────────────────────────
    session_secret: str = "change-me-dev-only"  # HS256 key for portal session/state tokens
    cookie_secure: bool = False                  # prod MUST be true (https)
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"

    # ── Auth provider (the go-live switch) ───────────────────────────────────
    auth_provider: Literal["mock", "saml", "oidc"] = "mock"
    mock_user_email: str = "hong.gildong@samsung.com"
    mock_user_name: str = "Hong Gil Dong"
    # ⚠ 여기 `portal-admin` 을 적어도 **관리자가 되지 않는다** — 관리자는 원장(users.groups)만 본다(10차 요청 §4). IdP 가 보낸
    #   그룹으로 관리자를 인정하던 때, 해제해도 그 사람의 세션·PAT 가 계속 관리자였다. 기본값은 그런 그룹을 보내는 IdP 를 흉내 낸다.
    #   mock 박스에서 관리자가 필요하면 그 주소를 PORTAL_ADMIN_EMAILS 에 적는다(아래).
    mock_user_groups: str = "portal-admin,mes-user"  # comma-separated

    # ── Local email accounts (SSO 지연 브리지 — 승인제 가입, subject=이메일 영구 키) ──
    local_auth_enabled: bool = True
    user_store_path: str = "data/users.sqlite"
    # 테이블이 비어 있을 때 이 명단의 이메일이 가입하면 즉시 active+portal-admin(첫 관리자).
    local_bootstrap_admins: str = "demo@example.com"
    # 언제나 관리자인 이메일(콤마) — 원장 groups 와 **매 요청** OR 한다(10차 요청 §3). 관리자가 원장 값 하나로만 유지돼, 그 값이
    # 지워지면 화면으로 되돌릴 길이 없었다(위 부트스트랩은 로컬 계정이 0개일 때 한 번뿐이고 SSO 경로에서는 읽히지 않는다).
    # 정지(status=disabled)가 이것보다 먼저다. 원장에 행이 없는 주소는 목록에 있어도 관리자가 아니다 — 로그인해 행이 생긴 뒤부터다.
    # ⚠ 주소는 **글자 그대로** 견준다(대소문자만 무시). 별칭 도메인을 같은 사람으로 보지 않는다 — 같은 로컬파트를 쓰는 다른 법인의
    #   **다른 사람**이 관리자가 된다. 주소가 둘인 사람은 둘 다 적는다.
    # ⚠ 여기 적힌 사람은 관리자 화면에서 해제할 수 없다(화면은 '고정' 으로 보인다). 빼려면 이 값을 고치고 포털을 다시 띄운다.
    portal_admin_emails: str = ""
    # 외부 서비스 연결 토큰(RA PAT 등록) — 검증에 부를 RA 주소와, 게이트웨이가
    # /internal/connections 를 읽을 때 쓸 공유 시크릿(게이트웨이 GW_TOKEN 과 같은 값).
    ra_base_url: str = "http://127.0.0.1:3000"
    gateway_shared_token: str = ""
    # ste(SmartTwinExplorer 웹) 신원 위임 — 포털에 로그인한 사람이 ste 에 따로 가입하거나
    # PAT 를 옮겨 적지 않게 한다. 포털이 서버 간으로 ste 의 /api/auth/sso 를 부르고, 받은
    # 토큰을 그 사람의 브라우저에 넘긴다(포털 DB 에는 저장하지 않는다).
    #
    # ⚠ ste_sso_secret 은 **ste 전용 값**이어야 한다. 프록시가 모든 요청에 주입하는 공용
    #    시크릿을 재사용하면, 그 헤더를 볼 수 있는 아무나 남의 이메일로 토큰을 받아낸다.
    #    빈 값이면 이 기능은 꺼진 것이다(ste 쪽도 빈 값이면 404 로 답한다).
    ste_base_url: str = "http://127.0.0.1:8088/ste"   # 포털 프로세스가 ste 백엔드에 닿는 주소
    ste_sso_secret: str = ""
    # RA 사람별 위임(ste 방식, docs/sso-delegation) — 포털이 RA 를 직접 부르는 곳(PPT 가져오기)이 같은 비밀로 그 사람
    # RA 토큰을 받는다. 빈 값이면 종전 '토큰 등록' 방식이다. ⚠ RA 전용 값 — ste·TestScope 와 같은 값으로 묶지 않는다.
    # 자동으로 만들지 않는다 — RA 쪽이 준비되기 전에 생기면 게이트웨이가 위임으로만 불러 RA 호출이 거부된다.
    ra_sso_secret: str = ""
    ra_sso_url: str = ""   # 빈 값 = ra_base_url + /api/auth/sso
    # TestScope(다른 조직 포털, 그쪽 주소로 노출) — RA 처럼 '토큰 등록' 으로 잇는다. 포털 서버가 붙여 넣은 토큰의 주인을
    # 확인할 때 부르는 API origin 이다. 빈 값이면 이 박스는 TestScope 연결을 내지 않는다(docs/sso-delegation).
    testscope_base_url: str = ""
    # TestScope 사람별 위임(ste 방식) — RA_SSO_SECRET 과 같은 두 갈래다. 값이 있으면 게이트웨이가 per_user_sso.testscope 로
    # 그 사람 토큰을 TestScope /api/auth/sso 에서 받고(등록할 것 없음), 비면 위 '토큰 등록' 그대로다. 포털은 TestScope 를 이 비밀로
    # 부르지 않는다 — **화면 갈래(testscope_mode)를 정하는 표지로만** 쓴다. ⚠ TestScope 전용 값(RA·ste 와 묶지 않는다).
    # 자동으로 만들지 않는다 — TestScope 쪽이 /api/auth/sso 를 켜기 전에 생기면 게이트웨이가 위임으로만 불러 호출이 거부된다.
    testscope_sso_secret: str = ""

    # ── Session token TTLs (HS256; downstream RS256 launch tokens land in Phase 4) ──
    jwt_issuer: str = "https://hwax.sec.samsung.net"
    jwt_session_ttl: int = 900       # access token (s)
    jwt_refresh_ttl: int = 28800     # refresh token (s) = 8h
    jwt_state_ttl: int = 300         # login-flow state token (s)

    # ── SAML SP (used when AUTH_PROVIDER=saml). Paths are relative to backend/. ──
    # GO-LIVE: only the IdP metadata file/URL + attribute map below change — no code edits.
    # ACS/SLS URLs are DERIVED from public_base_url + saml_acs_path/saml_sls_path (see properties) so dev/prod differ by
    # one env var, and entityId is a stable logical id (need not be a reachable URL).
    saml_sp_entity_id: str = "https://hwax.sec.samsung.net/sp"
    saml_sp_cert_path: str = "config/saml/sp.crt"
    saml_sp_key_path: str = "secrets/saml/sp.key"
    saml_idp_metadata_path: str = "config/saml/dev/mock_idp_metadata.xml"  # DEV: mock IdP
    saml_idp_metadata_url: str | None = None  # PROD: real Samsung AD metadata URL (overrides path)
    # 그 URL 의 TLS 를 검증한다 — 메타데이터에 **IdP 서명 인증서**가 들어 있어, 중간자가 갈아끼우면 위조 Assertion 이 통과한다
    # (5차 요청 §4, 예전엔 무조건 검증 안 함). 사내 CA 면 끄지 말고 SSL_CERT_FILE 로 그 CA 를 준다 — 끄는 것은 최후 수단이다.
    saml_idp_metadata_validate_cert: bool = True
    # Attribute mapping: which SAML assertion attribute fills which Principal field.
    # GO-LIVE: set these to the names Samsung AD actually emits.
    saml_attr_email: str = "email"
    saml_attr_name: str = "displayName"
    saml_attr_groups: str = "memberOf"
    # NameID 를 요구하는가. 운영 ADFS(2026-10-01 SSO 운영팀 실측 nameIdPresent=false)는 NameID 를 **보내지 않는다** —
    # python3-saml 은 이 값이 참이면 NameID 부재를 검증 실패로 친다(서명·시간·Audience 를 다 통과한 Assertion 이 400).
    # 끄면 식별은 Claim 으로 한다(SAML_ATTR_EMAIL). 기본은 종전대로 참(6차 요청 §2).
    saml_want_nameid: bool = True
    # AuthnRequest 에 <samlp:NameIDPolicy> 를 싣는가. 운영 ADFS 는 이 RP 에 NameID 를 발급하지 않아 형식을 요구하면 인증을 통과한 뒤
    # Requester/InvalidNameIDPolicy 로 거절한다(2026-10-02 운영 실측, 7차 요청 §1). saml_want_nameid 와 짝 — 그쪽은 '응답에 없어도 받는다',
    # 이쪽은 '요청에서 요구하지 않는다'. ⚠ NameIDFormat 값을 바꾸는 것으로는 안 된다 — python3-saml 1.16 은 login(set_nameid_policy=)
    # 플래그로만 요소를 생략한다(authn_request.py `if set_nameid_policy:`). 요구해야 하는 IdP 도 있어 기본은 참(종전 동작).
    saml_send_nameid_policy: bool = True
    # SP 메타데이터에 SingleLogoutService 를 광고하는가. 광고하면 다른 RP 가 전역 로그아웃을 개시할 때 IdP 가 /auth/saml/sls 로
    # LogoutRequest 를 보내는데 그 라우트는 GET 501 스텁(POST 405)이다 — 사용자는 전역 로그아웃했다고 믿지만 포털 세션은 남는다
    # (7차 요청 §2). SLO 를 구현하기 전까지는 끈다. url 을 비우는 것으로는 안 된다 — 빈 URL 로 그대로 광고된다. 기본 참(종전 동작).
    saml_advertise_slo: bool = True
    # 사용자 식별자(subject — JWT sub·PAT·대화·절차 소유권)를 어디서 잡나 — "email" | "nameid" | "<Claim 이름(전체 URI)>".
    # ⚠ 기본 "email" 로 **못박는다.** 종전 `nameid or email` 은 IdP 가 NameID 를 나중에 켜는 순간 식별자가 말없이 바뀌어 기존 소유가
    # 전부 끊겼다(cae00 pat 65행이 전부 이메일형, 6차 요청 §3). 다른 값은 데이터 이전 계획과 함께 **의도적으로** 바꾼다 — 그 출처가
    # Assertion 에 없으면 이메일로 몰래 바꾸지 않고 로그인을 거절한다(로그인마다 키가 바뀌면 같은 지뢰다).
    saml_subject_source: str = "email"
    # 부서(조직명) Claim — 비우면 안 받는다. 받으면 원장 `department`(표시용)를 IdP 값으로 덮는다. 권한 입력인 `affiliation`·groups·
    # grants·status 는 **절대 안 건드린다** — 모르는 소속 값은 조용히 버려져 CAEG 사용자가 기본 권한으로 떨어진다(6차 요청 §4-B-4).
    saml_attr_department: str = ""
    # 부서 **코드** Claim(DeptId) — 비우면 안 받는다. 표시용 `department` 를 덮지 않고 원장 `dept_id` 칸에만 적는다. 운영 ADFS 가
    # 주는 부서 Claim 은 코드 하나뿐이라, 그것을 위 saml_attr_department 로 받으면 사람이 직접 적은 부서명이 로그인하는 순간
    # 코드로 바뀐다(10차 요청 §7). 권한 칸은 이쪽도 안 건드린다.
    saml_attr_dept_id: str = ""
    # 사번 Claim(Sabun) — 비우면 안 받는다. 받으면 원장 `sabun` 칸에 적고, SSO 콜백이 **같은 사번의 정지된 행**이 있으면 로그인을
    # 거절한다(10차 요청 §6). 정지 검사는 이메일 행 하나만 봐서, 정지된 사람이 다른 Mail Claim 으로 들어오면 active 새 행이 생겼다.
    # ⚠ 사번이 회사(CompId)를 넘어 유일한지는 확인된 적이 없다 — 여러 회사가 한 IdP 로 들어오고 번호가 겹치면 다른 회사의 같은
    #   번호인 사람도 함께 걸린다. 그 사람은 로그인 화면에서 '정지' 를 보고, 접속 이력에 사유(sso:disabled:sabun)가 남는다.
    # ⚠ LoginId 로는 보지 않는다 — 법인을 넘어 한 사람에게만 붙는 값인지, 바뀌지 않는지 확인된 적이 없다. 틀리면 같은 아이디의
    #   **다른 사람**이 정지된다(별칭 도메인을 같은 사람으로 보지 않는 것과 같은 이유). 사번으로 안 잡히는 경우가 실측되면 그때 더한다.
    saml_attr_sabun: str = ""
    # SSO 그룹을 **보기만** 하는 Claim 이름 — 비우면 안 받는다(docs/sso-groups-view). 받으면 원장 파일의 sso_groups 표에만 적고 본인(/auth/me)과
    # 관리자 화면에 보인다. 권한 계산·쿠키·토큰에는 들어가지 않는다. ⚠ 같은 이름을 위 saml_attr_groups 에 적으면 그 순간 권한 입력이 된다.
    saml_attr_groups_view: str = ""
    # SSO 로 **처음** 생기는 행의 소속 id(access.yaml affiliations) — 비우면 종전대로 소속 없이 생긴다. Claim → 소속 표
    # (access.local.yaml 의 sso_affiliation_map)가 먼저고, 맞는 행이 없을 때만 이 값이다. 이미 있는 행은 안 건드린다(10차 요청 §2).
    # ⚠ 전권 소속(grants "*" — 지금 CAEG)을 주면 IdP 를 통과한 **사내 누구나** 전권을 받는다. 막지는 않고 기동 로그(CRITICAL)와
    #   관리자 화면 '배선 설정' 에 경고가 남는다. 표에 없는 값은 적용하지 않고 같은 자리에 알린다.
    sso_default_affiliation: str = ""
    # ACS/SLS 경로 — AD-SSO 에 등록한 Endpoint Url 과 **글자 단위로** 같아야 한다(4차 변경 요청, 2026-09-29).
    # ⚠ ADFS 는 이 값을 인증 *전에* 검증하지 않는다 — 어긋나면 인증을 통과한 뒤 일반 오류 페이지로 끝나고 SP 에는
    #   아무 요청도 오지 않는다(조용한 실패). cae00 등록값은 개발·운영 모두 `/auth/callback` 이다 → .env SAML_ACS_PATH.
    #   SAML POST 를 받는 라우트는 둘이다 — /auth/saml/acs(SAML 전용)·/auth/callback(범용). 다른 값이면 기동 경고.
    saml_acs_path: str = "/auth/saml/acs"
    saml_sls_path: str = "/auth/saml/sls"

    # ── Dev-only mock SAML IdP (a real, signing IdP fixture that exercises the SP) ──
    saml_mock_idp_enabled: bool = True
    saml_idp_cert_path: str = "config/saml/dev/idp.crt"
    saml_idp_key_path: str = "secrets/saml/idp.key"

    # ── OIDC RP (used when AUTH_PROVIDER=oidc) — portal logs users in via an OIDC IdP ──
    # GO-LIVE: set oidc_issuer (+ client id/secret) to the corp IdP — no code edits. The
    # redirect_uri to register at the IdP is DERIVED from public_base_url (see property below).
    # Leave oidc_issuer empty in dev to use the built-in mock OP (oidc_mock_idp_enabled).
    oidc_issuer: str = ""               # IdP issuer URL (its discovery base)
    oidc_discovery_url: str = ""        # override {issuer}/.well-known/openid-configuration
    oidc_client_id: str = "hwax-portal"
    oidc_client_secret: str = ""        # confidential-client secret (provision via env/secret in prod)
    oidc_scopes: str = "openid email profile groups"  # space-separated (OIDC convention)
    oidc_claim_email: str = "email"
    oidc_claim_name: str = "name"
    oidc_claim_groups: str = "groups"
    oidc_claim_subject: str = "sub"

    # ── Dev-only mock OIDC OP (a real RS256-signing OP fixture that exercises the RP) ──
    oidc_mock_idp_enabled: bool = True

    # ── Catalog ──────────────────────────────────────────────────────────────
    catalog_path: str = "config/systems.yaml"
    # 업데이트 이력 — 로그인 팝업이 읽는다. 요청마다 mtime 확인이라 고쳐도 재기동이 필요 없다.
    changelog_path: str = "config/changelog.yaml"
    # 소속·허가 정책(기능·플랫폼 표, 소속별 기본 허가) — docs/access-control. mtime 캐시라 재기동 불필요.
    access_path: str = "config/access.yaml"
    # 배선 요청·설정 목록(포털 메인에 뜬다). 고치면 재기동 없이 반영된다.
    setup_requests_path: str = "config/setup_requests.yaml"
    # Routing destinations. A simple `system-id=URL` file: set a system's URL here and that
    # tile becomes clickable (opens the URL); omit it and the tile stays "coming_soon".
    # systems.yaml holds the metadata (name/logo/description); routes.env holds the ports.
    # Per-env: point ROUTES_PATH at routes.dev.env (localhost ports) vs routes.prod.env.
    # A real env var SYS_<ID>_URL (id upper-cased, '-'→'_') overrides the file (docker/prod).
    routes_path: str = "config/routes.env"

    # ── Downstream launch tokens (RS256; downstream verifies via JWKS) ──────────
    # SEPARATE from the HS256 session: external systems must verify with a PUBLIC key,
    # so a shared secret is unacceptable. Keys auto-generate in dev if missing.
    jwt_keys_dir: str = "secrets/jwt"
    jwt_active_kid: str = "dev-1"
    jwt_launch_ttl: int = 90  # downstream launch token (s) — short to shrink replay window
    token_store_path: str = "secrets/token_store.sqlite"
    # 사람이 등록한 외부 연결 토큰의 암호 키(0600) — 없으면 처음 열 때 만든다. 비밀 묶음(backup-local secrets)이 들고, DB 묶음에는 넣지 않는다.
    # 잃으면 등록된 연결을 풀 수 없어 사람마다 다시 등록한다(docs/request-1027 HP-05 · 사용자 결정 D-5, app/auth/conn_crypt.py).
    conn_key_path: str = "secrets/conn.key"
    # 서버 대화 저장소(SQLite) — Claude(MCP) 심의·웹 챗·GLM 이어가기가 공유하는 정본.
    conv_store_path: str = "data/conversations.sqlite"
    # 서버 대화 저장소의 SQLite 잠금 대기(초). 종전에는 sqlite3 기본 5초였다 — 다른 프로세스(백업 backup-local.sh 가 이 DB 를
    # 연다)가 5초 넘게 잠그면 몇 시간 돈 심의의 발언·결정문 저장이 'database is locked' 로 끊기는데, 스트림이 이미 닫힌
    # 뒤라 화면에는 아무것도 안 뜬다. 여전히 짧고 유한하다 — 넘으면 저장하는 쪽이 경고 로그를 남긴다.
    # 저장소는 이제 WAL 이다(conv_store.py) — 읽기만 하는 백업은 저장을 막지 않고, 이 대기는 다른 연결이 **쓰는** 동안에만 걸린다.
    conv_store_busy_timeout_s: float = 30.0
    # 상호작용 기록(docs/interaction-data contract §1 · §2) — 박스 스위치. 기본 꺼짐 — 끄면 /interactions/* 가 404 이고 수집기가 돌지 않으며 화면에 메뉴가
    # 없다(지금과 바이트까지 같다). 켜는 곳은 포털 infra/.env 의 INTERACTIONS_ENABLED=1(start.sh 가 넘긴다). 원장은 이 박스 안에만 둔다 —
    # 데이터 레지스트리 클래스 interactions(sync: none)이고 백업은 backup-local portal 이다. 켜기 전에 회사 개인정보 · 보안 규정 확인은 사람 몫(PLAN §5).
    interactions_enabled: bool = False
    interactions_store_path: str = "data/interactions.sqlite"
    # 수집기 주기(초) — 게이트웨이 수집 창고 가져가기 · 대화 저장소 · 절차 원장 · 도구 검색 질의를 이 간격마다 옮긴다. 0 이면 띄우지 않는다(창구는 그대로).
    interactions_ingest_s: int = 60
    # 사건 한 줄의 글 상한(바이트, UTF-8) — 넘으면 앞부분만 두고 원래 크기 · sha256 을 남긴다(contract §2 — 1 MB).
    interactions_output_max_bytes: int = 1_048_576
    # 공유 창구(POST /interactions/share) 본문 상한(MB, contract §5 — 50 MB). 넘으면 413.
    interactions_share_max_mb: int = 50
    # 원천 risk(S7 — 리스크 앱의 끝난 심사 잡 · 종합 보고서 판, contract §10). 비밀이 비면 부르지 않고 「꺼짐」 이다(실패로 세지 않는다 — 사용자 결정
    # 11-30 지금 짓고 꺼 둔다). 비밀은 리스크 앱 secrets.env 의 HWAXRISK_INTERACTIONS_SECRET 과 같은 값(머리 X-Hwax-Interactions-Secret 으로 보낸다).
    # 주소가 비면 routes.env 의 apps(허브 Caddy) + hwax_risk — 루프백 포트에 직결하지 않는다(발표자료로 wda_base_url 과 같은 길). 허브 Caddy 길은 관문
    # (forward_auth)이 허브가 아는 토큰만 통과시키므로 허브 토큰(허브 서비스 계정의 PAT — 게이트웨이 heax_registry.token 과 같은 종류)을 Authorization 에
    # 싣는다. 셋 다 backend/.env 에 적는다(비밀 둘은 0600 파일에만).
    interactions_risk_url: str = ""
    interactions_risk_secret: str = ""
    interactions_risk_hub_token: str = ""
    # 가공층 밤 배치(M5 — docs/interaction-data IX-25). 주기(초) — 0 이면 띄우지 않는다(기본 — 끄면 가공층 표는 비어 있고 지금과 같다). 켜는 곳은
    # infra/.env(start.sh 가 값이 있을 때만 넘긴다). 창(KST 시 '시작-끝', 끝은 빼고 · 비면 늘)에서만 돈다. 가명 키(박스 비밀 — backend/.env 0600)가
    # 비면 돌지 않고 /health/interactions 가 process_no_key 로 붉다(키 없이 이메일을 해시하면 사전 대입으로 풀린다).
    interactions_process_s: int = 0
    interactions_process_hours: str = "0-7"
    interactions_pseudo_key: str = ""
    # 요지 · 주제 · 의도 — OpenAI 호환 /v1 주소(GLM). 비면 그 칸을 채우지 않는다(규칙 칸 · 가림 · 가명은 돈다). 심의 · 띵킹 · 카드 대조가 없는
    # 때만 부르고(에이전트 서버 /health · 이 포털의 도는 챗 턴), 동시 수는 손잡이(1 ~ 8). 키는 backend/.env(0600)에만.
    interactions_llm_url: str = ""
    interactions_llm_model: str = ""
    interactions_llm_key: str = ""
    interactions_llm_concurrency: int = 2
    # 지식 후보를 AIDataHub 로 보내기(M6 — IX-27). 키가 비면 승인해도 보내지 않는다(승인 — 보낼 곳 없음). 주소가 비면 embed_base_url(같은
    # AIDataHub). 기록 머리(data_type · team · group · doc_type · status …)는 JSON 으로 덮는다 — 무엇으로 넣을지는 사람 결정(context-notes IX-27).
    interactions_aidh_api_key: str = ""
    interactions_aidh_url: str = ""
    interactions_aidh_record: dict = {}
    # 용량(M7 — IX-28) — 원장이 사는 디스크의 남은 자리가 이 GB 보다 작으면 /health/interactions 가 disk_low 로 붉다. 0 이면 보지 않는다.
    interactions_disk_min_free_gb: int = 10

    # 절차(업무 절차 인벤토리) — 챗과 자원을 공유하지 않는 격리 모듈(docs/procedures/PLAN.md §3).
    # 동시 실행 상한 2 — 심의 DELIB_JOB_MAX_RUNNING · HWAXRisk risk_concurrency 의 **코드 기본값**과 같을 뿐 따로 간다. 박스가 심의를
    # 6 으로 올려도 따라 올리지 않는다 — 심의 한도는 LLM 큐 보호선이고, 절차는 단계마다 도구 백엔드(대개 일꾼 하나)를 부른다.
    # 올리려면 PROCEDURES_CONCURRENCY(docs/request-1027 HP-45).
    # gate: human 에서 기다리는 실행은 슬롯을 쥐지 않는다.
    procedures_store_path: str = "data/procedures.sqlite"
    procedures_concurrency: int = 2
    procedures_max_steps: int = 30
    # 자동 파이프라인(docs/auto-pipeline portal-api §1 · §4) — 박스 스위치. 기본 꺼짐 — 끄면 엔진이 돌지 않고 /autopipe-api 는 읽기 · 규칙 편집 · 검증만
    # 된다. 원장은 절차 저장소 파일의 표(새 경로 설정 없음). 켜는 곳은 포털 infra/.env(start.sh 가 넘긴다).
    auto_pipeline_enabled: bool = False
    # 박자 간격(초) — 0 이면 박자 작업을 띄우지 않는다(켜져 있어도 POST /autopipe-api/tick 으로만 돈다 — 시험 격리가 0 으로 돌린다).
    auto_pipeline_tick_s: int = 60
    # 박스 전체에서 동시에 앱 쪽에 떠 있을 수 있는 해석 제출 수(규칙 limits 와 따로 — 둘 다 건다).
    auto_pipeline_max_concurrent: int = 2
    # 야간 창(KST 시각 '시작-끝', 끝은 포함하지 않는다) — 규칙 limits.night_only 의 단계만 이 창에서 낸다. 꼴이 틀리면 그 단계는 내지 않는다.
    auto_pipeline_night: str = "20-07"
    # 앱 쪽에서 도는 단계의 auto_status 를 묻는 간격(초).
    auto_pipeline_poll_s: int = 120
    # 늘 물을 원천 앱(게이트웨이 백엔드 키, 쉼표) — 켜진 규칙의 trigger.ready_when 머리는 따로 적지 않아도 묻는다.
    auto_pipeline_sources: str = ""
    # 개정 따라가기(HB-RL2 — docs/cad-revision-loop hb-rl2-design · RL-D22) — off(기본) | shadow | click | auto. W1 — StepForge
    # 개정에 묶인 DynaForge 세션의 덱을 그 개정에 미리 등록한다(shadow 는 「등록했을 것」 만 원장에 · click 은 화면에서 누른 줄만 · auto 는 저절로). 전사 공개
    # 세션만 등록한다(사용자 결정 12-23 · RL-D37). 게이트웨이 service_tools.local.json 의 jobs.auto-pipeline.tools 에
    # `_gateway:dynaforge_deck_to_step_forge` 가 있어야 한다. W2 — 그다음 개정의 이월 계획이 서면 앞 세션에서 새 세션을 짓는다(RL-D38 — 허용 목록에
    # `_gateway:step_forge_carryover_to_dynaforge` · DynaForge `session_lineage` · StepForge `auto_changes`). 박자 안에서 도니 AUTO_PIPELINE_ENABLED 도 켜져 있어야 한다. 모르는 값은 off.
    auto_pipeline_revision_follow: str = "off"
    # Auto-generate the JWT keypair if absent. dev always does; set true to allow it in a
    # single-instance prod/mock-demo deploy too. Real multi-instance prod provisions keys.
    jwt_autogen_keys: bool = False

    # ── Portal PAT (long-lived, scope="api" RS256 JWT; the REST API gateway verifies via JWKS) ──
    # SAME keystore/JWKS as launch tokens — a PAT is just longer-lived, multi-audience, scope="api".
    # Revocation = token_store jti denylist, published at /auth/pat/revoked.json for the gateway.
    pat_ttl_days: int = 90            # default PAT lifetime (days)
    pat_max_ttl_days: int = 365       # cap on a requested ttl
    # 무기한 PAT(ttl_days=0)의 실제 만료. 진짜로 exp 를 빼면 검증기가 거부한다
    # (pat_verify 가 exp 를 필수로 요구한다) — 사실상 무기한이 되는 지평을 둔다.
    # ⚠ 무기한 토큰은 폐기(jti 차단)가 유일한 통제 수단이다. 발급은 명시적 선택이어야 한다.
    pat_never_ttl_days: int = 36500   # 100년
    # comma-separated allowlist. "mcp-gateway" = the AI surface (LLM chat + MCP tools): a PAT with
    # this audience can drive /agent/chat AND connect a personal Claude to the MCP gateway.
    # ⚠ 이 값은 **허용목록이 아니라 기본값**이다(pat.py:94 `body.audiences or …`). 요청이 청중을
    # 주면 그대로 실린다. 그래서 여기 늘리는 일의 뜻은 "아무 말 없이 발급하면 이만큼 덮는다" 다 —
    # 발급 화면은 청중을 **보내지 않아** 이 목록을 그대로 받는다(토큰 하나로 하위 사이트 공용).
    # 게이트웨이 REST 다리의 사이트 키와 같아야 한다(rest.<site> / portal.audience_ok).
    # heax-hub — HEAXHub 게이트(/apps/*)가 이 RS256 토큰을 받는다(포털 PAT 를 그 이메일의 허브 사용자로 잇고 허브 권한 can_view_app 만 본다,
    # followups-1017 결정 ⑦). 포털 쪽 첫 쓰임은 발표자료로(docs/wda-deck — wda_hub_audience)다. 그 사람 이름의 10분짜리 PAT 를 서버에서 찍어
    # 허브 Caddy 경유로 WebDesignAgents 를 부른다. 종전 주석('소비처가 없다 · 허브가 이 토큰을 안 본다')은 허브가 포털 PAT 를 받기 전의 말이다.
    # simflow — 게이트웨이가 위임(per_user_sso simflow)이 있으면 REST 다리 사이트로 연다(HWAXMcpGateway HG-04, docs/request-1027 HP-15).
    pat_default_audiences: str = ("mx-white-paper,heax-hub,ai-data-hub,signalforge,"
                                 "ste,dyna-forge,step-forge,simflow,mcp-gateway")
    pat_chat_audience: str = "mcp-gateway"   # audience a PAT must carry to use the chat / MCP surface
    # 사내 프록시 — 토큰 화면이 만드는 Windows 설치 배치가 npm 레지스트리 직결이 실패할 때 시도하는 주소(PAT 발급 응답의 fallback_proxy).
    # 공개 리포에 실제 주소를 두지 않는다(사용자 결정 11-24) — 박스의 infra/.env 의 HWAX_FALLBACK_PROXY 를 start.sh 가 넘긴다.
    # 비면 배치는 프록시로 다시 시도하지 않고 직결만 본다(그렇다고 한 줄 남긴다).
    hwax_fallback_proxy: str = ""
    # 포털이 챗·심의 요청마다 찍어 에이전트 서버에 넘기는 사용자 PAT 의 수명(초) — exp = 30분 창의 시작 + 이 값이라
    # 시작 시점에 남는 수명은 최소 (이 값 − 1800)이다. 에이전트 서버는 시작할 때 받은 토큰을 그 실행 **끝까지** 쓴다
    # (좌석 조회, 마지막 Report Archive 저장). 종전 60분은 이 경로에서 가장 짧은 한도였다 — 30~60분을 넘긴 심의가
    # 좌석 조회를 잃고 보고서 저장에 실패했는데 사유는 어디에도 안 나왔다. 자격은 누적 시간 한도라 허용하는 가장 긴
    # 실행(리스크 패널 벽시계 43200초 + RA 저장 660초)보다 길어야 한다 — 줄이더라도 46800(13시간) 밑으로는 내리지 않는다.
    # 토큰은 에이전트 서버 메모리에만 있고 scope 가 chat 이며, 창마다 jti 가 정해져 있어 폐기 목록으로 막을 수 있다.
    # ⚠ 0 은 '끔'(만료 없음)이 **아니다** — 1800(발급 창) 이하는 쓰지 않고 이 기본값으로 읽는다(아래 chat_pat_ttl_s()).
    #   46800 밑이면 쓰기는 하되 기동 때 알린다(startup_warnings 의 chat_pat_ttl).
    chat_pat_ttl_s: int = 86400              # 24시간

    # ── MCP chat (Phase 1: agent proxy + MCP registry; echo mode needs no remote) ──
    # The portal is a thin proxy + auth gate: real LLM/LangGraph/MCP fan-out lives in the
    # remote Agent Server (URL below). dev/prod swap the URL via routes.env (vLLM split).
    agent_server_url: str = "http://127.0.0.1:9009"  # Agent Server (SSE /chat); 9000 is MinIO here
    # 과제 인사이트(docs/project-insight-graph contracts §5) — 끝난 MCP 심의 잡의 카드를 에이전트 서버의 공유 비밀 창구(GET /insights/cards)에서
    # 당겨 들이는 간격(초). 인사이트 읽기 창구가 불릴 때 이만큼 지났으면 한 번 당긴다(PG-9 — 엔진이 밀지 않는다). 0 은 끔(웹 · 워크플로 카드만 든다).
    insight_sync_s: int = 60
    # 과제 인사이트의 RA 투영(docs/project-insight-graph M5 · 사용자 결정 11-21 L21-6 ③) — 주인이 화면에서 누르면 조직에 연 확인 카드의 RA 보고서에
    # SP 과제 객체(code = SP 키)를 그 사람의 RA 연결로 태그로 단다(app/insights/ra_project). 기본 꺼짐 — 끄면 창구가 없는 것과 같고(404) 화면 ·
    # 읽기 답이 바이트까지 같다. 켜는 조건은 cae00 RA 의 SP 받기가 과제를 싣고 있을 때다(docs/project-insight-graph/server-setup.md).
    insight_ra_project: bool = False
    # 심의 묶음 끝남 알림(docs/request-1117 contracts §7 · 사용자 결정 R-12 ②) — 포털 백그라운드 작업이 이 간격(초)마다 에이전트 서버의 공유 비밀 창구
    # (POST /deliberate/batch/finished)를 물어 끝난 묶음마다 주인에게 포털 알림 한 줄을 남긴다(app/notices). 0 은 끔(창구를 부르지 않고 알림도 새로 안 생긴다 —
    # 이미 쌓인 알림은 그대로 보인다). 비밀은 위 gateway_shared_token 을 그대로 쓴다 — 비면 부르지 않고 경고만 남긴다.
    delib_batch_notice_s: int = 60
    # MCP 로 연 심의를 잡 주인의 포털 대화로(docs/request-1125 WD-03 — app/agent/mcp_delib.py) — 이 간격(초)마다 에이전트 서버의 공유 비밀 창구
    # (GET /delib/conversations)를 물어 끝난 엔진 잡을 주인의 대화(kind deliberation · source mcp)에 쓴다. 같은 뿌리 잡(이어하기 사슬)은 한 대화에
    # 붙는다. 0 은 끔(창구를 부르지 않고 대화도 새로 안 생긴다 — 이미 들인 대화는 그대로). 비밀은 위 gateway_shared_token 그대로다.
    delib_conv_sync_s: int = 60
    # 챗 파일 업로드 — 물성 DB 는 정본이라 아무나 못 쓰게 그룹으로 게이트한다(2층: 프론트
    # 숨김 + 백엔드 재검증). 콤마 구분. portal-admin 은 항상 포함, 물성 담당 그룹을 사내
    # AD 그룹명으로 추가하면 된다. 빈 값이면 아무도 업로드 못 한다(안전 기본).
    upload_allowed_groups: str = "portal-admin"
    # 목적지별 그룹 — 업로드가 물성 하나로 고정돼 있던 것을 여러 목적지로 연다. 목적지마다
    # 파급이 달라 그룹도 따로 둔다(물성 DB 오염 ≠ CAD 과제 생성). 빈 값이면 그 목적지는
    # 아무도 못 쓴다(안전 기본 — upload_allowed_groups 와 같은 규칙).
    # ⚠ upload_allowed_groups 는 material 목적지의 별칭으로 남는다(하위호환, 기존 배포 무변경).
    upload_groups_step: str = "portal-admin"          # StepForge — CAD 반입·파트 추출
    # 업로드 스테이징 루트 — 사용자별 하위폴더. TTL 지난 것과 확정된 것은 정리한다.
    upload_staging_dir: str = "/var/upload-staging"   # 컨테이너 바인드(start.sh). UPLOAD_STAGING_DIR 로 오버라이드
    # 같은 스테이징의 **호스트** 경로. StepForge 등 다른 컨테이너에 파일을 넘길 때 필요하다 —
    # MCP upload_step 은 "서버가 읽을 수 있는 절대경로"를 받는데, 포탈이 보는 컨테이너 경로
    # (/var/upload-staging)를 그대로 주면 상대는 못 읽는다. apptainer 가 $HOME 을 자동 마운트하므로
    # 호스트 경로는 양쪽에서 같게 보인다(2026-09-01 heax_app_step_forge 인스턴스에서 실측 확인).
    # 빈 값이면 변환하지 않고 컨테이너 경로를 그대로 쓴다(로컬 개발·비컨테이너 실행).
    upload_staging_host_dir: str = ""                 # 예: /home/koopark/.hwax/upload-staging
    upload_staging_ttl_hours: int = 6
    # 'AI 데이터 허브 — 지식카드로 변환' 이 AIDH inbox 에 둔 사본을 지우는 시간 — 변환 뒤 모델이 그 이름으로 convert_file 을 다시 부를 수
    # 있게 바로 지우지 않고, 포털이 넣은 것(장부)만 이만큼 지나면 지운다(docs/request-1027 HP-29 — 10-22 의 26.6 MB 가 그대로 남아 있었다).
    aidh_inbox_ttl_hours: int = 24
    # DocForge 정밀 변환(docs/doc-to-ra DF-D17) — 패키지를 읽을 DocForge 데이터 루트의 **호스트** 경로(apptainer 가 $HOME 을 붙여 컨테이너에서도
    # 같게 보인다). 비면 형제 리포 ../HEAXHub/var/app_data/doc_forge(비컨테이너 실행) — start.sh 가 호스트 경로로 넘긴다.
    docforge_package_root: str = ""
    docforge_ra_file_max_mb: int = 25                 # RA upload_max_bytes 기본(25MB) — 넘는 리소스는 올리지 않고 알린다
    # 'Report Archive 로' 보내기(RA /api/imports/pptx)의 크기 미리 막기(MB) — 값이 있으면 넘는 파일은 RA 를 부르지 않고 413 과 사유를 돌려주고, 목적지
    # 목록에 실어 화면이 미리 막는다(docs/request-1027 HP-02). 기본 0 = 상한 없음(사용자 결정 12-01 — docs/local-workspace LW-13, 종전 25). RA 가 스스로
    # 거는 상한은 그쪽 설정이라 그대로다 — 넘으면 RA 의 거절이 화면에 그대로 간다. 박스가 미리 막고 싶으면 RA_IMPORT_MAX_MB 에 적는다.
    ra_import_max_mb: int = 0
    # SimFlow 업로드 목적지(docs/request-1027 HP-15) — 받을 확장자(쉼표, 점 없이)와 크기 미리 막기(MB — 값이 있으면 넘는 파일은 SimFlow 를 부르지 않고
    # 413). 기본 0 = 상한 없음(사용자 결정 12-01 — LW-13, 종전 500). SimFlow 쪽 상한은 그쪽 설정이다. 확장자는 요청서의 예(.x_t) — 박스에서 바꾼다.
    # DRM 문서는 SimFlow 가 drm_pending → ready 로 푼다 — 그동안 이만큼(초) 기다린다(0 = 기다리지 않음).
    simflow_upload_exts: str = "x_t"
    simflow_upload_max_mb: int = 0
    simflow_ready_wait_s: int = 120
    # 정밀 변환 잡 기록(맡긴 사람)을 두는 날 수 — DocForge 잡 보존 기한(기본 7일)과 같게. 스테이징 청소(6시간)에서 빠지고, 그 안에는 창을 닫아
    # 넣지 못한 잡을 입력창 위 '끝나지 않은 정밀 변환' 에서 다시 열어 넣는다(DocForge E15).
    docforge_job_days: int = 7
    # DocForge 에 넘기는 옵션 셋 — 길(이 대화에서 분석 · 정밀 변환)마다 박스에서 끄고 켠다(docs/request-1125 IR-08). 챗 모델이 바쁜 날 운영 쪽이
    # 재배포 없이 infra/.env 한 줄 + 포털 재기동으로 대화 분석의 판독을 끈다. vlm = 그림 판독(IR-01) · snapshot_page = 쪽 그림(IR-02 — DocForge 가
    # 판독할 쪽 그림을 스스로도 그리고, 겹치면 한 번만 그린다 R25-9) · llm = 그림 바로 아래 글이 설명인가 같은 판단(IR-07 — JSON 스키마 · 캐시).
    # 정밀 변환의 판독은 화면 칸(vlm)과 이 값이 둘 다 켜졌을 때만 켠다.
    docforge_chat_vlm: bool = True
    docforge_chat_snapshot_page: bool = True
    docforge_chat_llm: bool = True
    docforge_precise_vlm: bool = True
    docforge_precise_snapshot_page: bool = True
    docforge_precise_llm: bool = True
    # 발표자료로(docs/wda-deck) — 포털이 만든 RA 보고서를 그 사람 명의로 읽어 WebDesignAgents 로 PPT · PDF. 박스 스위치는 기본 꺼짐 — WDA 의 주인 기능
    # (요청 W-1 ~ W-6)이 배치된 박스에서 사람이 켠다. 켜도 WDA /api/health 의 features 에 owner 가 있어야 단추가 보인다(사용자 결정 11-01 U-1).
    wda_deck_enabled: bool = False
    wda_base_url: str = ""                  # 빈 값 = routes.env 의 apps(허브 Caddy) + web_design_agents — 루프백 포트에 직결하지 않는다
    wda_hub_audience: str = "heax-hub"      # 허브 게이트(HEAXHub PORTAL_AUDIENCE)가 받는 포털 PAT 청중
    wda_hub_pat_ttl_s: int = 600            # 그 사람 이름으로 찍는 짧은 PAT 의 수명 — 저장하지 않는다
    wda_deck_job_days: int = 7              # 잡 기록을 두는 날 수(스테이징 청소에서 빠진다)
    wda_deck_report_max_mb: int = 16        # 넘는 RA 보고서는 WDA 를 부르지 않는다(요청 W-7)
    wda_deck_inflight_max: int = 2          # 사람당 동시 잡
    wda_deck_inflight_box_max: int = 4      # 박스 전체 동시 잡 — WDA 에 동시 상한이 없다(11-01 답, 요청 W-14)
    # '늦음' 문턱(초) — WDA 실측 5.5초(11-01). 넘으면 화면이 '오래 걸린다' 만 말한다. 끝내 give_up 이 지나면 포털이 실패로 닫는다 — WDA 는 재기동에
    # 끊긴 실행을 running 으로 남긴다(요청 W-12 전).
    wda_deck_late_prepare_s: int = 300
    wda_deck_late_render_s: int = 900
    wda_deck_late_video_s: int = 3600
    wda_deck_give_up_s: int = 21600
    # LLM/GPU 현황 수집기(infra/llm-status — docs/ops-dashboard) — 관리자 화면 '관리 › LLM · GPU 현황' 이 이 주소의 /snapshot · /series 를 대신 묻는다.
    # 비면 꺼진 것이다(화면은 503 '수집기가 꺼져 있다'). start.sh 가 infra/.env 에 LLM_STATUS 가 있을 때만 http://127.0.0.1:<LLM_STATUS_PORT> 를 넘긴다.
    llm_status_url: str = ""
    mcp_gateway_url: str = "http://127.0.0.1:9110"    # MCP Gateway (HWAXMcpGateway; aggregates the 3 MCPs). :9100 was node_exporter.
    mcp_servers_path: str = "config/mcp_servers.yaml"  # MCP registry (PR-managed; admin reload)
    agent_token_audience: str = "agent-server"         # aud for the RS256 handoff token
    agent_request_timeout: float = 30.0                # per-call timeout to remote services (s)
    # 에이전트 서버 SSE(챗·심의 릴레이, docx 정리본)의 **침묵** 한도(초) — 바이트 사이 간격이지 전체 시간이 아니다. 0 = 끔.
    # 종전에는 무제한이라 멈춘 에이전트 서버를 로그 한 줄 없이 영영 기다리며 동시 실행 퍼밋 하나를 쥐었다.
    # 엔진이 15초마다 ping 을 내므로(DELIB_HEARTBEAT_S) 살아 있는 심의에서는 걸리지 않는 마지막 그물이다. 크게 잡은 이유 —
    # heartbeat 없는 옛 엔진이 섞여 돌아도 요청 상한 호출 1회(2×14400+8초)를 넘어야 하고, 리스크 패널 벽시계(43200초)보다
    # 커야 벽시계가 먼저 구체적인 문구로 걸린다. 침묵 한도 셋 중 가장 안쪽이라 nginx /agent/(NGINX_AGENT_READ_TIMEOUT 50400s)
    # 와 리스크 앱(HWAXRISK_ENGINE_READ_TIMEOUT_S 54000)보다 **작아야** 한다 — 뒤집히면 바깥이 사유 없이 먼저 끊는다.
    agent_stream_idle_timeout_s: float = 46800.0       # 13시간
    # 챗(심의가 아닌 턴 — 일반 챗 · 띵킹 · 도우미)의 침묵 한도(초), 0 = 끔. 위 값은 심의 몫이다(docs/request-1029 P-1 ④ · 결정 D-5).
    # 에이전트 서버가 챗 스트림에도 15초마다 ping 을 낸다(HWAXAgentServer 670778f) — 이보다 오래 조용하면 에이전트 서버가 멈춘 것이고,
    # 그동안 퍼밋 하나 · 브라우저 하나가 붙들렸다(10-29 OT-07 화면 25분). ping 없는 옛 에이전트 서버와 섞이면 생각 · 비스트리밍 호출이 긴
    # 답이 끊기므로 두 리포를 같이 올린다.
    agent_chat_idle_timeout_s: float = 900.0
    # 에이전트 서버의 **비스트리밍** 응답(심의 전 도우미 — 좌석 발굴·화두 제안·되묻기·VOC 미리보기 — 와 전문가 카탈로그)을
    # 기다리는 한도(초). 0 = 끔. 종전에는 위 SSE 클라이언트를 같이 써서 무제한이었고, 브리프의 스피너가 nginx 절단(1시간)까지
    # 돌았다. 도는 22석 패널 뒤에 줄 선 도우미는 몇 분이 정당하게 걸리므로 넉넉히 잡되, 도우미가 브리프를 붙들지는 않게 한다.
    # 만료는 실패가 아니라 **기본값으로 진행**이다(첫 발화가 화두, 좌석은 심의가 자동 발굴) — 응답의 error 가 agent_timeout 이다.
    agent_unary_timeout_s: float = 600.0
    max_concurrent_chats: int = 64                     # SSE connections hold a worker → cap + 429
    # ── 포털 챗의 MCP Apps 패널(docs/request-1027 HA-20 · HP-42 · 사용자 결정 10-31 B-1 ~ B-7 전부 (가)) ──
    # 박스 손잡이 — 기본 켬(사용자 결정 11-05 — 다른 플랫폼이 iframe 으로 보낸 화면을 챗에 띄운다, docs/chat-embeds CE-1). 끄면(MCP_APPS_HOST=0)
    # /agent/panel/* 가 404 이고 챗 중계가 ui_host 를 싣지 않는다(에이전트 서버는 HA-05 그대로). 켜도 권한 feat:panels 가 있는 사람만 쓴다
    # (access.yaml). 크기 기본값은 SimFlow 의 답(설계 C1 Q-S6 · Q-S7) 전 값이다.
    mcp_apps_host: bool = True
    panel_pat_audience: str = PANEL_AUDIENCE           # 패널 PAT 의 청중 — 게이트웨이 portal.panel_audience 와 같아야 한다(두 리포 계약 시험)
    panel_html_max_bytes: int = 2 * 1024 * 1024        # 패널 HTML(resources/read) 상한 — 넘으면 열지 않는다
    panel_call_max_bytes: int = 4 * 1024 * 1024        # 패널 tools/call 한 번의 인자 상한 — 넘으면 413(파일 올리기 HP-15 로 안내)
    panel_session_max_mb: int = 32                     # 패널 세션 하나가 보내는 인자 누적 상한(MB)
    panel_idle_s: int = 1800                           # 패널 세션 유휴 한도(초)
    panel_max_s: int = 14400                           # 패널 세션 최대 수명(초) — 그동안 패널 PAT(15분)은 포털이 다시 찍는다
    panel_mcp_idle_s: int = 600                        # 패널이 쥔 게이트웨이 MCP 세션의 유휴 한도(초) — 넘으면 닫고 다음 호출이 다시 연다
    # 패널 CSP 에 넣을 수 있는 바깥 출처(쉼표, scheme://host[:port]) — 리소스 _meta.ui.csp 가 청한 것과의 교집합만 들어간다. 비면(기본) 패널은
    # 바깥에 닿지 못한다(connect · img · font 모두 'none' 또는 data: 만).
    panel_allowed_origins: str = ""
    # 패널의 ui/open-link 가 열 수 있는 출처(쉼표) — 그 앱 플랫폼의 포털 타일 주소에 더한다. 나머지는 화면이 거절한다.
    panel_link_origins: str = ""
    # 웹 챗 「내 PC 폴더」(docs/local-workspace §2 · LW-8) — 박스 스위치, 기본 켬(폴더를 연 사람만 쓰고 부하는 보통 챗 턴과 같다). 끄면(LOCAL_FOLDER_ENABLED=0)
    # 챗 중계가 local_folder 칸을 버리고 결과 창구(/agent/local/result)가 404 다. 켜도 권한 feat:local-folder · 세션 쿠키 요청일 때만 옮긴다.
    local_folder_enabled: bool = True
    # 카드 대조 중계(/agent/card-review/run, 리스크 심사 재설계 M2)의 동시 수. 챗과 따로 센다 — 전용 세마포어(넘으면 429 engine_busy,
    # 30초 뒤 같은 호출)와 전용 연결 풀(이 값 + 4, limits·pack·plan 몫)이다. 챗 풀(위 64)을 같이 쓰면 챗이 차면 카드 대조가 연결을
    # 못 얻고, 카드 대조 수천 건이 챗을 막는다(P-14). 줄을 세우는 곳은 엔진 관문(CARD_REVIEW_CONCURRENCY 4) 하나이고, 리스크 앱
    # 검토 워커(HWAXRISK_REVIEW_CONCURRENCY 4)보다 넉넉히 둔다(docs/risk-review-redesign/M2.md 4.5).
    card_review_max_streams: int = 12
    # PC 에이전트 GLM 길(docs/local-workspace PLAN §3 · LW-8) — 박스 스위치. 기본 꺼짐 — 끄면 /agent/pc-llm/* 가 404 이고 토큰 화면에 실행기 칸이 없다.
    # PC 의 Claude Code 가 요청마다 긴 시스템 프롬프트 · 도구 정의를 보내 공용 GLM 에 심의 못지않은 부하를 준다 — 켜는 것은 운영자다(infra/.env 의
    # PC_LLM_ENABLED=1 — start.sh 가 넘긴다). 켜도 권한 feat:pc-llm(grant_only — 사람마다)이 있는 사람만 쓴다. 한도는 에이전트 서버(PC_LLM_*)가 건다.
    pc_llm_enabled: bool = False
    agent_audit_log_path: str = "secrets/agent_audit.sqlite"  # who/when/which tool (Phase 1)
    # 정문 nginx 접근 로그(회전본은 같은 이름 뒤에 붙는다) — 관리자 접속 이력이 계정별 요청을 찾는다(docs/access-history).
    # 컨테이너에서는 리포가 /workspace 라 backend 기준 상대경로로 닿는다.
    nginx_access_log_path: str = "../infra/data/nginx-access.log"
    # 관리자 이용 통계(/admin/usage, docs/ops-dashboard M1)가 모든 칸에서 뺄 계정 — 시험 · 서비스 계정을 쉼표로(대소문자 무시). 비면(기본) 아무도
    # 빼지 않는다. 이메일과 주체(subject)로 견준다 — 이 포털은 로컬 · SSO 모두 주체가 이메일이다. 화면이 뺀 계정을 그대로 보인다.
    usage_exclude_accounts: str = ""
    # 이용 통계의 날마다 접기(docs/ops-dashboard M2 — app/usage_fold.py) — 포털 백그라운드 작업이 이 간격(초)마다 포털 원장 · 정문 로그 · 게이트웨이 ·
    # 에이전트 서버의 공유 비밀 창구(POST /usage-rollup)를 KST 날로 접어 감사 원장 파일 안의 표(usage_daily · usage_actor_daily)에 둔다. 오늘은 돌 때마다,
    # 끝난 날은 사흘 동안 날마다 한 번 다시 접고 닫는다. 0 은 끔(접어 둔 표는 그대로 읽히고 새 날이 채워지지 않는다). 비밀은 gateway_shared_token 이다 —
    # 비면 그 두 원천만 못 접고 까닭이 화면에 뜬다. 접기가 실패해도 포털 기동 · 요청은 그대로다.
    usage_fold_s: int = 3600
    # 대화 의미검색용 임베더. AIDataHub 가 이미 같은 모델을 /api/embed 로 서비스한다 —
    # 두 벌을 두면 임베딩 공간이 갈라져 코사인이 의미를 잃는다. 그래서 새로 안 띄우고 빌린다.
    embed_base_url: str = "http://127.0.0.1:8001"

    # ── Mail (automated send from hwax@samsung.com) ────────────────────────────
    mail_backend: Literal["console", "smtp", "graph"] = "console"  # dev default = console
    mail_from: str = "hwax@samsung.com"
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_starttls: bool = True
    graph_tenant_id: str | None = None
    graph_client_id: str | None = None
    graph_client_secret: str | None = None

    # Derived SAML URLs — single source of truth = public_base_url.
    @field_validator("saml_acs_path", "saml_sls_path")
    @classmethod
    def _saml_path(cls, v: str) -> str:
        # 호스트는 PUBLIC_BASE_URL 이 정한다 — '/' 없이 쓰면 'https://hostauth/callback' 같은 주소가 조용히 나간다.
        # 기동을 거부하므로 사람이 무엇을 고칠지 바로 알게 경우를 가른다(한 문장으로 뭉치면 CRLF 줄끝이 "'/' 로 시작하라"
        # 로 보여 헷갈렸다 — cae00 2026-09-29).
        if "://" in v:
            raise ValueError(f"주소 전체가 아니라 경로만 쓴다(앞부분은 PUBLIC_BASE_URL) — 예: /auth/callback. 받은 값 {v!r}")
        if any(c.isspace() for c in v):
            raise ValueError(f"공백이나 줄끝 문자(윈도우에서 편집한 \\r 등)가 섞였다 — .env 의 이 줄을 다시 쓸 것. 받은 값 {v!r}")
        if not v.startswith("/"):
            raise ValueError(f"'/' 로 시작하는 경로여야 한다 — 예: /auth/callback. 받은 값 {v!r}")
        return v

    @property
    def saml_acs_url(self) -> str:
        return f"{self.public_base_url}{self.saml_acs_path}"

    @property
    def saml_sls_url(self) -> str:
        return f"{self.public_base_url}{self.saml_sls_path}"

    @property
    def saml_mock_idp_entity_id(self) -> str:
        return f"{self.public_base_url}/auth/mock-idp"

    @property
    def saml_mock_idp_sso_url(self) -> str:
        return f"{self.public_base_url}/auth/mock-idp/sso"

    # Derived OIDC URLs — single source of truth = public_base_url.
    @property
    def oidc_redirect_uri(self) -> str:
        # Register THIS at the IdP. The generic /auth/callback handles the OIDC code+state.
        return f"{self.public_base_url}/auth/callback"

    @property
    def oidc_mock_issuer(self) -> str:
        return f"{self.public_base_url}/auth/oidc-mock"

    @property
    def oidc_discovery(self) -> str:
        """Where the RP fetches the IdP's OpenID configuration (explicit > issuer > dev mock)."""
        if self.oidc_discovery_url:
            return self.oidc_discovery_url
        if self.oidc_issuer:
            return f"{self.oidc_issuer.rstrip('/')}/.well-known/openid-configuration"
        return f"{self.oidc_mock_issuer}/.well-known/openid-configuration"

    def resolve(self, rel: str) -> str:
        """Resolve a backend-relative config/secret path to an absolute path."""
        from pathlib import Path

        p = Path(rel)
        return str(p if p.is_absolute() else BACKEND_DIR / p)

    @property
    def cors_origins(self) -> list[str]:
        # Same-origin in prod (SPA served behind the portal host); dev allows the Vite origin.
        return [self.frontend_url]

    @property
    def mock_user_group_list(self) -> list[str]:
        return [g.strip() for g in self.mock_user_groups.split(",") if g.strip()]

    @property
    def simflow_upload_ext_set(self) -> set[str]:
        return {e.strip().lower().lstrip(".") for e in self.simflow_upload_exts.split(",") if e.strip()}

    @property
    def upload_allowed_group_list(self) -> list[str]:
        return [g.strip() for g in self.upload_allowed_groups.split(",") if g.strip()]

    @property
    def upload_group_step_list(self) -> list[str]:
        return [g.strip() for g in self.upload_groups_step.split(",") if g.strip()]

    @property
    def local_bootstrap_admin_list(self) -> list[str]:
        return [e.strip().lower() for e in self.local_bootstrap_admins.split(",") if e.strip()]

    @property
    def portal_admin_email_set(self) -> frozenset[str]:
        return frozenset(e.strip().lower() for e in self.portal_admin_emails.split(",") if e.strip())

    @property
    def pat_default_audience_list(self) -> list[str]:
        return [a.strip() for a in self.pat_default_audiences.split(",") if a.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


# ── 기동 안전 검사 — 이대로 띄우면 **아무나 로그인되는** 설정인가 ─────────────────────────────
# ⚠ 공개 리포의 `infra/.env.example` 이 `SESSION_SECRET=change-me-infra-dev` 를 담고 있었고, 그걸 복사한
#   그대로인 박스가 **GitHub 에 공개된 키로 세션에 서명**하고 있었다(2026-09-16 dev 실측, 0.0.0.0 바인드).
#   세션 토큰은 HS256 에 `sub`·`groups` 를 싣는다 — 키를 알면 아무 사용자·관리자로 토큰을 위조한다.
#   그런데 아무것도 거부하지 않았다. 설정이 틀린 게 **정상 기동과 똑같이 생겼다.**
# 공개 리포의 템플릿·코드에 적힌 자리표시·기본값 — 복사한 그대로 두면 **누구나 아는 키**다.
# `REPLACE_WITH_openssl_rand_hex_32` 는 딱 32자라 길이 검사로는 안 걸린다 — 그래서 이름으로 막는다.
# (infra/scripts/start.sh 의 같은 목록과 test_no_tracked_secrets 가 짝을 맞춘다)
PUBLIC_SESSION_SECRETS = frozenset({
    "change-me-dev-only",                  # 이 파일의 기본값
    "change-me-infra-dev",                 # infra/.env.example · start.sh 폴백(둘 다 지웠다)
    "REPLACE_WITH_openssl_rand_hex_32",    # .env.real(docker-compose 가 그대로 읽는다)
    "@GENERATE_HEX32@",                    # env-kits 생성 표식 — 치환 안 된 채 들어오면 공개값이다
})
SESSION_SECRET_MIN_LEN = 32


def _secret_problem(s: Settings) -> tuple[str, str] | None:
    """세션 키가 공개됐거나 짧으면 (코드, 사람용 문장)."""
    secret = s.session_secret or ""
    if secret in PUBLIC_SESSION_SECRETS:
        return ("public_session_secret",
                "SESSION_SECRET 이 공개된 값이다 — 이 키를 아는 누구나 세션을 위조한다. "
                "`openssl rand -hex 32` 로 새로 만들어라(infra/scripts/start.sh 는 알아서 만든다)")
    if len(secret) < SESSION_SECRET_MIN_LEN:
        return ("short_session_secret",
                f"SESSION_SECRET 이 {len(secret)}자다 — {SESSION_SECRET_MIN_LEN}자 이상이어야 한다")
    return None


# SAML POST 를 처리하는 라우트(routes/saml.py acs · routes/session.py callback — 둘 다 provider.handle_callback).
SAML_ACS_ROUTES = ("/auth/saml/acs", "/auth/callback")

# chat PAT 은 이 길이의 창마다 한 번 찍고(agent/routes._chat_user_pat — 같은 창이면 토큰이 바이트 단위로 같다) 수명을 창의
# **시작**에서 센다. 그래서 CHAT_PAT_TTL_S 가 창보다 길지 않으면 찍자마자 만료됐거나 곧 만료될 토큰이 나간다 — 0 이면 어느
# 시점에 찍어도 이미 만료다. 게이트웨이는 401 을 주고 엔진은 조회와 보고서 저장을 서비스 계정으로 한다(경고 한 줄뿐이다).
# 예시 파일에서 바로 위의 두 손잡이가 '0 = 끔' 이라 '만료 없음' 을 뜻하려고 0 을 넣기 쉽다.
CHAT_PAT_WINDOW_S = 1800
# 이 밑으로는 내리지 않는다던 값(13시간 — 리스크 패널 벽시계 43200 + 보고서 저장을 창 끝에서 받아도 감싼다). 주석뿐이었다.
CHAT_PAT_TTL_MIN_S = 46800


def chat_pat_ttl_s(s: Settings) -> int:
    """chat PAT 을 찍을 때 쓰는 수명(초). 창보다 길지 않은 값은 **쓰지 않고** 코드 기본값으로 읽는다 — 기동은 막지 않는다
    (포털은 SSO 허브다. 챗 손잡이 하나가 로그인을 내리면 안 된다). 버린 사실은 `startup_warnings` 가 알린다."""
    if s.chat_pat_ttl_s > CHAT_PAT_WINDOW_S:
        return s.chat_pat_ttl_s
    return int(Settings.model_fields["chat_pat_ttl_s"].default)


def startup_problems(s: Settings) -> list[str]:
    """띄우면 안 되는 이유들. 비어 있으면 띄워도 된다.

    **실사용자 인증(mock 이 아닌 oidc·saml)** 에서 공개됐거나 짧은 세션 키면 막는다 — 키를 알면 아무 사용자·관리자
    토큰을 위조한다. mock 인증은 로그인 버튼만 누르면 누구나 들어오므로 키가 노출을 더 키우지 않는다 — 그쪽은
    `startup_warnings` 가 **경고로** 다룬다. SAML 을 붙이는 순간(AUTH_PROVIDER=saml) 이 거부가 **저절로 다시 걸린다.**
    """
    if s.auth_provider == "mock":
        return []
    bad = _secret_problem(s)
    return [bad[1]] if bad else []


def startup_warnings(s: Settings) -> list[tuple[str, str]]:
    """띄우되 **보이게** 남길 임시 허용 — (코드, 사람용 문장).

    2026-09-17 사용자 결정 — cae00 은 SAML 이 붙기 전까지 몇 주간 prod + mock(+ 공개 키)으로 돌며 기능 점검을 한다.
    전에는 prod + mock 을 기동 거부했는데, 그러면 재기동 점검 자체를 못 한다. 대신 조용히 두지 않는다 — 기동 로그에
    CRITICAL 로 남기고 `/health/ready` 의 `temporary` 에 코드를 싣는다(docs/gotchas.md §14).
    """
    out: list[tuple[str, str]] = []
    # 공개 주소 스킴과 쿠키 Secure 가 어긋나면 증상만 남는다 — https 인데 secure=false 면 상태 쿠키가 SameSite=lax 로
    # 남아 외부 IdP 의 cross-site POST 에 안 실리고, http 인데 secure=true 면 브라우저가 쿠키를 전부 버려 로그인 루프다.
    # (2026-09-27 RA 재연결 감사 — 공개 https 로 가면서 잡아야 할 자리)
    if s.public_base_url.lower().startswith("https://") != bool(s.cookie_secure):
        out.append(("cookie_scheme", f"PUBLIC_BASE_URL({s.public_base_url}) 의 스킴과 COOKIE_SECURE={s.cookie_secure} 가 어긋난다 — "
                                     "https 면 COOKIE_SECURE=true, http 면 false 여야 한다"))
    # SAML 응답을 받을 라우트가 없는 ACS 경로 — IdP 가 거기로 POST 하면 404/405 로 끝난다(4차 변경 요청)
    if s.auth_provider == "saml" and s.saml_acs_path not in SAML_ACS_ROUTES:
        out.append(("saml_acs_route", f"SAML_ACS_PATH={s.saml_acs_path} 를 받는 라우트가 없다 — "
                                      f"{' 또는 '.join(SAML_ACS_ROUTES)} 중 하나여야 한다(AD-SSO 등록값과 같게)"))
    # 운영인데 브라우저를 localhost 로 보낸다 — SAML 로그인이 성공해도 complete_login 이 그리로 보내고 CORS 도 그쪽만 연다.
    # start.sh 는 FRONTEND_URL=PUBLIC_BASE_URL 로 띄우므로 다른 기동 경로에서 생긴다(4차 변경 요청 §4(1)).
    if s.app_env == "prod" and (urlparse(s.frontend_url).hostname or "") in ("localhost", "127.0.0.1", "::1"):
        out.append(("frontend_localhost", f"APP_ENV=prod 인데 FRONTEND_URL={s.frontend_url} 이다 — 로그인 뒤 브라우저가 "
                                          "localhost 로 간다. FRONTEND_URL(보통 PUBLIC_BASE_URL 과 같다)을 채울 것"))
    # chat PAT 수명 — 틀린 값이 정상 기동과 똑같이 생겼다(위 CHAT_PAT_WINDOW_S). prod+mock 판정보다 **앞**이어야 모든 박스에서 본다.
    if s.chat_pat_ttl_s <= CHAT_PAT_WINDOW_S:
        out.append(("chat_pat_ttl", f"CHAT_PAT_TTL_S={s.chat_pat_ttl_s} 를 쓰지 않는다 — 발급 창({CHAT_PAT_WINDOW_S}초)보다 길지 않아 "
                                    "찍자마자 만료된 토큰이 나간다(0 은 '끔' 이 아니다). 기본값 "
                                    f"{chat_pat_ttl_s(s)}초로 찍는다"))
    elif s.chat_pat_ttl_s < CHAT_PAT_TTL_MIN_S:
        out.append(("chat_pat_ttl", f"CHAT_PAT_TTL_S={s.chat_pat_ttl_s} 가 {CHAT_PAT_TTL_MIN_S}초(리스크 패널 벽시계 + 보고서 저장)보다 "
                                    "짧다 — 그보다 오래 돈 심의는 도는 중에 요청자 자격이 끝나 서비스 계정으로 조회·저장한다"))
    if not (s.app_env == "prod" and s.auth_provider == "mock"):
        return out
    out.append(("prod_mock", f"APP_ENV=prod 인데 AUTH_PROVIDER=mock 이다 — 로그인만 누르면 누구나 {s.mock_user_email!r} "
                             "계정으로 들어간다(그 계정이 원장이나 PORTAL_ADMIN_EMAILS 로 관리자면 관리자로). SAML 이 붙기 전까지의 임시 구성이다"))
    bad = _secret_problem(s)
    if bad:
        out.append((bad[0], bad[1] + " — mock 인증이라 지금은 기동하지만, SAML 로 바꾸면 기동을 거부한다"))
    return out
