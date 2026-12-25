# 임시 배포본으로 PackageForge와 같은 절차로 받는 앱들의 기동 조건과 게이트웨이 등록 감지 및 복구 범위를 검사한다.
import json
import os
import runpy
import shutil
import subprocess
from pathlib import Path

import pytest

INFRA = Path(__file__).resolve().parents[2] / "infra"
UPDATE = (INFRA / "scripts/update-all.sh").read_text()
WITH_MCP = [("packageforge", "PackageForge", "PF_DIR", 8741), ("interconnectforge", "InterconnectForge", "ICF_DIR", 8742),
            ("magneticsforge", "MagneticsForge", "MF_DIR", 8744), ("dropforge", "DropForge", "DF_DIR", 8752),
            ("batteryforge", "BatteryForge", "BTF_DIR", 8751)]
FORGES = [*WITH_MCP, ("thermalforge", "ThermalForge", "TF_DIR", 8743)]


@pytest.fixture
def portal(tmp_path, monkeypatch):
    root = tmp_path / "HWAXPortal"
    (root / "infra/scripts").mkdir(parents=True)
    shutil.copy(INFRA / "services.yaml", root / "infra")
    shutil.copy(INFRA / "scripts/services.py", root / "infra/scripts")
    monkeypatch.setenv("HOME", str(tmp_path))
    for name, _repo, folder, _port in FORGES:
        monkeypatch.delenv(folder, raising=False)
        monkeypatch.delenv(f"{name.upper()}_ENABLED", raising=False)
    return root


@pytest.mark.parametrize(("name", "repo", "folder", "port"), FORGES)
def test_forge_needs_a_deployed_release(portal, monkeypatch, name, repo, folder, port):
    svc = runpy.run_path(str(portal / "infra/scripts/services.py"))
    app, = (item for item in svc["load"]() if item["name"] == name)
    assert (app["health"], app["expect"]) == (f"http://127.0.0.1:{port}/api/health", 200)
    assert app["start"] == "./deploy/hwax/start.sh" and app["stop"] == "./deploy/hwax/stop.sh"
    assert app["update"] is False
    root = portal.parent / repo
    hwax = root / ".data/hwax"
    hwax.mkdir(parents=True)
    assert svc["resolve_dir"](app) == root
    assert not svc["enabled_here"](app)
    (hwax / "current").symlink_to("release")
    monkeypatch.setenv(f"{name.upper()}_ENABLED", "1")
    assert not svc["enabled_here"](app)
    (hwax / "release").mkdir()
    assert svc["enabled_here"](app)
    monkeypatch.setenv(folder, str(portal.parent / "custom"))
    assert not svc["enabled_here"](app)
    (portal.parent / "custom").symlink_to(root, target_is_directory=True)
    assert svc["enabled_here"](app)
    monkeypatch.setenv(f"{name.upper()}_ENABLED", "0")
    assert not svc["enabled_here"](app)


def _block(begin, end):
    pos = UPDATE.index(begin)
    return UPDATE[pos:UPDATE.index(end, pos)]


@pytest.mark.parametrize(("name", "repo", "folder", "port"), WITH_MCP)
@pytest.mark.parametrize("installed,disabled", [(False, False), (True, False), (True, True)])
def test_update_reconciles_after_install_and_recovers_only_enabled_backends(portal, installed, disabled, name, repo, folder, port):
    # 실제 서버나 설정을 읽지 않고 §5의 기대 목록과 다운 분기만 실행한다.
    assert UPDATE.index('"$SELF_REPO/infra/scripts/deploy-all-from-drive.sh"') < UPDATE.index(f"{name.upper()}_EXPECTED=0")
    if installed:
        hwax = portal.parent / repo / ".data/hwax"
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
        f'UP_SVCS=""; case {name} in',
        _block(f"        {name})\n", " ;;\n") + " ;;",
        'esac; echo "recover=$UP_SVCS"',
    ])
    env = {"PATH": os.environ["PATH"], "HOME": str(portal.parent),
           "BEFORE": json.dumps({"backends": base}),
           "AFTER": json.dumps({"backends": {**base, name: False}})}
    if disabled:
        env[f"{name.upper()}_ENABLED"] = "0"
    result = subprocess.run(["bash", "-c", script], cwd=portal, env=env, text=True,
                            capture_output=True, check=True, timeout=20)
    expected = name if installed and not disabled else ""
    assert result.stdout.splitlines() == [f"missing={expected}", "loaded=", f"recover={expected and ' ' + expected}"]


@pytest.mark.parametrize("installed", [False, True])
def test_a_forge_without_mcp_is_only_probed_and_never_expected_in_the_gateway(portal, installed):
    if installed:
        hwax = portal.parent / "ThermalForge/.data/hwax"
        (hwax / "release").mkdir(parents=True)
        (hwax / "current").symlink_to("release")
    script = "\n".join([
        "set -euo pipefail",
        'SVC=service; service() { python3 infra/scripts/services.py "$@"; }; probe() { echo "$2"; }',
        _block("THERMALFORGE_EXPECTED=0", "gw_health()"),
        _block('if [ "${THERMALFORGE_EXPECTED:-0}" = 1 ]; then', "\nfi\n") + "\nfi",
    ])
    result = subprocess.run(["bash", "-c", script], cwd=portal, text=True, capture_output=True, check=True, timeout=20,
                            env={"PATH": os.environ["PATH"], "HOME": str(portal.parent)})
    assert result.stdout.split() == ["http://127.0.0.1:8743/api/health"] * installed
    assert 'want.add("thermalforge")' not in UPDATE
