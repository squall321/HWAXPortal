# 격리된 임시 경로에서 PackageForge와 같은 절차로 받는 앱들의 빌드·배포 조건과 포털 위임을 검증한다.
import os
import re
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "infra/scripts"
BUILD = (SCRIPTS / "build-all-to-drive.sh").read_text()
DEPLOY = (SCRIPTS / "deploy-all-from-drive.sh").read_text()
FORGES = (SCRIPTS / "update-forges.sh").read_text()


# 아래 앱은 같은 조건으로 받는다. id 는 대상 이름, dir·on·url 은 운영자가 쓰는 환경 변수다.
FORGES_BY_ID = {
    "computerforge": SimpleNamespace(id="computerforge", name="ComputerForge", port=8746,
                                     dir="CPF_DIR", on="COMPUTERFORGE_ENABLED", url="CPF_GIT_URL"),
    "packageforge": SimpleNamespace(id="packageforge", name="PackageForge", port=8741,
                                    dir="PF_DIR", on="PACKAGEFORGE_ENABLED", url="PF_GIT_URL"),
    "interconnectforge": SimpleNamespace(id="interconnectforge", name="InterconnectForge", port=8742,
                                         dir="ICF_DIR", on="INTERCONNECTFORGE_ENABLED", url="ICF_GIT_URL"),
    "thermalforge": SimpleNamespace(id="thermalforge", name="ThermalForge", port=8743,
                                    dir="TF_DIR", on="THERMALFORGE_ENABLED", url="TF_GIT_URL"),
    "magneticsforge": SimpleNamespace(id="magneticsforge", name="MagneticsForge", port=8744,
                                      dir="MF_DIR", on="MAGNETICSFORGE_ENABLED", url="MF_GIT_URL"),
    "dropforge": SimpleNamespace(id="dropforge", name="DropForge", port=8752,
                                 dir="DF_DIR", on="DROPFORGE_ENABLED", url="DF_GIT_URL"),
    "pcbforge": SimpleNamespace(id="pcbforge", name="PCBForge", port=8745,
                                dir="PCB_DIR", on="PCBFORGE_ENABLED", url="PCB_GIT_URL"),
    "batteryforge": SimpleNamespace(id="batteryforge", name="BatteryForge", port=8751,
                                    dir="BTF_DIR", on="BATTERYFORGE_ENABLED", url="BTF_GIT_URL"),
}


@pytest.fixture(params=FORGES_BY_ID)
def forge(request):
    return FORGES_BY_ID[request.param]


def run_block(root, forge, src, *targets, **env):
    # 운영 스크립트 전체를 호출하면 실제 리포를 갱신한다. 대상 선택과 해당 구획만 꺼낸다.
    start = src.index(f"if want {forge.id}; then")
    block = src[start:src.index("\nfi\n", start) + 4]
    script = """
set -euo pipefail
hr() { :; }
ok() { echo OK; }
hwax_skip() { echo OFF; echo "$2" >&2; }
skip() { echo FAILED; }
mark_stale() { echo STALE; }
probe() { echo "PROBE $2"; }
hostname() { echo "${HOST_TEST:-dev}"; }
"""
    script += "\n".join(line for line in src.splitlines() if line.startswith(("WANT=", "want() ", f"{forge.dir}=")))
    # 빌드 쪽 find_repo는 호출자 지정 경로와 기본 형제 경로만 쓴다.
    if src == DEPLOY:       # 켜고 끄기를 infra/.env 에서도 읽는 구획 — 읽는 함수까지 원문 그대로
        reader, loop = src.index("_envv() {"), src.index("for _fk in ")
        script += "\n" + src[reader:src.index("\n}\n", reader) + 3] + src[loop:src.index("\ndone\n", loop) + 6]
    script = 'find_repo() { echo "${1:-$PARENT/$2}"; }\n' + script + "\n" + block
    if src == DEPLOY:
        script += next(line for line in src.splitlines() if f'probe "{forge.id} /api' in line)
    return subprocess.run(["bash", "-c", script, "test", *targets], text=True, capture_output=True,
                          timeout=10, check=False, env={
                              "HOME": str(root), "PATH": os.environ["PATH"], "PARENT": str(root),
                              "SELF_REPO": str(root / "HWAXPortal"), "PORTAL_DIR": str(root / "HWAXPortal"),
                              "RESTART": "0", "RCLONE_BIN": "/demo/rclone", "REMOTE_ALIAS": "Demo:", **env,
                          })


@pytest.fixture
def box(tmp_path, forge):
    scripts = tmp_path / "HWAXPortal/infra/scripts"
    scripts.mkdir(parents=True)
    (scripts / "deploy-packageforge.sh").write_text(
        '[[ "$RCLONE_REMOTE" == Demo && "$PATH" == *:/demo ]] || exit 89\n'
        f'echo "DEPLOY ${{1:-PackageForge}} ${forge.dir}"\nexit "${{RESULT:-0}}"\n')
    return tmp_path


def test_registration_precedes_portal_and_delegation_uses_deploy_all(forge):
    for src in (BUILD, DEPLOY):
        assert re.search(rf'^WANT="\$\{{\*:-[^"]*\b{forge.id}\b', src, re.M)
    assert DEPLOY.index(f"if want {forge.id};") < DEPLOY.index("if want portal;")
    assert forge.id in next(s for s in FORGES.splitlines() if s.startswith("DELEGATED="))
    assert re.search(rf'^ +(\S+\|)?{forge.id}(\|\S+)?\) do_delegate "\$t"', FORGES, re.M)


def test_build_alias_and_failure(box, forge):
    repo = box / "custom"
    path = repo / "deploy/hwax"
    path.mkdir(parents=True)
    (path / "build-to-drive.sh").write_text(
        '[[ "$PATH" == *":$PORTAL_DIR/infra/bin" ]] || exit 99\n'
        'echo "$RCLONE_REMOTE"\nexit "${RESULT:-0}"\n')
    (box / "HWAXPortal/infra/.env").write_text('exit 76\nexport HWAX_DRIVE_REMOTE="Demo:HWAXPortal/images"\n')
    built = run_block(box, forge, BUILD, **{forge.dir: str(repo)})
    assert built.returncode == 0 and built.stdout.strip() == "Demo", built
    failed = run_block(box, forge, BUILD, forge.id, RCLONE_REMOTE="Explicit", RESULT="17", **{forge.dir: str(repo)})
    assert failed.returncode == 17 and failed.stdout.strip() == "Explicit"
    assert run_block(box, forge, BUILD, forge.id).returncode == 1
    assert run_block(box, forge, BUILD, forge.id, **{forge.on: "0"}).returncode == 0


def test_dev_does_not_install_or_probe_on_default_update(box, forge):
    (box / forge.name).mkdir()
    for args, env in [
        ([], {}), ([forge.id], {"RESTART": "1", forge.on: "1"}),
        ([forge.id], {forge.on: "0", "HOST_TEST": "cae00"}),
    ]:
        r = run_block(box, forge, DEPLOY, *args, **env)
        assert r.returncode == 0 and r.stdout.strip() == "OFF", r
    other = run_block(box, forge, DEPLOY, "portal", HOST_TEST="cae00", **{forge.on: "1"})
    assert other.returncode == 0 and not other.stdout


def test_install_only_on_target_or_existing_release(box, forge):
    for args, env in [([], {"HOST_TEST": "cae00"}), ([forge.id], {}), ([], {forge.on: "1"})]:
        r = run_block(box, forge, DEPLOY, *args, **env)
        if forge.id == "computerforge" and env.get("HOST_TEST") == "cae00":
            assert r.returncode == 0 and r.stdout.strip() == "OFF", r
            continue
        assert r.returncode == 0 and f"DEPLOY {forge.name} {box / forge.name}\n" in r.stdout, r
        assert f"PROBE http://127.0.0.1:{forge.port}/api/health" in r.stdout
    custom = box / "custom"
    (custom / ".data/hwax/current").mkdir(parents=True)
    assert f"DEPLOY {forge.name} {custom}\n" in run_block(box, forge, DEPLOY, **{forge.dir: str(custom)}).stdout


def test_switch_is_read_from_infra_env_when_the_environment_is_silent(box, forge):
    """운영 노드에서 도는 앱 — 값이 infra/.env 에만 있어도 이 서버에 다시 깔지 않는다(docs/request-1226). 환경이 이긴다."""
    conf = box / "HWAXPortal/infra/.env"
    conf.write_text(f'{forge.on}=1\nexport {forge.on}="0"   # 운영 노드에서 돈다\n')
    for args in ([], [forge.id]):
        r = run_block(box, forge, DEPLOY, *args, HOST_TEST="cae00")
        assert r.returncode == 0 and r.stdout.strip() == "OFF" and f"운영 노드에서 돈다({forge.on}=0)" in r.stderr, r
    assert "DEPLOY" in run_block(box, forge, DEPLOY, HOST_TEST="cae00", **{forge.on: "1"}).stdout
    conf.write_text(f"{forge.on}=1\n")
    assert "DEPLOY" in run_block(box, forge, DEPLOY).stdout                      # dev 라도 켠다고 적었으면 깐다
    assert run_block(box, forge, DEPLOY, HOST_TEST="cae00", **{forge.on: "0"}).stdout.strip() == "OFF"
    conf.write_text(f"{forge.on}=2\n")
    assert run_block(box, forge, DEPLOY, HOST_TEST="cae00").stdout.strip() == "FAILED"
    conf.write_text(f"# {forge.on}=0\n")
    expected = "OFF" if forge.id == "computerforge" else "DEPLOY"
    assert expected in run_block(box, forge, DEPLOY, HOST_TEST="cae00").stdout    # 주석은 값이 아니다


@pytest.mark.parametrize(("result", "status"), [("3", "STALE"), ("1", "FAILED"), ("17", "FAILED")])
def test_deploy_failure_is_counted_without_success_probe(box, forge, result, status):
    r = run_block(box, forge, DEPLOY, forge.id, RESULT=result)
    assert r.returncode == 0 and status in r.stdout and "PROBE" not in r.stdout and "OK" not in r.stdout


@pytest.mark.parametrize(("boxname", "delegated"), [("dev", False), ("cae00", True)])
def test_forges_only_delegates_on_deployment_box(box, forge, boxname, delegated):
    portal = box / "HWAXPortal"
    (portal / "infra/scripts/deploy-all-from-drive.sh").write_text('echo "DELEGATED $1"\n')
    start = FORGES.index("do_delegate() {")
    func = FORGES[start:FORGES.index("\n}\n", start) + 3]
    result = subprocess.run(["bash", "-c", "hr() { :; }\n" + func + f"do_delegate {forge.id}"],
                            capture_output=True, text=True, check=True, timeout=10,
                            env={"BOX": boxname, "ROOT": str(portal), "PATH": os.environ["PATH"]})
    assert (f"DELEGATED {forge.id}" in result.stdout) is delegated


def test_deploy_script_updates_local_checkout_only_by_fast_forward(tmp_path, forge):
    # 진짜 포털과 실행 중인 서비스를 격리한다. Git은 임시 폴더의 file 전송만 허용한다.
    scripts = tmp_path / "HWAXPortal/infra/scripts"
    scripts.mkdir(parents=True)
    script = scripts / "deploy-packageforge.sh"
    script.write_bytes((SCRIPTS / script.name).read_bytes())
    origin = tmp_path / f"{forge.name}.git"
    source = tmp_path / "source"
    app = tmp_path / forge.name
    trace = tmp_path / "updates"
    name = [] if forge.id == "packageforge" else [forge.name]       # 이름 없이 부르면 PackageForge 다
    env = {
        "PATH": os.environ["PATH"], "HOME": str(tmp_path), "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_ALLOW_PROTOCOL": "file", "GIT_TERMINAL_PROMPT": "0",
        forge.url: str(origin), forge.dir: str(app), "RCLONE_REMOTE": "stub",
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
        result = subprocess.run(["bash", str(script), *name], cwd=tmp_path / "HWAXPortal", env={**env, **values},
                                capture_output=True, text=True, timeout=10)
        assert result.returncode == expected, result

    git(tmp_path, "init", "--bare", "-b", "main", str(origin))
    git(tmp_path, "init", "-b", "main", str(source))
    update = source / "deploy/hwax/update.sh"
    update.parent.mkdir(parents=True)
    update.write_text('echo "$(cat version)-$RCLONE_REMOTE" >> "$HOME/updates"\n')
    first = publish("v1")
    deploy(NO_RESTART="1")
    deploy(**{forge.on: "0"})
    assert not app.exists() and not trace.exists()
    deploy()
    assert git(app, "rev-parse", "HEAD") == first
    assert trace.read_text() == "v1-stub\n"

    # 무시 목록에 있는 운영 파일을 원격 커밋이 추적해도 체크아웃과 서비스는 그대로 둔다.
    db = app / ".data/app.sqlite3"
    db.parent.mkdir()
    db.write_bytes(b"registered")
    (app / ".git/info/exclude").write_text(".data/\n")
    (source / ".data").mkdir()
    (source / ".data/app.sqlite3").write_bytes(b"replacement")
    git(source, "add", "-f", ".data")
    publish("unsafe")
    deploy(expected=3)
    assert git(app, "rev-parse", "HEAD") == first
    assert db.read_bytes() == b"registered" and trace.read_text() == "v1-stub\n"
    git(source, "rm", "--cached", ".data/app.sqlite3")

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

    # 자리를 환경 대신 infra/.env 에 적으면 거기에 받는다(services.py 와 같은 차례). 못 읽으면 형제 폴더로 짐작하지 않고 멈춘다.
    shutil.copy(SCRIPTS / "services.py", scripts)
    del env[forge.dir]
    conf, disk = scripts.parent / ".env", tmp_path / "disk" / forge.name
    conf.mkdir()
    deploy(expected=3)
    conf.rmdir()
    conf.write_text(f"{forge.dir}={disk}\n{forge.on}=0\n")
    deploy()
    assert not disk.exists()                              # infra/.env 의 0 — 손으로 불러도 깔지 않는다
    conf.write_text(f"{forge.dir}={disk}   # 다른 디스크\n")
    deploy()
    assert (disk / "version").read_text() == "v3" and git(app, "rev-parse", "HEAD") == local
    assert trace.read_text() == "v1-stub\nv2-stub\nv3-stub\n"


def test_computerforge_update_follows_installed_path(tmp_path):
    forge = FORGES_BY_ID["computerforge"]
    scripts = tmp_path / "HWAXPortal/infra/scripts"
    scripts.mkdir(parents=True)
    (scripts / "deploy-packageforge.sh").write_text('echo "DEPLOY $1 $CPF_DIR"\n')
    custom = tmp_path / "installed"
    (custom / ".data/hwax/current").mkdir(parents=True)
    (scripts.parent / ".env").write_text(f'CPF_DIR="{custom}"  # 별도 디스크\n')
    r = run_block(tmp_path, forge, DEPLOY)
    assert r.returncode == 0 and f"DEPLOY ComputerForge {custom}\n" in r.stdout
    assert "PROBE http://127.0.0.1:8746/api/health" in r.stdout
    assert run_block(tmp_path, forge, DEPLOY, CPF_DIR=str(tmp_path / "empty")).stdout.strip() == "OFF"
    assert run_block(tmp_path, forge, DEPLOY, COMPUTERFORGE_ENABLED="0").stdout.strip() == "OFF"


@pytest.mark.parametrize(("host", "enabled", "args", "expected"), [
    ("dev", 0, [], False), ("cae00", 1, [], False), ("cae00", 0, [], True),
    ("cae00", 0, ["portal"], False), ("cae00", 1, ["computerforge"], True),
])
def test_light_update_includes_only_installed_computerforge(tmp_path, host, enabled, args, expected):
    service = tmp_path / "infra/scripts/services.sh"
    service.parent.mkdir(parents=True)
    service.write_text('#!/bin/bash\n# 시험용 설치 판정\n[[ "$*" == "enabled computerforge" ]] || exit 2\nexit ' + str(enabled))
    service.chmod(0o700)
    script = FORGES[FORGES.index('WANT="${*:-stepforge'):FORGES.index('STE_NAMED=0')]
    result = subprocess.run(["bash", "-c", script + 'echo "$WANT"', "check", *args],
                            env={"ROOT": str(tmp_path), "BOX": host}, capture_output=True, text=True, check=True)
    assert ("computerforge" in result.stdout.split()) is expected
    assert "판정하지 못했다" not in result.stdout
