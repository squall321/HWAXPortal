# 준비 중 포지 타일을 박스 파일에 더하는 스크립트와, 그 타일이 주소가 생기면 저절로 열리는지 본다.
import json
import logging
import os
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

from app.catalog.registry import CatalogRegistry

ROOT = Path(__file__).resolve().parents[2]


class _Settings:
    catalog_path, routes_path = "systems.yaml", "routes.env"

    def __init__(self, base):
        self.base = base

    def resolve(self, p):
        return str(self.base / p)


def _run(base, *args):
    return subprocess.run([sys.executable, str(ROOT / "infra/scripts/forge-coming-tiles.py"), *args], capture_output=True, text=True,
                          env={**os.environ, "HWAX_PORTAL_CONFIG": str(base)}, timeout=60)


def test_준비_중_타일은_박스_파일에만_더하고_주소가_생기면_열린다(tmp_path, caplog):
    shutil.copy(ROOT / "backend/config/systems.yaml", tmp_path)
    (tmp_path / "routes.env").write_text("")
    local = tmp_path / "systems.local.yaml"
    local.write_text('packageforge: {name: PackageForge, hide_unless_routed: true}\ncameraforge: {name: 손으로 고친 이름, status: coming_soon}')
    before = local.read_text()
    assert _run(tmp_path).returncode == 0 and local.read_text() == before, "--apply 가 없으면 바꾸지 않는다"
    assert not (tmp_path / "access.local.yaml").exists()
    r = _run(tmp_path, "--apply")
    assert r.returncode == 0, r.stdout + r.stderr
    got = yaml.safe_load(local.read_text())
    assert got["cameraforge"]["name"] == "손으로 고친 이름" and got["packageforge"]["hide_unless_routed"] is True
    assert len(got) == 9 and "더할 것이 없다" in _run(tmp_path, "--apply").stdout and yaml.safe_load(local.read_text()) == got
    with caplog.at_level(logging.WARNING):
        reg = CatalogRegistry(_Settings(tmp_path))
    coming = [i for i in got if i != "packageforge"]
    assert all(reg.get(i).status == "coming_soon" and reg.get(i).enabled for i in coming)
    assert not [r for r in caplog.records if any(i in r.getMessage() for i in coming)], "스스로 준비 중이라 적은 타일에 주소를 적으라고 하지 않는다"
    (tmp_path / "routes.local.env").write_text("speakerforge=http://127.0.0.1:8756/\n")
    reg.reload()
    assert (reg.get("speakerforge").status, reg.get("speakerforge").integration_type) == ("available", "proxy")
    assert reg.get("powerforge").status == "coming_soon"


def test_권한표에도_적어_허가_없는_사람에게_보이지_않는다(tmp_path):
    shutil.copy(ROOT / "backend/config/systems.yaml", tmp_path)
    ids = ["powerforge", "displayforge", "cameraforge", "actuatorforge", "speakerforge", "sensorforge", "shieldingforge", "performanceforge"]
    row = lambda i, n: {"id": i, "label": n, "systems": [i], "gateway": [i]}      # 앱의 register_hwax.py 가 견주는 꼴 그대로
    old = row("packageforge", "PackageForge")
    for k, text in enumerate(["", "# 손으로 쓴 주석\nplatforms:\n  - " + json.dumps(old) + "\nother: 1   # 남는다\n",
                              "platforms: []\nother: 1\n", "platforms:\n- " + json.dumps(old) + "\n- " + json.dumps(row("cameraforge", "CameraForge"))]):
        base = tmp_path / str(k)
        base.mkdir()
        shutil.copy(ROOT / "backend/config/systems.yaml", base)
        access = base / "access.local.yaml"
        if text:
            access.write_text(text)
        r = _run(base, "--apply")
        assert r.returncode == 0, r.stdout + r.stderr
        got = yaml.safe_load(access.read_text())
        rows = {x["id"]: x for x in got["platforms"]}
        assert len(rows) == len(got["platforms"]) and set(ids) <= set(rows)
        assert rows["cameraforge"] == row("cameraforge", "CameraForge")
        assert ("packageforge" in rows) == ("PackageForge" in text) and got.get("other") == (yaml.safe_load(text) or {}).get("other")
        assert ("# 손으로 쓴 주석" in access.read_text()) == ("주석" in text)
        kept = access.read_text()
        assert "더할 것이 없다" in _run(base, "--apply").stdout and access.read_text() == kept
