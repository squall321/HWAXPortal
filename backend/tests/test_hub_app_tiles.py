# 허브 아래 앱의 타일(StepForge · DynaForge) — 허브로 로그인한 뒤 앱 화면(landing)으로 가고, 앱마다의 권한으로 보인다(docs/forge-rollout)
"""허브의 로그인 콜백은 늘 허브 첫 화면으로 보낸다. 그래서 타일에 갈 곳(landing)이 없으면 'StepForge' 를 눌렀는데 허브가 열린다.
여기서 고정하는 것 — 진입 토큰은 허브 청중으로 허브 콜백에 가고, 갈 곳은 그 앱의 경로이며, 화면은 로그인이 끝난 뒤에만 그리로 간다.
"""
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import jwt
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.access.policy import AccessPolicy, load_raw, parse_policy
from app.auth.user_store import UserStore
from app.catalog.registry import CatalogRegistry
from app.config import Settings, get_settings
from app.main import app
from app.schemas.system import LinkedSystem
from tests.test_front_window_payload import _node

_ROOT = Path(__file__).resolve().parents[2]
_CONFIG = _ROOT / "backend" / "config"
_FE = _ROOT / "frontend"
_HUB = "/heax-hub/api/v1/auth/portal-callback"
_LANDING = {"stepforge": "/apps/step_forge/", "dynaforge": "/apps/kooremapper/"}
_front = pytest.mark.skipif(not (_FE / "node_modules/typescript").exists() or not shutil.which("node"),
                            reason="frontend node_modules(typescript) 또는 node 가 없다")


def _login(c, email):
    r = c.post("/auth/local/login", json={"email": email, "password": "pw123456"})
    assert r.status_code == 200, r.text
    return {"X-CSRF-Token": c.cookies.get("hwax_csrf")}


@pytest.fixture()
def portal(tmp_path):
    """추적된 표만 쓰는 임시 박스 — 이 박스의 local 파일에 기대지 않는다."""
    for name in ("systems.yaml", "access.yaml", "routes.env"):
        shutil.copy(_CONFIG / name, tmp_path / name)
    s = Settings(_env_file=None, user_store_path=str(tmp_path / "users.sqlite"), local_bootstrap_admins="boss@corp.com",
                 catalog_path=str(tmp_path / "systems.yaml"), routes_path=str(tmp_path / "routes.env"),
                 access_path=str(tmp_path / "access.yaml"))
    app.dependency_overrides[get_settings] = lambda: s
    from app.auth.routes.local import _rl
    _rl.clear()
    with TestClient(app) as c:
        keep = (app.state.user_store, app.state.access, app.state.catalog)
        app.state.user_store, app.state.access, app.state.catalog = UserStore(s), AccessPolicy(s), CatalogRegistry(s)
        for email in ("boss@corp.com", "user@corp.com"):
            c.post("/auth/local/signup", json={"email": email, "name": email.split("@")[0], "password": "pw123456"})
        h = _login(c, "boss@corp.com")
        assert c.post("/auth/local/users/user@corp.com/approve", json={"groups": []}, headers=h).status_code == 200
        yield c
        app.state.user_store, app.state.access, app.state.catalog = keep
    app.dependency_overrides.pop(get_settings, None)


@pytest.mark.parametrize("tile", sorted(_LANDING))
def test_그_앱의_권한이_있는_사람에게만_보이고_허브로_로그인한_뒤_앱으로_간다(portal, tile):
    c, other = portal, next(t for t in _LANDING if t != tile)
    h = _login(c, "user@corp.com")
    assert c.get("/systems").json() == [] and c.post(f"/systems/{tile}/launch", headers=h).status_code == 404

    ha = _login(c, "boss@corp.com")
    assert c.patch("/auth/access/users/user@corp.com", json={"grants": [f"plat:{tile}"]}, headers=ha).status_code == 200
    h = _login(c, "user@corp.com")
    (row,) = c.get("/systems").json()
    assert (row["id"], row["status"], row["url"]) == (tile, "available", None)
    assert c.post(f"/systems/{other}/launch", headers=h).status_code == 404, "다른 포지의 권한까지 딸려 오지 않는다"

    body = c.post(f"/systems/{tile}/launch", headers=h).json()
    assert (body["mode"], body["action"], body["landing"]) == ("auto_post", _HUB, _LANDING[tile])
    claims = jwt.decode(body["fields"]["token"], options={"verify_signature": False})
    assert (claims["aud"], claims["email"]) == ("heax-hub", "user@corp.com")


def test_다른_핸드오프_타일은_갈_곳을_따로_말하지_않는다(portal):
    h = _login(portal, "boss@corp.com")
    for tile in ("heax-hub", "signalforge", "hwax-risk"):
        assert portal.post(f"/systems/{tile}/launch", headers=h).json()["landing"] is None, tile


def test_갈_곳은_같은_출처의_경로만_핸드오프_타일에만():
    base = {"id": "x", "name": "X", "integration_type": "jwt-handoff", "audience": "heax-hub", "url": _HUB}
    assert LinkedSystem(**base, landing="/apps/x/").landing == "/apps/x/"
    for bad in ("https://evil.example/", "//evil.example/", "/\\evil.example", "javascript:alert(1)", "apps/x/", ""):
        with pytest.raises(ValidationError):
            LinkedSystem(**base, landing=bad)
    for kind in ({"integration_type": "proxy"}, {"handoff_mode": "redirect"}):
        with pytest.raises(ValidationError):
            LinkedSystem(**{**base, **kind}, landing="/apps/x/")


def test_권한_표의_게이트웨이_키는_그대로다():
    """타일만 더한다 — 키가 바뀌면 이미 허가받은 사람의 MCP 가 끊긴다."""
    pol = parse_policy(load_raw(_CONFIG / "access.yaml"))
    for tile, gw in (("stepforge", "heax-step_forge"), ("dynaforge", "heax-kooremapper_mcp")):
        assert pol.system_key(tile) == f"plat:{tile}" and pol.gateway_policy()[gw] == [f"plat:{tile}"]


@_front
def test_로그인이_끝나야_앱으로_가고_실패하면_말한다():
    got = _node(["api/launch.api.ts"], """
      const { signInForLanding } = require('./api/launch.api.js');
      const p = { mode: 'auto_post', action: input.action, fields: { token: 'T&=1' }, url: null, landing: '/apps/x/' };
      (async () => {
        const calls = [];
        global.fetch = async (u, o) => { calls.push([u, o.method, String(o.body), o.credentials]); return { ok: true, status: 200 }; };
        await signInForLanding(p);
        global.fetch = async () => ({ ok: false, status: 502 });
        let err = null; try { await signInForLanding(p); } catch (e) { err = e.message; }
        out({ calls, err });
      })();""", {"action": _HUB})
    assert got["calls"] == [[_HUB, "POST", "token=T%26%3D1", "same-origin"]]
    assert got["err"] and "502" in got["err"]
    page = (_FE / "src/pages/LaunchPage.tsx").read_text(encoding="utf-8")
    assert re.search(r"if \(p\.landing\) \{\s+await signInForLanding\(p\);\s+window\.location\.replace\(p\.landing\);\s+\} else if", page), \
        "로그인을 기다린 뒤에 간다"


@_front
def test_포지마다_제_로고가_있다(tmp_path):
    """설치된 박스에서만 생기는 타일(PackageForge 등)도 로고는 화면 코드에 있다 — 없으면 모두 같은 동그라미가 된다."""
    r = subprocess.run([str(_FE / "node_modules/.bin/tsc"), str(_FE / "src/components/catalog/PlatformLogo.tsx"), "--outDir",
                        str(tmp_path), "--module", "commonjs", "--target", "es2019", "--jsx", "react-jsx", "--skipLibCheck"],
                       capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stdout + r.stderr
    (tmp_path / "draw.cjs").write_text(
        "const { renderToStaticMarkup } = require('react-dom/server');\nconst { createElement } = require('react');\n"
        "const { PlatformLogo } = require('./PlatformLogo.js');\n"
        "process.stdout.write(JSON.stringify(process.argv.slice(2).map(id => renderToStaticMarkup(createElement(PlatformLogo, { id })))));\n")
    ids = ["no-such-tile", *_LANDING, "packageforge", "interconnectforge", "thermalforge", "magneticsforge", "batteryforge", "pcbforge", "dropforge",
           "computerforge", "siliconforge", "virtualdeviceforge", "powerforge", "displayforge", "cameraforge", "actuatorforge", "speakerforge", "sensorforge", "shieldingforge"]
    r = subprocess.run(["node", "draw.cjs", *ids], cwd=str(tmp_path), capture_output=True, text=True, timeout=120,
                       env={**os.environ, "NODE_PATH": str(_FE / "node_modules")})
    assert r.returncode == 0, r.stdout + r.stderr
    assert len(set(json.loads(r.stdout))) == len(ids)
