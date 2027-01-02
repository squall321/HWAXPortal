# 격리된 배포 설정과 가상 HTTP 응답으로 하우징포지 비노출 진단을 검증한다.
import json
import runpy
from pathlib import Path
from unittest.mock import MagicMock

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "infra/scripts/check-housingforge.py"
RELEASE = "HousingForge-01234567-89abcdef-portal"


@pytest.fixture
def portal(tmp_path, monkeypatch):
    root = tmp_path / "HWAXPortal"
    config = root / "backend/config"
    config.mkdir(parents=True)
    (config / "systems.yaml").write_text(
        "systems: [{id: housingforge, integration_type: proxy, status: available}]"
    )
    (config / "access.yaml").write_text(
        "platforms: [{id: stepforge, systems: [stepforge, housingforge]}]"
    )
    scripts = root / "infra/scripts"
    scripts.mkdir(parents=True)
    (scripts / "deploy-housingforge.sh").write_text(f"release={RELEASE}\n")
    current = tmp_path / "HousingForge/.data/hwax/current"
    (current.parent / RELEASE).mkdir(parents=True)
    current.symlink_to(RELEASE)
    monkeypatch.setenv("PORTAL_DIR", str(root))
    for key in ("HF_DIR", "HOUSINGFORGE_ENABLED", "NO_RESTART"):
        monkeypatch.delenv(key, raising=False)
    main = runpy.run_path(str(SCRIPT))["main"]
    (config / "routes.local.env").write_text(main.__globals__["ROUTE"] + "\n")
    client = MagicMock()
    response = client.return_value.getresponse.return_value
    response.status = 200
    response.read.return_value = json.dumps(
        {"service": "housingforge", "status": "ok", "release": RELEASE}
    )
    monkeypatch.setitem(main.__globals__, "HTTPConnection", client)
    return main, config, current, client, response


def test_path_and_grant(portal, capsys):
    main, _, _, client, _ = portal
    assert main() == 0
    assert "개별 계정은 조회하지" in capsys.readouterr().out
    assert [c.args for c in client.call_args_list] == [("127.0.0.1", 8759), ("127.0.0.1", 8088)]
    assert [c.args for c in client.return_value.request.call_args_list] == [
        ("GET", "/api/health"), ("GET", "/housingforge/api/health")
    ]


@pytest.mark.parametrize(("file", "content", "reason"), [
    ("routes.local.env", "", "누락"),
    ("routes.local.env", "housingforge=http://private.invalid/", "대상 불일치"),
    ("systems.yaml", "systems: []", "등록 확인 필요"),
    ("access.local.yaml", "platforms: [{id: stepforge, systems: [stepforge]}]", "권한표"),
])
def test_invisible(portal, capsys, file, content, reason):
    main, config, _, client, _ = portal
    (config / file).write_text(content)
    assert main() == 1
    out = capsys.readouterr().out
    assert reason in out and "private" not in out
    if file.startswith("routes"):
        assert client.call_count == 1


def test_install_and_disabled(portal, monkeypatch, capsys):
    main, _, current, _, _ = portal
    current.unlink()
    monkeypatch.setenv("NO_RESTART", "1")
    assert main() == 1
    out = capsys.readouterr().out
    assert "NO_RESTART" in out and "설치 확인 불가" in out


def test_frontend_fallback_and_redirect(portal, capsys):
    main, _, _, client, response = portal
    response.read.side_effect = [response.read.return_value, b"<html>private</html>"]
    assert main() == 1
    assert "상태 JSON 아님" in capsys.readouterr().out
    response.status = 302
    assert main() == 1
    assert client.call_count == 4 and "HTTP 302" in capsys.readouterr().out


def test_version_mismatch_and_safe_failure(portal, capsys):
    main, config, _, _, response = portal
    response.read.return_value = response.read.return_value.replace("01234567", "01234568")
    assert main() == 1
    assert "01234568" in capsys.readouterr().out
    (config / "access.local.yaml").write_text("platforms: [private")
    assert main() == 2
    assert "private" not in capsys.readouterr().out
