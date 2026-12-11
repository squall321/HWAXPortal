# 공용 서버를 건드리지 않고 PartManager의 빌드·배포 구획과 실패 처리를 검사한다.
import os
import re
import subprocess
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "infra/scripts"
BUILD = (SCRIPTS / "build-all-to-drive.sh").read_text()
DEPLOY = (SCRIPTS / "deploy-all-from-drive.sh").read_text()


def _run_block(src, repo, **env):
    # 배치 전체는 실제 리포를 찾아 초기화하므로 새 구획만 임시 리포에 실행한다.
    start = src.index("if want partmanager; then")
    block = src[start:src.index("\nfi\n", start) + 4]
    script = """
set -euo pipefail
want() { return 0; }
hr() { :; }
ok() { echo "OK"; }
hwax_skip() { echo "OFF"; }
skip() { echo "FAILED"; }
mark_stale() { echo "STALE"; }
""" + block
    return subprocess.run(["bash", "-c", script], text=True, capture_output=True, timeout=15,
                          env={"PATH": os.environ["PATH"], "HOME": str(repo.parent), "PM_DIR": str(repo),
                               "PORTAL_DIR": str(repo.parent / "HWAXPortal"),
                               "RESTART": "0", "REMOTE_ALIAS": "Demo:", "RCLONE_BIN": "/bin/rclone", **env})


def test_update_all_includes_partmanager():
    for src in (BUILD, DEPLOY):
        assert re.search(r'^WANT="\$\{\*:-[^"]*\bpartmanager\b', src, re.M)
        assert 'find_repo "${PM_DIR:-}" PartManager' in src
    assert ' "$SELF_REPO/infra/scripts/deploy-all-from-drive.sh"\n' in (SCRIPTS / "update-all.sh").read_text()
    assert 'probe "partmanager' in DEPLOY and '/api/health' in DEPLOY.split('probe "partmanager')[1]


def test_stack_skips_partmanager_until_configured(tmp_path):
    import runpy

    services = runpy.run_path(str(SCRIPTS / "services.py"))
    pm = next(s for s in services["load"]() if s["name"] == "partmanager")
    pm["dir"] = str(tmp_path)
    assert not services["enabled_here"](pm)
    assert "deploy/hwax/.env" in services["skip_reason"](pm)
    (tmp_path / "deploy/hwax").mkdir(parents=True)
    (tmp_path / "deploy/hwax/.env").touch()
    assert services["enabled_here"](pm)


def test_build_inherits_only_portal_drive_alias(tmp_path):
    repo = tmp_path / "PartManager"
    path = repo / "deploy/hwax"
    path.mkdir(parents=True)
    (path / "build-to-drive.sh").write_text(
        'echo "${PM_DRIVE_REMOTE:-${RCLONE_REMOTE:-none}}"\n'
        '[[ "$PATH" == *":$PORTAL_DIR/infra/bin" ]]\n')
    infra = tmp_path / "HWAXPortal/infra"
    infra.mkdir(parents=True)
    (infra / ".env").write_text(
        'HWAX_DRIVE_REMOTE=Old:images\nexit 27\nexport HWAX_DRIVE_REMOTE="Demo:HWAXPortal/images"\n')
    inherited = _run_block(BUILD, repo)
    assert inherited.returncode == 0 and inherited.stdout.strip() == "Demo", inherited
    explicit = _run_block(BUILD, repo, RCLONE_REMOTE="Other")
    assert explicit.stdout.strip() == "Other"
    custom = _run_block(BUILD, repo, PM_DRIVE_REMOTE="PM:dist")
    assert custom.stdout.strip() == "PM:dist"


def test_build_error_propagates(tmp_path):
    path = tmp_path / "deploy/hwax"
    path.mkdir(parents=True)
    (path / "build-to-drive.sh").write_text("exit 17\n")
    assert _run_block(BUILD, tmp_path).returncode == 17


def test_unconfigured_or_no_restart_leaves_repo_alone(tmp_path):
    assert _run_block(DEPLOY, tmp_path).stdout.strip() == "OFF"
    path = tmp_path / "deploy/hwax"
    path.mkdir(parents=True)
    (path / ".env").touch()
    assert _run_block(DEPLOY, tmp_path, RESTART="1").stdout.strip() == "OFF"


def test_fast_forward_before_update_and_fail_closed(tmp_path):
    origin = tmp_path / "source"
    path = origin / "deploy/hwax"
    path.mkdir(parents=True)
    repo = tmp_path / "PartManager"

    def git(*args):
        subprocess.run(["git", "-C", origin, "-c", "user.name=CI", "-c", "user.email=ci@example.invalid",
                        "-c", "commit.gpgsign=false", *args], check=True, capture_output=True)

    git("init", "-b", "main")
    update = path / "update.sh"
    update.write_text("echo OLD\n")
    git("add", "deploy/hwax/update.sh")
    git("commit", "-m", "first")
    git("clone", str(origin), str(repo))
    (repo / "deploy/hwax/.env").touch()
    update.write_text('echo "NEW-$RCLONE_REMOTE"\nexit "${UPDATE_RC:-0}"\n')
    git("commit", "-am", "next")
    out = _run_block(DEPLOY, repo)
    assert out.returncode == 0 and "NEW-Demo" in out.stdout and "OK" in out.stdout, out
    failed = _run_block(DEPLOY, repo, UPDATE_RC="1")
    assert "FAILED" in failed.stdout and "OK" not in failed.stdout
    (repo / "deploy/hwax/update.sh").write_text("echo LOCAL\n")
    stale = _run_block(DEPLOY, repo)
    assert "STALE" in stale.stdout and "LOCAL" not in stale.stdout and "NEW-" not in stale.stdout
