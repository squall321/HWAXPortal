# 신규 포지의 사용자별 접근과 내부 경로 및 준비 상태를 검사한다.
import pytest
from tests.test_hub_app_tiles import _login
from tests.test_hub_app_tiles import portal as hub_portal

from app.main import app

portal = hub_portal


def _grant(c, *grants):
    h = _login(c, "boss@corp.com")
    result = c.patch("/auth/access/users/user@corp.com", json={"grants": list(grants)}, headers=h)
    result.raise_for_status()
    _login(c, "user@corp.com")


def test_layout_needs_housing_route_and_grant(portal, tmp_path):
    c = portal
    routes = tmp_path / "routes.local.env"
    (tmp_path / "systems.local.yaml").write_text("layoutforge: {url: 'http://127.0.0.1:9999/'}\n")
    routes.write_text("layoutforge=http://127.0.0.1:9999/\n")
    app.state.catalog.reload()
    _login(c, "boss@corp.com")
    assert c.get("/systems/layoutforge").status_code == 404
    routes.write_text("housingforge=http://127.0.0.1:8759/\n")
    app.state.catalog.reload()
    _login(c, "user@corp.com")
    for name in ("layoutforge", "docforge", "humanforge", "sceneforge"):
        assert c.get(f"/systems/{name}").status_code == 404
    _grant(c, "plat:stepforge")
    assert c.get("/systems/layoutforge").json()["url"] == "/housingforge/?layout=1"
    assert c.get("/systems/housingforge").json()["status"] == "available"


def test_human_and_scene_grants_are_separate(portal, tmp_path):
    c = portal
    _grant(c, "plat:sceneforge")
    assert c.get("/systems/sceneforge").json()["url"] == "/sceneforge-view"
    assert c.get("/systems/humanforge").status_code == 404
    _grant(c, "plat:humanforge")
    assert c.get("/systems/sceneforge").status_code == 404
    assert c.get("/systems/humanforge").json()["status"] == "coming_soon"
    (tmp_path / "routes.local.env").write_text("humanforge=http://127.0.0.1:18761/\n")
    app.state.catalog.reload()
    tile = c.get("/systems/humanforge").json()
    assert tile["status"] == "available"
    assert tile["integration_type"] == "proxy" and tile["url"] is None


@pytest.mark.parametrize("missing", ["plat:reportarchive", "feat:upload", "plat:docforge", None])
def test_docforge_requires_both_apps_and_upload(portal, missing):
    required = ("plat:reportarchive", "feat:upload", "plat:docforge")
    _grant(portal, *(p for p in required if p != missing))
    tile = portal.get("/systems/docforge")
    if missing:
        assert tile.status_code == 404
    else:
        assert tile.json()["url"] == "/?docforge=1"
