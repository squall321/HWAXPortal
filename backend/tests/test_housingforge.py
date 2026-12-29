# 기구 검토 타일의 기존 권한 적용과 자동 설치 조건, 잘못된 실행본 차단을 검사한다.
import os
import subprocess
from types import SimpleNamespace

from app.main import app
from tests.test_hub_app_tiles import _login, portal  # noqa: F401
from tests.test_packageforge_deploy import DEPLOY, SCRIPTS, run_block


def test_housing_tile_requires_route_and_step_grant(portal, tmp_path):
    c = portal
    _login(c, "boss@corp.com")
    assert c.get("/systems/housingforge").status_code == 404
    (tmp_path / "routes.local.env").write_text("housingforge=http://127.0.0.1:8759/\n")
    app.state.catalog.reload()
    _login(c, "user@corp.com")
    assert c.get("/systems/housingforge").status_code == 404
    h = _login(c, "boss@corp.com")
    assert c.patch("/auth/access/users/user@corp.com", json={"grants":["plat:stepforge"]}, headers=h).is_success
    _login(c, "user@corp.com")
    tile = c.get("/systems/housingforge").raise_for_status().json()
    assert tile["integration_type"] == "proxy" and tile["status"] == "available" and tile["url"] is None


def test_housing_auto_install(tmp_path):
    forge = SimpleNamespace(id="housingforge", dir="HF_DIR")
    scripts = tmp_path / "HWAXPortal/infra/scripts"
    scripts.mkdir(parents=True)
    (scripts / "deploy-housingforge.sh").write_text('echo "INSTALL $HF_DIR $HF_PORTAL_PORT"\n')
    (scripts.parent / ".env").write_text("PORTAL_PORT=8877\n")
    for env in ({"HOST_TEST":"cae00"}, {"HOUSINGFORGE_ENABLED":"1"}):
        result = run_block(tmp_path, forge, DEPLOY, **env)
        assert result.returncode == 0 and f"INSTALL {tmp_path}/HousingForge 8877" in result.stdout
        assert "PROBE http://127.0.0.1:8759/api/health" in result.stdout
    for env in ({}, {"HOST_TEST":"cae00","HOUSINGFORGE_ENABLED":"0"}, {"HOST_TEST":"cae00","RESTART":"1"}):
        result = run_block(tmp_path, forge, DEPLOY, **env)
        assert result.returncode == 0 and result.stdout.strip() == "OFF"
    assert DEPLOY.index("if want housingforge;") < DEPLOY.index("if want portal;")


def test_corrupt_archive_cannot_switch_or_register(tmp_path):
    portal_dir = tmp_path / "HWAXPortal"
    routes = portal_dir / "backend/config/routes.local.env"
    routes.parent.mkdir(parents=True)
    routes.write_text("# local\n")
    store = tmp_path / "HousingForge/.data/hwax"
    (store / "old").mkdir(parents=True)
    (store / "current").symlink_to("old")
    tool = tmp_path / "rclone"
    tool.write_text('#!/bin/bash\n# 검증 실패용 사본을 만든다.\necho broken >"$3"\n')
    tool.chmod(0o700)
    result = subprocess.run(["bash", SCRIPTS / "deploy-housingforge.sh"], capture_output=True,
                            env={"PATH":os.environ["PATH"], "HF_DIR":str(tmp_path / "HousingForge"),
                                 "HWAX_PORTAL_DIR":str(portal_dir), "RCLONE_REMOTE":"Demo", "RCLONE_BIN":str(tool)})
    assert result.returncode and b"FAILED" in result.stdout
    assert routes.read_text() == "# local\n" and (store / "current").resolve() == store / "old"
