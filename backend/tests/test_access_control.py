# 소속·허가 기반 접근 — 정책 대조·권한 계산·요청 승인·즉시 회수(PAT)·게이트웨이 조회·가드
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.access import agent_guard
from app.access.policy import compute, load_raw, parse_policy
from app.agent import upload as up
from app.auth.provider import Principal
from app.auth.user_store import UserStore
from app.catalog.registry import CatalogRegistry
from app.config import Settings, get_settings
from app.main import app

_BACKEND = Path(__file__).resolve().parents[1]
_ROOT = _BACKEND.parent


def _policy():
    # 박스 오버레이(access.local.yaml)까지 합친 표를 본다 — 추적 파일만 읽으면 오버레이로 붙인 백엔드를 '표에 없다' 고 거짓 실패한다.
    return parse_policy(load_raw(_BACKEND / "config" / "access.yaml"))


def _tiles():
    # 타일도 합친 것을 본다 — 추적된 systems.yaml 에 이 박스의 systems.local.yaml 이 새로 만든 타일까지(8차 요청 §4-(3)).
    # 추적 파일만 읽으면 박스에서 붙인 타일이 플랫폼 없이(= 모두에게 보이게) 떠 있어도 아래 대조가 초록이다.
    cfg = _BACKEND / "config"
    reg = CatalogRegistry(Settings(_env_file=None, catalog_path=str(cfg / "systems.yaml"),
                                   routes_path=str(cfg / "routes.env")))
    return [s.id for s in reg.all()]


# ── 정책 대조 ────────────────────────────────────────────────────────────────
def test_모든_포털_타일이_어느_플랫폼에든_속한다():
    pol = _policy()
    missing = [t for t in _tiles() if pol.system_key(t) is None]
    assert not missing, (
        f"플랫폼 표에 없는 타일 — 권한과 무관하게 모두에게 보인다: {missing}"
        " (systems.local.yaml 로 만든 타일이면 access.local.yaml 의 platforms 에 systems: 로 적는다)"
    )


# 코어 허브 — cae00 박스 권한표(access.local.yaml)의 `>>> hwax-batch` 블록이 플랫폼으로 묶는다(docs/ext-connect/request.md 1-2).
# 추적 표에는 없어 그 블록이 없는 박스(dev)에서는 이 대조를 할 수 없다 — 블록이 있는 박스에서는 그 표로 그대로 본다(HP-20).
# 오버레이 파일이 있나로 가르지 않는다 — 12-15 부터 dev 에도 PackageForge 만 적은 오버레이가 있어 거짓 실패했다. 코어 허브를 하나라도 적었나로 가른다.
_BOX_GATED = frozenset({"rootdesigndatahub", "failuretrace", "caegroupdatahub"})


def test_HE팀_페르소나_앱이_모두_플랫폼에_속한다():
    pol = _policy()
    spec = json.loads((_ROOT / "infra" / "personas" / "he-team.json").read_text(encoding="utf-8"))
    local = _BACKEND / "config" / "access.local.yaml"
    overlay = local.exists() and any(a in local.read_text(encoding="utf-8") for a in _BOX_GATED)
    for p in spec["personas"]:
        apps = p["apps"] if overlay else [a for a in p["apps"] if a not in _BOX_GATED]
        if apps:
            assert pol.keys_for_gateway(apps), f"{p['key']} 의 앱 {apps} 이 플랫폼 표에 없다"


# 게이트웨이 백엔드 키 — dev·cae00 에서 실측한 것(`/health` 의 backends). gateway_config.json 의 `_gateway`·`heax_registry`·
# `portal`·`rest` 는 **설정 절**이라 백엔드가 아니다(/health 에 안 나온다). 새 백엔드를 붙이면 여기와 access.yaml 에 같이 적는다.
KNOWN_GATEWAY_BACKENDS = [
    "ai-data-hub", "arp", "hwax-deliberation", "knox-bridge", "mx-white-paper", "odb-hub", "plm-defect",
    "reportarchive", "signalforge", "simflow", "smart-twin-cluster", "smart-twin-mcp", "ste",
    "heax-hwax_risk", "heax-kooremapper_mcp", "heax-laminate_analyzer_mcp", "heax-materialtwin_web",
    "heax-paper_ingest", "heax-step_forge", "heax-thermal_shock_mcp", "heax-web_design_agents",
    "heax-web_research_mcp", "step-forge", "dyna-forge",
]


def test_알려진_게이트웨이_백엔드가_모두_권한_표에_있다():
    """5차 요청 §2 — 표에 없는 백엔드는 allowed_groups 가 비면 **전원 공개**(simflow 21개 도구), 있으면 그 키를 발급할 수 없어
    **전원 차단**(plm-defect)이었다. access.yaml 이 가리키던 대조 시험은 없는 파일이라 아무도 몰랐다."""
    missing = [b for b in KNOWN_GATEWAY_BACKENDS if b not in _policy().gateway_policy()]
    assert not missing, f"권한 표에 없는 게이트웨이 백엔드 — 아무나 쓰거나 아무도 못 쓴다: {missing}"


def test_떠_있는_게이트웨이의_백엔드도_모두_권한_표에_있다():
    """고정 목록은 새 백엔드를 모른다 — 이 박스의 게이트웨이가 닿으면 실제 백엔드로도 본다(운영 박스는 update-all §6 이 본다)."""
    import httpx
    try:
        backends = httpx.get("http://127.0.0.1:9110/health", timeout=3).json()["backends"]
    except Exception as exc:  # noqa: BLE001 — 게이트웨이가 없는 곳(CI 컨테이너)
        pytest.skip(f"게이트웨이 무응답: {type(exc).__name__}")
    missing = sorted(set(backends) - set(_policy().gateway_policy()))
    assert not missing, f"권한 표에 없는 게이트웨이 백엔드: {missing} — access.yaml 플랫폼의 gateway: 에 더한다"


def test_access_yaml_이_가리키는_시험_파일이_실제로_있다():
    """§2-d — 대조자로 지목된 test_access_policy.py 가 존재하지 않았다. 가리키는 이름이 틀리면 대조가 있다고 믿게 된다."""
    import re
    text = (_BACKEND / "config" / "access.yaml").read_text(encoding="utf-8")
    named = re.findall(r"backend/tests/(test_\w+\.py)", text)
    assert named, "access.yaml 이 대조 시험을 가리키지 않는다"
    assert all((_BACKEND / "tests" / n).is_file() for n in named), named


def test_CAEG_는_전부_기본은_일반_챗():
    pol = _policy()
    assert pol.affiliations["CAEG"]["grants"] == ["*"]
    assert pol.default_grants == ["feat:chat"]
    assert pol.gateway_policy()["hwax-deliberation"] == ["feat:deliberation"], (
        "MCP 심의 도구도 기능 권한으로 막는다"
    )


# ── 이름을 적어 준 사람에게만 열리는 키(grant_only — 웹 챗 Claude 모델, 사용자 지시 2026-11-22) ─────────────────────────
def test_grant_only_키는_별표와_관리자_전권에_딸려_오지_않고_개별_허가로만_열린다():
    pol = _policy()
    key = "feat:chat-claude"
    assert pol.item(key) is not None and pol.item(key).grant_only, "표에 개별 허가 전용으로 있어야 한다"
    assert key in pol.keys and key not in pol.broad_keys
    assert pol.direct(["*"]) == pol.broad_keys
    caeg = compute(pol, groups=[], row={"affiliation": "CAEG", "grants": [], "groups": []})
    admin = compute(pol, groups=[], row={"groups": ["portal-admin"], "grants": []})
    assert key not in caeg.keys and key not in admin.keys, "비용 · 반출이 걸린 키가 소속 전체 · 관리자에게 저절로 열렸다"
    one = compute(pol, groups=[], row={"affiliation": "CAEG", "grants": [key], "groups": []})
    assert key in one.keys and one.reasons[key] == "grant"
    me = compute(pol, groups=[], row={"groups": ["portal-admin"], "grants": [key]})
    assert key in me.keys and me.reasons[key] == "grant" and me.is_admin, "관리자도 자기에게 개별 허가로 준다"
    # 합성 그룹으로 들고 와도 권한이 되지 않는다(요청마다 원장에서 다시 셈 — D-2)
    assert key not in compute(pol, groups=[key], row={"affiliation": "CAEG", "grants": []}).keys
    # 소속 grants 에 키 이름을 글자로 적으면 그 소속 전체다 — 운영자가 일부러 고른 것
    raw = load_raw(_BACKEND / "config" / "access.yaml")
    raw["affiliations"] = [{"id": "PILOT", "label": "시범", "grants": [key]}]
    assert key in compute(parse_policy(raw), groups=[], row={"affiliation": "PILOT", "grants": []}).keys
    # 정지 계정은 0 이다(개별 허가가 있어도)
    assert compute(pol, groups=[], row={"status": "disabled", "grants": [key]}).keys == set()


def test_grant_only_키는_함의로_열지_않는다():
    raw = load_raw(_BACKEND / "config" / "access.yaml")
    raw["features"] = [*raw["features"], {"id": "x-wide", "label": "넓은 것", "implies": ["feat:chat-claude"]}]
    with pytest.raises(ValueError, match="grant_only"):
        parse_policy(raw)


# ── 권한 계산 ────────────────────────────────────────────────────────────────
def test_계산_관리자·소속·개별·함의_그리고_들어온_합성그룹은_버린다():
    pol = _policy()
    admin = compute(pol, groups=[], row={"groups": ["portal-admin"]})     # 관리자는 원장만(test_admin_ledger_only)
    assert admin.keys == pol.broad_keys and admin.is_admin
    caeg = compute(pol, groups=[], row={"affiliation": "CAEG", "grants": [], "groups": []})
    assert caeg.keys == pol.broad_keys and caeg.reasons["feat:deliberation"] == "affiliation"
    none = compute(
        pol, groups=["feat:deliberation", "plat:stepforge"], row={"affiliation": "", "grants": []}
    )
    assert none.keys == {"feat:chat"}, "JWT·PAT 에 박힌 합성 그룹이 권한이 되면 거둔 권한이 남는다"
    g = compute(
        pol, groups=[], row={"affiliation": "", "grants": ["feat:deliberation", "plat:nope"]}
    )
    assert g.keys == {"feat:chat", "feat:deliberation", "plat:aidatahub"}, (
        "표에 없는 키는 버리고 함의는 더한다"
    )
    assert g.reasons["plat:aidatahub"] == "implied:feat:deliberation"


# ── API 흐름 ────────────────────────────────────────────────────────────────
@pytest.fixture()
def client(tmp_path):
    s = Settings(
        user_store_path=str(tmp_path / "users.sqlite"),
        local_bootstrap_admins="boss@corp.com",
        gateway_shared_token="gw-test-secret",
    )
    app.dependency_overrides[get_settings] = lambda: s
    from app.auth.routes.local import _rl

    _rl.clear()
    with TestClient(app) as c:
        # 컨텍스트 진입 후 교체(실DB 오염 방지 — test_local_auth 와 같다)
        app.state.user_store = UserStore(s)
        yield c
    app.dependency_overrides.pop(get_settings, None)


def _login(c, email):
    r = c.post("/auth/local/login", json={"email": email, "password": "pw123456"})
    assert r.status_code == 200, r.text
    return {"X-CSRF-Token": c.cookies.get("hwax_csrf")}


def _setup_users(c):
    c.post(
        "/auth/local/signup",
        json={"email": "boss@corp.com", "name": "Boss", "password": "pw123456"},
    )
    c.post(
        "/auth/local/signup",
        json={"email": "user@corp.com", "name": "User", "password": "pw123456"},
    )
    h = _login(c, "boss@corp.com")
    assert (
        c.post(
            "/auth/local/users/user@corp.com/approve", json={"groups": []}, headers=h
        ).status_code
        == 200
    )


def test_CAEG_밖은_일반_챗만_요청하고_승인되면_바로_보인다(client):
    _setup_users(client)
    h = _login(client, "user@corp.com")
    me = client.get("/auth/me").json()
    assert me["entitlements"] == ["feat:chat"] and me["affiliation"] == ""
    assert client.get("/systems").json() == [], "플랫폼 허가가 없으면 타일이 하나도 안 보인다"
    assert client.post("/auth/pat", json={"name": "t"}, headers=h).status_code == 403
    assert client.post("/agent/deliberate/voc", json={"message": "x"}, headers=h).status_code == 403
    assert (
        client.post("/agent/chat", json={"message": "x", "thinking": True}, headers=h).status_code
        == 403
    )
    # 회귀 — 프론트는 일반 챗에도 delib_opts(search_sources 담아)를 늘 싣는다. 심의 권한으로 막으면
    # 모든 챗이 403 이 된다(구현 중 실제로 그렇게 짰다가 잡았다).
    import httpx

    real = app.state.agent_client
    app.state.agent_client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda req: httpx.Response(200, stream=httpx.ByteStream(b"event: done\ndata: {}\n\n"))
        )
    )
    try:
        r = client.post(
            "/agent/chat",
            json={"message": "안녕", "delib_opts": {"search_sources": []}, "search_sources": []},
            headers=h,
        )
    finally:
        app.state.agent_client = real
    assert r.status_code == 200, "일반 챗은 기본 권한만으로 된다"
    table = client.get("/auth/access").json()
    feats = {r["key"]: r for r in table["features"]}
    assert feats["feat:chat"]["allowed"] and feats["feat:chat"]["reason"] == "모든 사용자 기본"
    assert not feats["feat:deliberation"]["allowed"]

    r = client.post(
        "/auth/access/requests",
        json={"key": "feat:deliberation", "note": "원인 규명에 씁니다"},
        headers=h,
    )
    assert r.json()["status"] == "pending"
    again = client.post(
        "/auth/access/requests", json={"key": "feat:deliberation"}, headers=h
    ).json()
    assert again["duplicate"] is True, "두 번 눌러도 요청은 하나"
    assert client.get("/auth/access/requests").status_code == 403, "요청 목록은 관리자만"

    ha = _login(client, "boss@corp.com")
    reqs = client.get("/auth/access/requests").json()
    assert [(q["email"], q["key"]) for q in reqs] == [("user@corp.com", "feat:deliberation")]
    assert (
        client.post(
            f"/auth/access/requests/{reqs[0]['id']}/decide", json={"approve": True}, headers=ha
        ).status_code
        == 200
    )

    _login(client, "user@corp.com")
    me = client.get("/auth/me").json()
    assert {"feat:deliberation", "plat:aidatahub"} <= set(me["entitlements"])
    rows = {
        r["key"]: r
        for r in client.get("/auth/access").json()["features"]
        + client.get("/auth/access").json()["platforms"]
    }
    assert rows["feat:deliberation"]["reason"] == "개별 허가"
    assert rows["plat:aidatahub"]["reason"] == "전문가 심의에 포함"


def test_관리자가_소속을_CAEG_로_두면_전부_열리고_표에_없는_값은_거절한다(client):
    _setup_users(client)
    ha = _login(client, "boss@corp.com")
    assert (
        client.patch(
            "/auth/access/users/user@corp.com", json={"affiliation": "CAEG"}, headers=ha
        ).status_code
        == 200
    )
    assert (
        client.patch(
            "/auth/access/users/user@corp.com", json={"affiliation": "NOPE"}, headers=ha
        ).status_code
        == 422
    )
    assert (
        client.patch(
            "/auth/access/users/user@corp.com", json={"grants": ["feat:typo"]}, headers=ha
        ).status_code
        == 422
    )
    n_tiles = len(client.get("/systems").json())
    hu = _login(client, "user@corp.com")
    me = client.get("/auth/me").json()
    assert me["affiliation"] == "CAEG" and "feat:deliberation" in me["entitlements"]
    assert len(client.get("/systems").json()) == n_tiles, "CAEG 는 관리자와 같은 타일을 본다"
    assert (
        client.patch(
            "/auth/access/users/user@corp.com", json={"affiliation": ""}, headers=hu
        ).status_code
        == 403
    )


def test_partmanager_권한이_있어야_타일과_로그인_토큰을_받는다(client):
    import jwt

    _setup_users(client)
    h = _login(client, "user@corp.com")
    assert client.get("/systems/partmanager").status_code == 404
    assert client.post("/systems/partmanager/launch", headers=h).status_code == 404

    admin = _login(client, "boss@corp.com")
    assert client.patch(
        "/auth/access/users/user@corp.com", json={"grants": ["plat:partmanager"]}, headers=admin
    ).status_code == 200
    h = _login(client, "user@corp.com")
    tile = client.get("/systems/partmanager").json()
    assert (tile["integration_type"], tile["status"]) == ("jwt-handoff", "available")
    response = client.post("/systems/partmanager/launch", headers=h)
    assert response.status_code == 200, response.text
    body = response.json()
    assert (body["mode"], body["action"]) == ("auto_post", "/partmanager/api/auth/portal-callback")
    token = body["fields"]["token"]
    keys = jwt.PyJWKSet.from_dict(client.get("/.well-known/jwks.json").json())
    key = keys[jwt.get_unverified_header(token)["kid"]].key
    claims = jwt.decode(token, key, algorithms=["RS256"], audience="partmanager")
    assert claims["email"] == "user@corp.com" and claims["scope"] == "launch"
    assert claims["jti"] and claims["exp"] > claims["iat"]

    client.cookies.set("pm_token", "test", domain="testserver.local", path="/partmanager/tf")
    logout = client.post("/auth/logout", headers=h)
    assert logout.status_code == 200
    assert "/partmanager/api/auth/logout" not in logout.json()["downstream_logout"]
    assert "pm_token" not in client.cookies


def test_partmanager_라우트가_접두를_떼고_등록된_서비스로_간다():
    import yaml

    routes = (_BACKEND / "config" / "routes.env").read_text().splitlines()
    assert "partmanager=http://127.0.0.1:8040/" in routes
    services = yaml.safe_load((_ROOT / "infra" / "services.yaml").read_text())["services"]
    pm = next(s for s in services if s["name"] == "partmanager")
    assert pm["health"] == "http://127.0.0.1:8040/api/health"
    assert pm["update"] is False  # DB 이행 리허설을 거치는 앱의 업데이트 경로만 쓴다.


def test_PAT_는_발급_때_권한이_아니라_지금_권한을_탄다(client):
    _setup_users(client)
    ha = _login(client, "boss@corp.com")
    client.patch(
        "/auth/access/users/user@corp.com",
        json={"grants": ["feat:api-token", "feat:deliberation"]},
        headers=ha,
    )
    hu = _login(client, "user@corp.com")
    tok = client.post("/auth/pat", json={"name": "claude", "ttl_days": 30}, headers=hu).json()[
        "token"
    ]
    bearer = {"Authorization": f"Bearer {tok}"}
    import httpx

    real = app.state.agent_client
    app.state.agent_client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda req: httpx.Response(200, json={"applicable": False, "slots": [], "ask": []})
        )
    )
    try:
        client.cookies.clear()
        ok = client.post("/agent/deliberate/clarify", json={"message": "x"}, headers=bearer)
        assert ok.status_code == 200, "대조군 — 권한이 있을 때는 같은 토큰이 통과한다"
        ha = _login(client, "boss@corp.com")
        client.patch(
            "/auth/access/users/user@corp.com", json={"grants": ["feat:api-token"]}, headers=ha
        )
        client.cookies.clear()
        r = client.post("/agent/deliberate/clarify", json={"message": "x"}, headers=bearer)
    finally:
        app.state.agent_client = real
    assert r.status_code == 403, "거둔 권한이 PAT 수명 동안 남으면 안 된다"
    assert "feat:deliberation" in r.json().get("detail", r.text)


def test_게이트웨이_내부_조회는_공유_시크릿으로만(client):
    _setup_users(client)
    assert client.get("/internal/access/policy").status_code == 403
    auth = {"Authorization": "Bearer gw-test-secret"}
    pol = client.get("/internal/access/policy", headers=auth).json()["backends"]
    assert pol["heax-step_forge"] == ["plat:stepforge"] and pol["ai-data-hub"] == ["plat:aidatahub"]
    ents = client.get(
        "/internal/access/entitlements", params={"email": "user@corp.com"}, headers=auth
    ).json()
    assert ents["keys"] == ["feat:chat"]
    adm = client.get(
        "/internal/access/entitlements",
        params={"email": "x@corp.com", "groups": "portal-admin"},
        headers=auth,
    ).json()
    assert adm["keys"] == ["feat:chat"] and adm["is_admin"] is False, "토큰의 관리자 그룹은 인정하지 않는다 — 원장만 본다"
    boss = client.get("/internal/access/entitlements", params={"email": "boss@corp.com"}, headers=auth).json()
    assert "plat:stepforge" in boss["keys"] and boss["is_admin"] is True


def test_게이트웨이_내부_조회가_소속도_준다(client):
    """앱이 **소속 단위 읽기 공유**를 하려면 이 값이 필요하다(DynaForge 자동 반입, W-93).

    게이트웨이는 이 응답을 SSO 발급 헤더에 실어 앱에 넘긴다. 앱이 자기 원장에 소속을 적어
    두므로, 여기서 새는 것과 낡는 것이 그대로 앱의 공유 범위가 된다.
    """
    _setup_users(client)
    hb = _login(client, "boss@corp.com")
    auth = {"Authorization": "Bearer gw-test-secret"}
    url = "/internal/access/entitlements"

    got = client.get(url, params={"email": "user@corp.com"}, headers=auth).json()
    assert got["affiliation"] == "" and got["affiliation_label"] == ""

    assert client.patch("/auth/access/users/user@corp.com", json={"affiliation": "CAEG"},
                        headers=hb).status_code == 200
    got = client.get(url, params={"email": "user@corp.com"}, headers=auth).json()
    assert (got["affiliation"], got["affiliation_label"]) == ("CAEG", "CAE그룹")

    # 정지된 계정은 권한이 0이고 **소속도 없다** — 권한만 거두고 소속이 남으면 앱은 그 사람을
    # 계속 같은 소속의 독자로 본다(공유 범위가 정지를 안 따라간다).
    assert client.post("/auth/local/users/user@corp.com/status",
                       json={"status": "disabled"}, headers=hb).status_code == 200
    got = client.get(url, params={"email": "user@corp.com"}, headers=auth).json()
    assert got["keys"] == [] and got["affiliation"] == ""

    # 모르는 사람은 소속도 빈 값이다(원장에 행이 없다).
    got = client.get(url, params={"email": "nobody@corp.com"}, headers=auth).json()
    assert got["affiliation"] == "" and got["keys"] == ["feat:chat"]


def test_표에_없는_소속_id_는_내보내지_않는다(client, monkeypatch):
    """조직 개편으로 access.yaml 에서 소속을 지워도 원장에는 옛 값이 남는다. 그걸 그대로 내면
    앱은 **없어진 소속으로** 예전 구성원끼리 계속 서로의 문서를 읽는다 — 권한은 거둬졌는데
    공유만 사는 상태다. `compute` 가 권한을 안 주는 것과 같은 판정을 id 에도 쓴다."""
    _setup_users(client)
    hb = _login(client, "boss@corp.com")
    auth = {"Authorization": "Bearer gw-test-secret"}
    url = "/internal/access/entitlements"
    assert client.patch("/auth/access/users/user@corp.com", json={"affiliation": "CAEG"},
                        headers=hb).status_code == 200

    policy = app.state.access.get()
    monkeypatch.setattr(policy, "affiliations", {})   # 표에서 CAEG 가 사라진 상태
    got = client.get(url, params={"email": "user@corp.com"}, headers=auth).json()
    assert got["affiliation"] == "", "표에 없는 소속을 내보내면 앱의 공유가 계속 산다"
    assert got["keys"] == ["feat:chat"], "권한 쪽 판정은 그대로다(기본 권한만)"


def test_Knox_가_없는_박스는_권한_표와_요청에서_Knox_연계를_숨긴다(client, monkeypatch):
    """표시만 가린다 — 관리자·CAEG 의 권한 계산(plat:knoxbridge)과 게이트웨이 정책은 그대로다."""
    _setup_users(client)
    monkeypatch.delenv("SYS_KNOX_BRIDGE_URL", raising=False)
    catalog = app.state.catalog
    catalog.reload()
    h = _login(client, "boss@corp.com")
    auth = {"Authorization": "Bearer gw-test-secret"}
    gw_before = client.get("/internal/access/policy", headers=auth).json()
    try:
        if "knox-bridge" in catalog.live_ids():
            pytest.skip("이 박스 routes 파일에 knox-bridge 가 있다 — 숨김 검사를 할 수 없다")
        assert "knox-bridge" not in {s["id"] for s in client.get("/systems").json()}
        assert "plat:knoxbridge" not in {r["key"] for r in client.get("/auth/access").json()["platforms"]}
        assert "plat:knoxbridge" not in {r["key"] for r in client.get("/auth/access/policy").json()["platforms"]}
        r = client.post("/auth/access/requests", json={"key": "plat:knoxbridge"}, headers=h)
        assert r.status_code == 404, r.text
        assert "plat:knoxbridge" in client.get("/auth/me").json()["entitlements"], "권한 계산까지 지우면 안 된다"

        monkeypatch.setenv("SYS_KNOX_BRIDGE_URL", "http://127.0.0.1:1/")
        catalog.reload()
        assert "knox-bridge" in {s["id"] for s in client.get("/systems").json()}
        assert "plat:knoxbridge" in {r["key"] for r in client.get("/auth/access").json()["platforms"]}
        assert "plat:knoxbridge" in {r["key"] for r in client.get("/auth/access/policy").json()["platforms"]}
        assert client.get("/internal/access/policy", headers=auth).json() == gw_before
    finally:
        monkeypatch.delenv("SYS_KNOX_BRIDGE_URL", raising=False)
        catalog.reload()

# ── 챗·업로드 가드(단위) ──────────────────────────────────────────────────────
def _p(*groups):
    return Principal(subject="u", email="u@corp.com", groups=list(groups))


def test_HE팀_운영자는_그_플랫폼_허가가_있어야_고르고_보인다():
    pol = _policy()
    from app.auth.errors import AuthError

    with pytest.raises(AuthError):
        no_plat = _p("feat:chat", "feat:expert-chat")
        agent_guard.check_chat(pol, no_plat, thinking=False, pinned_agent="he-cad-stepforge")
    ok = _p("feat:expert-chat", "plat:stepforge")
    agent_guard.check_chat(pol, ok, thinking=False, pinned_agent="he-cad-stepforge")
    with pytest.raises(AuthError):
        agent_guard.check_chat(pol, _p("feat:chat"), thinking=True, pinned_agent=None)
    resp = {"pool": [{"key": "he-cad-stepforge"}, {"key": "rel-drop-impact"}], "recommended": []}
    out = agent_guard.filter_experts(resp, pol, ["feat:expert-chat"])
    assert [r["key"] for r in out["pool"]] == ["rel-drop-impact"]



def test_HE팀_박스_덧씌우기로_더한_운영자도_그_플랫폼_허가를_본다(tmp_path, monkeypatch):
    """docs/he-team-overlay — cae00 이 he-team.local.json 으로 더한 운영자를 기본 정의만 읽으면 '일반 전문가' 로 허가 없이 통과한다. 뺀 운영자는
    일반 전문가로 돌아가고(그 앱 도구는 게이트웨이가 따로 거른다), 깨진 덧씌우기는 통째로 버려 기본 정의로 돈다. 고치면 바뀐 시각 · 크기로 다시 읽는다."""
    from app.auth.errors import AuthError

    pol = _policy()
    ht = agent_guard._he_team()
    loc = tmp_path / "he-team.local.json"
    monkeypatch.setattr(ht, "LOCAL_PATH", loc)
    base = json.loads((_ROOT / "infra" / "personas" / "he-team.json").read_text(encoding="utf-8"))
    sf = next(p for p in base["personas"] if p["key"] == "he-cad-stepforge")
    loc.write_text(json.dumps({"personas": {"he-cad-boxonly": {**sf, "key": "he-cad-boxonly"}}}), encoding="utf-8")
    assert agent_guard.he_apps("he-cad-boxonly") == sf["apps"]
    with pytest.raises(AuthError):
        agent_guard.check_chat(pol, _p("feat:chat", "feat:expert-chat"), thinking=False, pinned_agent="he-cad-boxonly")
    agent_guard.check_chat(pol, _p("feat:expert-chat", "plat:stepforge"), thinking=False, pinned_agent="he-cad-boxonly")
    loc.write_text(json.dumps({"personas": {"he-cad-stepforge": None}}), encoding="utf-8")
    assert agent_guard.he_apps("he-cad-stepforge") == [] and agent_guard.he_apps("he-cad-boxonly") == []
    loc.write_text("{not json", encoding="utf-8")
    assert agent_guard.he_apps("he-cad-stepforge") == sf["apps"], "깨진 덧씌우기는 버리고 기본 정의 — 기본 운영자는 그대로 허가를 본다"

def test_업로드는_기능_권한과_목적지_플랫폼이_함께_있어야_한다():
    s = Settings(upload_allowed_groups="", upload_groups_step="")
    assert [
        d["id"] for d in up.allowed_destinations(s, ["feat:upload", "plat:stepforge"], "step")
    ] == ["stepforge"]
    assert up.allowed_destinations(s, ["plat:stepforge"], "step") == [], (
        "기능 권한 없이 플랫폼만으로는 못 올린다"
    )
    assert up.allowed_destinations(s, ["feat:upload", "plat:stepforge"], "csv") == [], (
        "물성 DB 는 materialtwin 허가"
    )


def test_전문가_목록은_권한이_있어야_실리고_도구_카탈로그는_누구나(client):
    import httpx

    _setup_users(client)
    h = _login(client, "user@corp.com")
    body = {
        "recommended": [{"key": "rel-drop-impact"}],
        "pool": [{"key": "rel-drop-impact"}],
        "tools": {"apps": [{"app": "signalforge"}]},
    }
    real = app.state.agent_client
    app.state.agent_client = httpx.AsyncClient(
        transport=httpx.MockTransport(lambda req: httpx.Response(200, json=body))
    )
    try:
        out = client.post("/agent/deliberate/experts", json={"message": "x"}, headers=h).json()
    finally:
        app.state.agent_client = real
    assert out["pool"] == [] and out["recommended"] == [] and out["experts_hidden"] is True
    assert out["tools"] == body["tools"], "챗 시작 패널의 도구 고르기는 기본 권한으로도 된다"


def test_원장_조회는_여러_스레드에서_동시에_불러도_깨지지_않는다(tmp_path):
    # 권한을 요청마다 계산하면서 store.get 이 모든 요청에서 스레드풀로 돈다. 연결 하나를 잠금
    # 없이 나눠 쓰면 sqlite3 가 'bad parameter or other API misuse'·열 개수 불일치로 깨졌다
    # (dev 실측 500).
    import threading

    st = UserStore(Settings(user_store_path=str(tmp_path / "u.sqlite")))
    for i in range(5):
        st.signup(email=f"u{i}@corp.com", name="U", password="pw123456", bootstrap_admins=[])
    errors: list = []

    def reader():
        try:
            for _ in range(300):
                assert st.get("u1@corp.com")["email"] == "u1@corp.com"
                st.list_requests(email="u1@corp.com")
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    def writer():
        try:
            for i in range(100):
                st.set_access("u2@corp.com", grants=[f"feat:{i % 3}"])
                st.create_request(email="u3@corp.com", key="feat:deliberation")
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    ts = [threading.Thread(target=reader) for _ in range(8)] + [threading.Thread(target=writer)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert not errors, errors[:3]


def test_사용자_행_캐시는_쓰기_즉시_무효화된다(tmp_path):
    """권한을 요청마다 계산하느라 get() 이 모든 요청의 임계경로다 — 짧은 TTL 로 합치되,
    관리자가 권한을 바꾸면 TTL 을 기다리지 않고 그 순간부터 새 값이어야 한다."""
    from app.auth.user_store import UserStore
    from app.config import Settings

    st = Settings(user_store_path=str(tmp_path / "u.sqlite"))
    store = UserStore(st)
    store.signup(email="a@b.com", name="A", password="pw12345678", department="",
                 bootstrap_admins=[])
    assert store.get("a@b.com")["grants"] == []
    store.get("a@b.com")                                   # 캐시에 올린다
    store.set_access("a@b.com", affiliation="CAEG", grants=["plat:stepforge"])
    assert store.get("a@b.com")["grants"] == ["plat:stepforge"], "쓰기 뒤에도 옛 행을 돌려줬다"
    # 캐시가 준 dict 를 호출부가 고쳐도 다음 조회가 오염되면 안 된다.
    row = store.get("a@b.com")
    row["grants"].append("plat:oops")
    assert store.get("a@b.com")["grants"] == ["plat:stepforge"]


def test_쓰기는_모두_commit_헬퍼를_지난다():
    """`self._conn.commit()` 을 직접 부르는 쓰기가 생기면 행 캐시가 낡은 권한을 들고 있게 된다.
    잊기 쉬운 자리라 코드로 대조한다(잊었을 때 증상이 '가끔 옛 권한'이라 추적이 어렵다)."""
    from pathlib import Path
    src = Path(__file__).resolve().parents[1] / "app" / "auth" / "user_store.py"
    body = src.read_text(encoding="utf-8")
    direct = [ln for ln in body.splitlines()
              if "self._conn.commit()" in ln and not ln.lstrip().startswith("#")
              and '"""' not in ln and "`" not in ln]
    # _commit 안의 한 줄만 허용
    assert len(direct) == 1, f"_commit 을 거치지 않는 commit 이 있다: {direct}"


def test_원장에만_관리자여도_관리자_검사를_통과한다():
    """`compute` 는 "로그인 값이나 원장 값 어느 쪽이든" 관리자로 인정한다고 적어 놨는데,
    `with_entitlements` 가 들어온 그룹만 되살려 **원장에만 관리자인 사람**은
    `portal-admin` 을 잃었다. 기능 키는 전부 받으면서 관리자 검사는 못 통과하는,
    앞뒤 안 맞는 상태다 — 게다가 **막히는 쪽**이라 조용하다."""
    from app.access.policy import (ADMIN_GROUP, AccessPolicy, compute,
                                   with_entitlements)
    from app.config import Settings

    pol = AccessPolicy(Settings()).get()
    e = compute(pol, groups=[], row={"groups": [ADMIN_GROUP]})
    assert e.is_admin is True
    assert ADMIN_GROUP in with_entitlements([], e)

    # 관리자가 아니면 붙지 않는다 — 이 짝이 없으면 위 검사는 "항상 붙인다" 로도 통과한다
    e2 = compute(pol, groups=[], row={"grants": []})
    assert e2.is_admin is False
    assert ADMIN_GROUP not in with_entitlements([], e2)


def test_정지된_계정은_세션도_PAT_도_막힌다(client):
    """⚠ `status` 를 인증 판단에 쓰는 자리가 백엔드 전체에서 **로컬 비밀번호 경로 하나**
    뿐이었다. SSO 콜백·기존 세션·`/auth/refresh`·PAT 은 아무도 안 봐서, 계정을 정지해도
    전부 그대로 돌았다 — 살아 있는 박스는 `AUTH_PROVIDER=oidc` 라 **실제로 쓰이는 경로가
    뚫린 쪽**이었다. 정지된 관리자는 `portal-admin` 까지 유지했다(6차 감사).
    """
    _setup_users(client)
    h = _login(client, "user@corp.com")
    assert client.get("/auth/me").status_code == 200        # 정지 전에는 된다
    sess = client.cookies.get("hwax_session")              # 그 사람이 들고 있는 세션

    hb = _login(client, "boss@corp.com")
    assert client.post("/auth/local/users/user@corp.com/status",
                       json={"status": "disabled"}, headers=hb).status_code == 200

    # 다시 로그인하려 해도 막히고(원래 되던 것), **이미 들고 있던 세션도** 막힌다.
    assert client.post("/auth/local/login",
                       json={"email": "user@corp.com",
                             "password": "pw123456"}).status_code == 401
    client.cookies.clear()
    r = client.get("/auth/me", cookies={"hwax_session": sess})
    assert r.status_code == 403 and "정지" in r.text, f"{r.status_code} {r.text[:120]}"

    # 되살리면 다시 된다 — 정지가 영구 차단이 아니다
    hb = _login(client, "boss@corp.com")
    assert client.post("/auth/local/users/user@corp.com/status",
                       json={"status": "active"}, headers=hb).status_code == 200
    assert _login(client, "user@corp.com") and client.get("/auth/me").status_code == 200


def test_userinfo_가_검증된_id_token_을_못_덮는다():
    """userinfo 는 **서명이 없다.** OIDC Core §5.3.2 는 그 응답의 `sub` 를 id_token 의
    `sub` 와 대조하라고 한다 — 없으면 다른 주체의 프로필로 로그인시킬 수 있다.
    그리고 병합 순서가 `{**claims, **info}` 라 **서명 없는 값이 서명된 값을 덮었다**.
    """
    import inspect

    from app.auth import oidc_provider as O

    # 주석에도 같은 문구가 나오므로 **코드 줄만** 센다
    code = "\n".join(ln for ln in inspect.getsource(O).splitlines()
                     if not ln.strip().startswith("#"))
    assert "merged = {**info, **claims}" in code, "검증된 claims 가 이기지 않는다"
    assert "merged = {**claims, **info}" not in code
    assert 'info.get("sub")' in code and 'claims.get("sub")' in code, "sub 대조가 없다"


def test_RA_토큰_신원_결속이_fail_open_이_아니다():
    """`if ra_email and …` 이면 RA 가 이메일을 안 줄 때 검사가 **통째로 사라진다**.
    신원 결속에서 '모르겠다' 는 '맞다' 가 아니다 — 남의 토큰을 등록하면 그 사람 명의로
    보고서가 쌓인다(오귀속)."""
    import inspect

    from app.auth.routes import connections as C

    src = inspect.getsource(C)
    assert "if not ra_email:" in src, "이메일이 없을 때 거절하지 않는다"
    assert "if ra_email and ra_email !=" not in src


def test_정지는_게이트웨이_경로까지_막고_PAT_도_죽인다(client):
    """6차는 정지 검사를 포털 `deps.entitled` 에만 넣었다. 그런데 게이트웨이는
    `/internal/access/entitlements` 를 읽고, 그건 `compute()` 를 지나는데 `compute` 는
    `status` 를 아예 안 봤다 — 정지 계정 PAT 로 **MCP·REST 둘 다 200** 이었다(실측).
    그리고 정지가 **PAT 을 폐기하지 않아** 서명 자체는 계속 유효했다(7차 감사)."""
    from app.access.policy import ADMIN_GROUP, AccessPolicy, compute
    from app.config import Settings

    pol = AccessPolicy(Settings()).get()
    # ① 권한 계산의 **유일한 자리**에서 막힌다 — 포털도 게이트웨이도 여기를 지난다
    e = compute(pol, groups=[], row={"status": "disabled", "groups": [ADMIN_GROUP]})
    assert e.keys == set() and e.is_admin is False, "정지된 관리자가 권한을 유지했다"
    assert compute(pol, groups=[], row={"status": "active", "grants": ["*"]}).keys

    # ② 정지하면 그 사람 PAT 이 폐기된다
    _setup_users(client)
    hb0 = _login(client, "boss@corp.com")
    assert client.patch("/auth/access/users/user@corp.com",
                        json={"grants": ["feat:api-token"]}, headers=hb0).status_code == 200
    h = _login(client, "user@corp.com")
    r = client.post("/auth/pat", json={"name": "t", "audiences": ["mcp-gateway"],
                                       "ttl_days": 30}, headers=h)
    assert r.status_code in (200, 201), r.text
    jti = r.json().get("jti") or r.json().get("id")
    ts = client.app.state.token_store
    assert jti not in set(ts.revoked_jtis())

    hb = _login(client, "boss@corp.com")
    got = client.post("/auth/local/users/user@corp.com/status",
                      json={"status": "disabled"}, headers=hb)
    assert got.status_code == 200 and got.json()["pats_revoked"] >= 1, got.text
    assert jti in set(ts.revoked_jtis()), "정지했는데 PAT 이 살아 있다"


def test_access_rows_say_whether_a_pat_opens_tools_there(client):
    """TokenPage 의 '이 토큰으로 지금 열리는 플랫폼' — 게이트웨이 백엔드가 딸린 항목만 센다.
    타일만 있는 플랫폼(HEAXHub 허브)은 토큰과 무관하다."""
    _setup_users(client)
    _login(client, "boss@corp.com")          # 관리자 — 전부 allowed 지만 tools 는 권한과 무관한 사실이다
    table = client.get("/auth/access").json()
    plats = {r["key"]: r for r in table["platforms"]}
    assert plats["plat:smarttwin"]["tools"] is True
    assert plats["plat:heaxhub"]["tools"] is False


def test_플랫폼_줄에_설명이_없으면_그_앱_타일의_소개를_빌린다(client):
    """권한 표의 플랫폼 줄이 이름만 있어 무엇을 요청하는지 알 수 없었다(docs/ui-refresh 단계 4). access.yaml 의 desc 가 우선이다."""
    _setup_users(client)
    _login(client, "boss@corp.com")
    rows = {r["key"]: r for r in client.get("/auth/access").json()["platforms"]}
    # 소개는 카탈로그 전체에서 빌린다 — 이 박스에서 숨긴 타일(라우트 없는 aireadyportal)의 플랫폼 줄에도 설명은 있다.
    # 보이는 타일(/systems)로 견주면 그 타일이 숨는 박스에서만 이 시험이 깨진다.
    tiles = {s.id: s for s in app.state.catalog.all()}
    pol = _policy()
    for item in pol.items:
        if item.kind != "platform" or item.key not in rows:
            continue
        tile = next((tiles[s] for s in item.systems if s in tiles and tiles[s].tagline), None)
        want = item.desc or (tile.tagline if tile else "")
        assert rows[item.key]["desc"] == want, item.key
    assert any(r["desc"] for r in rows.values()), "소개를 빌린 줄이 하나도 없다 — 시험이 비었다"
