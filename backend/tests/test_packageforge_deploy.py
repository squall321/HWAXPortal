# 격리된 임시 경로에서 PackageForge의 빌드·배포 조건과 포털 위임을 검증한다.
import os
import re
import subprocess
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "infra/scripts"
BUILD = (SCRIPTS / "build-all-to-drive.sh").read_text()
DEPLOY = (SCRIPTS / "deploy-all-from-drive.sh").read_text()
FORGES = (SCRIPTS / "update-forges.sh").read_text()


def run_block(root, src, *targets, **env):
    # 운영 스크립트 전체를 호출하면 실제 리포를 갱신한다. 대상 선택과 해당 구획만 꺼낸다.
    start = src.index("if want packageforge; then")
    block = src[start:src.index("\nfi\n", start) + 4]
    script = """
set -euo pipefail
hr() { :; }
ok() { echo OK; }
hwax_skip() { echo OFF; }
skip() { echo FAILED; }
mark_stale() { echo STALE; }
probe() { echo "PROBE $2"; }
hostname() { echo "${HOST_TEST:-dev}"; }
"""
    script += "\n".join(line for line in src.splitlines() if line.startswith(("WANT=", "want() ", "PF_DIR=")))
    # 빌드 쪽 find_repo는 호출자 지정 경로와 기본 형제 경로만 쓴다.
    script = 'find_repo() { echo "${1:-$PARENT/$2}"; }\n' + script + "\n" + block
    if src == DEPLOY:
        script += next(line for line in src.splitlines() if 'probe "packageforge' in line)
    return subprocess.run(["bash", "-c", script, "test", *targets], text=True, capture_output=True,
                          timeout=10, check=False, env={
                              "HOME": str(root), "PATH": os.environ["PATH"], "PARENT": str(root),
                              "SELF_REPO": str(root / "HWAXPortal"), "PORTAL_DIR": str(root / "HWAXPortal"),
                              "RESTART": "0", "RCLONE_BIN": "/demo/rclone", "REMOTE_ALIAS": "Demo:", **env,
                          })


@pytest.fixture
def box(tmp_path):
    scripts = tmp_path / "HWAXPortal/infra/scripts"
    scripts.mkdir(parents=True)
    (scripts / "deploy-packageforge.sh").write_text(
        '[[ "$RCLONE_REMOTE" == Demo && "$PATH" == *:/demo ]] || exit 89\n'
        'echo "DEPLOY $PF_DIR"\nexit "${RESULT:-0}"\n')
    return tmp_path


def test_registration_precedes_portal_and_delegation_uses_deploy_all():
    for src in (BUILD, DEPLOY):
        assert re.search(r'^WANT="\$\{\*:-[^"]*\bpackageforge\b', src, re.M)
    assert DEPLOY.index("if want packageforge;") < DEPLOY.index("if want portal;")
    assert "packageforge" in next(s for s in FORGES.splitlines() if s.startswith("DELEGATED="))
    assert 'packageforge) do_delegate "$t"' in FORGES


def test_build_alias_and_failure(box):
    repo = box / "custom"
    path = repo / "deploy/hwax"
    path.mkdir(parents=True)
    (path / "build-to-drive.sh").write_text(
        '[[ "$PATH" == *":$PORTAL_DIR/infra/bin" ]] || exit 99\n'
        'echo "$RCLONE_REMOTE"\nexit "${RESULT:-0}"\n')
    (box / "HWAXPortal/infra/.env").write_text('exit 76\nexport HWAX_DRIVE_REMOTE="Demo:HWAXPortal/images"\n')
    built = run_block(box, BUILD, PF_DIR=str(repo))
    assert built.returncode == 0 and built.stdout.strip() == "Demo", built
    failed = run_block(box, BUILD, "packageforge", PF_DIR=str(repo), RCLONE_REMOTE="Explicit", RESULT="17")
    assert failed.returncode == 17 and failed.stdout.strip() == "Explicit"
    assert run_block(box, BUILD, "packageforge").returncode == 1
    assert run_block(box, BUILD, "packageforge", PACKAGEFORGE_ENABLED="0").returncode == 0


def test_dev_does_not_install_or_probe_on_default_update(box):
    (box / "PackageForge").mkdir()
    for args, env in [
        ([], {}), (["packageforge"], {"RESTART": "1", "PACKAGEFORGE_ENABLED": "1"}),
        (["packageforge"], {"PACKAGEFORGE_ENABLED": "0", "HOST_TEST": "cae00"}),
    ]:
        r = run_block(box, DEPLOY, *args, **env)
        assert r.returncode == 0 and r.stdout.strip() == "OFF", r
    other = run_block(box, DEPLOY, "portal", HOST_TEST="cae00", PACKAGEFORGE_ENABLED="1")
    assert other.returncode == 0 and not other.stdout


def test_install_only_on_target_or_existing_release(box):
    for args, env in [([], {"HOST_TEST": "cae00"}), (["packageforge"], {}), ([], {"PACKAGEFORGE_ENABLED": "1"})]:
        r = run_block(box, DEPLOY, *args, **env)
        assert r.returncode == 0 and f"DEPLOY {box / 'PackageForge'}" in r.stdout, r
        assert "PROBE http://127.0.0.1:8741/api/health" in r.stdout
    custom = box / "custom"
    (custom / ".data/hwax/current").mkdir(parents=True)
    assert f"DEPLOY {custom}" in run_block(box, DEPLOY, PF_DIR=str(custom)).stdout


@pytest.mark.parametrize(("result", "status"), [("3", "STALE"), ("1", "FAILED"), ("17", "FAILED")])
def test_deploy_failure_is_counted_without_success_probe(box, result, status):
    r = run_block(box, DEPLOY, "packageforge", RESULT=result)
    assert r.returncode == 0 and status in r.stdout and "PROBE" not in r.stdout and "OK" not in r.stdout


@pytest.mark.parametrize(("boxname", "delegated"), [("dev", False), ("cae00", True)])
def test_forges_only_delegates_on_deployment_box(box, boxname, delegated):
    portal = box / "HWAXPortal"
    (portal / "infra/scripts/deploy-all-from-drive.sh").write_text('echo "DELEGATED $1"\n')
    start = FORGES.index("do_delegate() {")
    func = FORGES[start:FORGES.index("\n}\n", start) + 3]
    result = subprocess.run(["bash", "-c", "hr() { :; }\n" + func + "do_delegate packageforge"],
                            capture_output=True, text=True, check=True, timeout=10,
                            env={"BOX": boxname, "ROOT": str(portal), "PATH": os.environ["PATH"]})
    assert ("DELEGATED packageforge" in result.stdout) is delegated


def test_deploy_script_updates_local_checkout_only_by_fast_forward(tmp_path):
    # 진짜 포털과 실행 중인 서비스를 격리한다. Git은 임시 폴더의 file 전송만 허용한다.
    scripts = tmp_path / "HWAXPortal/infra/scripts"
    scripts.mkdir(parents=True)
    script = scripts / "deploy-packageforge.sh"
    script.write_bytes((SCRIPTS / script.name).read_bytes())
    origin = tmp_path / "PackageForge.git"
    source = tmp_path / "source"
    app = tmp_path / "PackageForge"
    trace = tmp_path / "updates"
    env = {
        "PATH": os.environ["PATH"], "HOME": str(tmp_path), "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_ALLOW_PROTOCOL": "file", "GIT_TERMINAL_PROMPT": "0",
        "PF_GIT_URL": str(origin), "PF_DIR": str(app), "RCLONE_REMOTE": "stub",
    }

    def git(repo, *args):
        return subprocess.run(
            ["git", "-c", "user.name=CI", "-c", "user.email=ci@example.invalid", *args],
            cwd=repo, env=env, capture_output=True, text=True, check=True, timeout=10,
        ).stdout.strip()

    def publish(version):
        (source / "version").write_text(version)
        git(source, "add", "version", "deploy/hwax/update.sh")
        git(source, "commit", "-m", version)
        git(origin, "fetch", str(source), "main:main")
        return git(origin, "rev-parse", "main")

    def deploy(expected=0, **values):
        result = subprocess.run(["bash", str(script)], cwd=tmp_path / "HWAXPortal", env={**env, **values},
                                capture_output=True, text=True, timeout=10)
        assert result.returncode == expected, result

    git(tmp_path, "init", "--bare", "-b", "main", str(origin))
    git(tmp_path, "init", "-b", "main", str(source))
    update = source / "deploy/hwax/update.sh"
    update.parent.mkdir(parents=True)
    update.write_text('echo "$(cat version)-$RCLONE_REMOTE" >> "$HOME/updates"\n')
    first = publish("v1")
    deploy(NO_RESTART="1")
    assert not app.exists() and not trace.exists()
    deploy()
    assert git(app, "rev-parse", "HEAD") == first
    assert trace.read_text() == "v1-stub\n"

    # 무시 목록에 있는 운영 파일을 원격 커밋이 추적해도 체크아웃과 서비스는 그대로 둔다.
    db = app / ".data/packageforge.sqlite3"
    db.parent.mkdir()
    db.write_bytes(b"registered")
    (app / ".git/info/exclude").write_text(".data/\n")
    (source / ".data").mkdir()
    (source / ".data/packageforge.sqlite3").write_bytes(b"replacement")
    git(source, "add", "-f", ".data")
    publish("unsafe")
    deploy(expected=3)
    assert git(app, "rev-parse", "HEAD") == first
    assert db.read_bytes() == b"registered" and trace.read_text() == "v1-stub\n"
    git(source, "rm", "--cached", ".data/packageforge.sqlite3")

    second = publish("v2")
    deploy(NO_RESTART="1")
    assert git(app, "rev-parse", "HEAD") == first
    deploy()
    assert git(app, "rev-parse", "HEAD") == second
    assert trace.read_text() == "v1-stub\nv2-stub\n"

    publish("v3")
    (app / "version").write_text("수정 중")
    deploy(expected=3)
    assert (app / "version").read_text() == "수정 중"
    assert git(app, "rev-parse", "HEAD") == second

    # 서로 다른 파일을 고쳐 일반 병합은 가능해도 운영 경로에서 분기된 이력은 보존해야 한다.
    (app / "version").write_text("v2")
    (app / "local").write_text("local")
    git(app, "add", "local")
    git(app, "commit", "-m", "temporary local change")
    local = git(app, "rev-parse", "HEAD")
    deploy(expected=3)
    assert git(app, "rev-parse", "HEAD") == local
    assert trace.read_text() == "v1-stub\nv2-stub\n"
