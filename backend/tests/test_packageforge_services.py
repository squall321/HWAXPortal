# 임시 배포본으로 PackageForge의 기동 조건과 게이트웨이 등록 감지 및 복구 범위를 검사한다.
import json
import os
import runpy
import shutil
import subprocess
from pathlib import Path

import pytest

INFRA = Path(__file__).resolve().parents[2] / "infra"
UPDATE = (INFRA / "scripts/update-all.sh").read_text()


@pytest.fixture
def portal(tmp_path, monkeypatch):
    root = tmp_path / "HWAXPortal"
    (root / "infra/scripts").mkdir(parents=True)
    shutil.copy(INFRA / "services.yaml", root / "infra")
    shutil.copy(INFRA / "scripts/services.py", root / "infra/scripts")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("PF_DIR", raising=False)
    monkeypatch.delenv("PACKAGEFORGE_ENABLED", raising=False)
    return root


def test_packageforge_needs_a_deployed_release(portal, monkeypatch):
    svc = runpy.run_path(str(portal / "infra/scripts/services.py"))
    app, = (item for item in svc["load"]() if item["name"] == "packageforge")
    assert (app["health"], app["expect"]) == ("http://127.0.0.1:8741/api/health", 200)
    assert app["start"] == "./deploy/hwax/start.sh" and app["stop"] == "./deploy/hwax/stop.sh"
    assert app["update"] is False
    root = portal.parent / "PackageForge"
    hwax = root / ".data/hwax"
    hwax.mkdir(parents=True)
    assert svc["resolve_dir"](app) == root
    assert not svc["enabled_here"](app)
    (hwax / "current").symlink_to("release")
    monkeypatch.setenv("PACKAGEFORGE_ENABLED", "1")
    assert not svc["enabled_here"](app)
    (hwax / "release").mkdir()
    assert svc["enabled_here"](app)
    monkeypatch.setenv("PF_DIR", str(portal.parent / "custom"))
    assert not svc["enabled_here"](app)
    (portal.parent / "custom").symlink_to(root, target_is_directory=True)
    assert svc["enabled_here"](app)
    monkeypatch.setenv("PACKAGEFORGE_ENABLED", "0")
    assert not svc["enabled_here"](app)


def _block(begin, end):
    pos = UPDATE.index(begin)
    return UPDATE[pos:UPDATE.index(end, pos)]


@pytest.mark.parametrize("installed,disabled", [(False, False), (True, False), (True, True)])
def test_update_reconciles_after_install_and_recovers_only_enabled_backends(portal, installed, disabled):
    # 실제 서버나 설정을 읽지 않고 §5의 기대 목록과 다운 분기만 실행한다.
    assert UPDATE.index('"$SELF_REPO/infra/scripts/deploy-all-from-drive.sh"') < UPDATE.index("PACKAGEFORGE_EXPECTED=0")
    if installed:
        hwax = portal.parent / "PackageForge/.data/hwax"
        (hwax / "release").mkdir(parents=True)
        (hwax / "current").symlink_to("release")
    base = {"ai-data-hub": True, "signalforge": True, "hwax-deliberation": True}
    script = "\n".join([
        "set -euo pipefail",
        'SVC=service; service() { python3 infra/scripts/services.py "$@"; }',
        'MXWP_UP=0; STE_ROUTED=0; _mcp_generic_expected() { :; }',
        _block("PACKAGEFORGE_EXPECTED=0", "gw_health()"),
        _block("calc_missing() {", "\n}\n") + "\n}",
        'echo "missing=$(calc_missing "$BEFORE")"',
        'echo "loaded=$(calc_missing "$AFTER")"',
        'UP_SVCS=""; case packageforge in',
        _block("        packageforge)\n", " ;;\n") + " ;;",
        'esac; echo "recover=$UP_SVCS"',
    ])
    env = {"PATH": os.environ["PATH"], "HOME": str(portal.parent),
           "BEFORE": json.dumps({"backends": base}),
           "AFTER": json.dumps({"backends": {**base, "packageforge": False}})}
    if disabled:
        env["PACKAGEFORGE_ENABLED"] = "0"
    result = subprocess.run(["bash", "-c", script], cwd=portal, env=env, text=True,
                            capture_output=True, check=True, timeout=20)
    expected = "packageforge" if installed and not disabled else ""
    assert result.stdout.splitlines() == [f"missing={expected}", "loaded=", f"recover={expected and ' ' + expected}"]
