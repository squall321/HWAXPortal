# 운영 갱신과 분리된 11종 검토판의 반입, 실패 보존, 재검증과 자원 제한을 검사한다.
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "infra/scripts"
spec = importlib.util.spec_from_file_location("forge_review", SCRIPTS / "forge_review.py")
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)


@pytest.fixture
def mirror(tmp_path, monkeypatch):
    apps = {name: {"commit": name, "files": {}} for name in review.APPS}
    geo = {"commit": "precision", "folder": "StepForge-geometry", "parent": "StepForge", "files": {}}
    data = json.dumps(dict(version=review.VERSION, apps=apps, geometry=geo, branch="review")).encode()
    monkeypatch.setattr(review, "PIN", hashlib.sha256(data).hexdigest())
    actions = []

    def receive(path, target, *opts):
        if not path:
            (target / review.MANIFEST).write_bytes(data)
        else:
            target.mkdir()
        actions.append(("copy", path))

    def smoke(name, source, bundle, core, commit):
        actions.append((name, commit, bundle.name))

    monkeypatch.setattr(review, "capacity", lambda: None)
    monkeypatch.setattr(review, "receive", receive)
    monkeypatch.setattr(review, "check_source", lambda *args: None)
    monkeypatch.setattr(review, "smoke", smoke)
    return actions


def test_all_and_offline_verify(tmp_path, mirror):
    review.update(tmp_path, False)
    assert (tmp_path / "current").is_symlink()
    checks = [x for x in mirror if x[0] != "copy"]
    assert checks[0] == ("StepForge", "precision", "StepForge-geometry")
    assert len(checks) == len(set(x[0] for x in checks)) == 11
    for verify in (True, False):
        mirror.clear()
        review.update(tmp_path, verify)
        assert mirror == checks


def test_last_failure_never_publishes(tmp_path, monkeypatch, mirror):
    (tmp_path / "prior").mkdir()
    current = tmp_path / "current"
    current.symlink_to("prior")

    def fail_last(name, *_):
        if name == review.APPS[-1]:
            raise ValueError("last app")

    monkeypatch.setattr(review, "smoke", fail_last)
    with pytest.raises(ValueError, match="last app"):
        review.update(tmp_path, False)
    assert current.resolve() == tmp_path / "prior"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["current", "prior"]


def test_bad_manifest_stops_before_code(tmp_path, mirror, monkeypatch):
    monkeypatch.setattr(review, "PIN", "0" * 64)
    with pytest.raises(ValueError, match="목록 지문"):
        review.update(tmp_path, False)
    assert mirror == [("copy", "")]
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("change", ["missing", "same_size", "extra", "link"])
def test_bundle_rejects_changes(tmp_path, change):
    path = tmp_path / "app.sif"
    path.write_bytes(b"ok")
    files = {path.name: {"bytes": 2, "sha256": review.digest(path)}}
    if change == "missing":
        path.unlink()
    elif change == "same_size":
        path.write_bytes(b"no")
    elif change == "extra":
        (tmp_path / "other").touch()
    else:
        path.unlink()
        path.symlink_to("missing")
    with pytest.raises(ValueError):
        review.check_bundle(tmp_path, files, False)


@pytest.mark.parametrize("kb,pressure", [(24 * 1024**2 - 1, 0), (24 * 1024**2, 5)])
def test_pressure_defers(monkeypatch, kb, pressure):
    def read(path):
        if path.name == "meminfo":
            return f"MemAvailable: {kb} kB"
        return f"full avg10={pressure} avg60=0"

    monkeypatch.setattr(Path, "read_text", read)
    with pytest.raises(review.Deferred):
        review.capacity()


def test_front_door_isolated(tmp_path):
    # 회귀 시에도 운영 갱신 본문으로 진입하지 않도록 인자와 잠금 부분만 복사한다.
    scripts = tmp_path / "portal/infra/scripts"
    scripts.mkdir(parents=True)
    (scripts / "lib").symlink_to(SCRIPTS / "lib")
    (scripts / "forge_review.py").symlink_to(SCRIPTS / "forge_review.py")
    script = scripts / "update-all.sh"
    header, marker, _ = (SCRIPTS / "update-all.sh").read_text().partition("# ── 0) git 자격증명")
    assert marker
    script.write_text(header + "\nexit 98\n")
    env = dict(os.environ, HOME=str(tmp_path), HWAX_LOCK_DIR=str(tmp_path), GIT_CONFIG_GLOBAL="/dev/null")
    for args in (["--forge11", "--with-ste"], ["--with-ste", "--forge11"], ["--forge11-bad"],
                 ["--forge11", "--verify", "--help"], ["--forge11", "--help"]):
        result = subprocess.run(["bash", script, *args],
                                env=env, capture_output=True, text=True, timeout=10)
        assert result.returncode == (0 if args == ["--forge11", "--help"] else 2), result
        assert "--forge11" in result.stdout + result.stderr
    assert not (tmp_path / ".gitconfig").exists()
    assert not (tmp_path / ".local").exists()


def test_shared_store_busy(tmp_path, monkeypatch):
    monkeypatch.setattr(review, "limit_resources", lambda: None)
    monkeypatch.setattr(review, "capacity", lambda: None)
    monkeypatch.setattr(review.sys, "argv", ["forge_review.py"])
    monkeypatch.setenv("HWAX_FORGE_REVIEW_DIR", str(tmp_path))
    with (tmp_path / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with pytest.raises(review.Deferred):
            review.main()
    assert not (tmp_path / "current").exists()
