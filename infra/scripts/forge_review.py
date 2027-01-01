# 11종 검토판의 고정 소스와 실행본을 별도 경로에서 검증하고 한 번에 전환한다.
"""update-all.sh --forge11 [--verify]

기존 비공개 Git 접근과 Drive 별칭(RCLONE_REMOTE, 기본 ApptainerImages)을 사용한다.
기본 경로는 ~/.local/share/hwax/forge-review 이며 HWAX_FORGE_REVIEW_DIR로 바꿀 수 있다.
--verify는 현재 검토판을 다시 검사한다. 운영 서비스와 DB는 건드리지 않는다.
"""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
VERSION = "forge-analysis-2027.01.01-rc1"
MANIFEST = "review-11.json"
PIN = "68dd82940ac58dd97bae6ba97ae50004577a65c0d0071db8901246ab1f6fa495"
APPS = ("StepForge", "LayoutForge", "HousingForge", "DynaForge", "PackageForge",
        "PCBForge", "InterconnectForge", "ThermalForge", "BatteryForge", "MagneticsForge", "DropForge")
THREADS = dict.fromkeys(("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_THREAD_LIMIT",
                         "OPENBLAS_DEFAULT_NUM_THREADS", "OPENBLAS_MAIN_FREE",
                         "GOMAXPROCS", "RAYON_NUM_THREADS", "NUMEXPR_NUM_THREADS", "MALLOC_ARENA_MAX"), "1")


def require(ok, message):
    if not ok:
        raise ValueError(message)


class Deferred(Exception):
    """기존 실행에 양보하고 종료 코드 75를 반환할 상황."""


def capacity():
    mem = Path("/proc/meminfo").read_text().split("MemAvailable:")[1].split()[0]
    pressure = Path("/proc/pressure/memory").read_text().split("full avg10=")[1].split()[0]
    if int(mem) < 24 * 1024**2 or float(pressure) >= 5:
        raise Deferred(f"메모리 부족으로 보류합니다. 가용 {mem} KiB, full avg10 {pressure}%")


def limit_resources():
    os.sched_setaffinity(0, {max(os.sched_getaffinity(0))})
    os.nice(max(0, 15 - os.nice(0)))
    for key, limit in [(resource.RLIMIT_AS, 2 * 1024**3), (resource.RLIMIT_STACK, 2 * 1024**2)]:
        soft, hard = resource.getrlimit(key)
        ceiling = min(v for v in (limit, soft, hard) if v != resource.RLIM_INFINITY)
        resource.setrlimit(key, (ceiling, ceiling if key == resource.RLIMIT_AS else hard))
    os.environ.update(THREADS, GIT_TERMINAL_PROMPT="0")
    os.umask(0o077)


def digest(path):
    require(not path.is_symlink() and path.is_file(), f"일반 파일이 필요합니다. {path.name}")
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_manifest(folder):
    path = folder / MANIFEST
    require(digest(path) == PIN, "11종 목록 지문이 다릅니다.")
    doc = json.loads(path.read_bytes())
    apps = doc["apps"]
    require(doc["version"] == VERSION and set(apps) == set(APPS), "11종 목록 또는 판이 다릅니다.")
    geo = doc["geometry"]
    require(geo["parent"] == apps["StepForge"]["commit"] and geo["folder"] == "StepForge-geometry",
            "StepForge 정밀판과 기본판이 맞지 않습니다.")
    apps["StepForge"] = geo
    return apps, doc["branch"]


def receive(remote_path, target, *opts):
    alias = os.environ.get("RCLONE_REMOTE", "ApptainerImages").rstrip(":")
    program = shutil.which("rclone") or HERE.parent / "bin/rclone"
    subprocess.run([program, "copy", f"{alias}:ForgeAnalysis/review/{VERSION}/{remote_path}",
                    target, "--transfers=1", "--checkers=1", "--multi-thread-streams=0",
                    "--buffer-size=4M", "--retries=2", *opts], check=True, timeout=1800)


def git(path, *args):
    return subprocess.check_output(["git", "-c", "core.hooksPath=/dev/null", "-C", path, *args],
                                   text=True, timeout=300).strip()


def check_source(source, app, name, branch, install):
    if install:
        git(source.parent, "clone", "--quiet", "--no-checkout", "--depth=1", "--single-branch",
            "--branch", app.get("branch", branch), app["repo"] + ".git", source)
    require(not source.is_symlink() and (source / ".git").is_dir(), f"{name} 소스 경로 오류")
    require(git(source, "rev-parse", "HEAD") == app["commit"] and
            git(source, "rev-parse", "HEAD^{tree}") == app["tree"], f"{name} 소스 판 불일치")
    if install:
        git(source, "checkout", "--quiet", "--detach", app["commit"])
    require(not git(source, "status", "--porcelain", "--ignored", "--untracked-files=all"),
            f"{name} 검토 소스가 변경됐습니다.")


def check_bundle(folder, files, install):
    actual = set()
    for path in folder.rglob("*"):
        require(not path.is_symlink(), f"검토 파일 링크를 거절합니다. {path.name}")
        if not path.is_dir():
            actual.add(str(path.relative_to(folder)))
    require(actual == set(files), f"{folder.name} 파일 누락 또는 추가")
    for rel, record in files.items():
        path = folder / rel
        require(path.stat().st_size == record["bytes"] and digest(path) == record["sha256"],
                f"{folder.name} 파일 손상. {rel}")
        if path.name in ("KooRemapper", "koo_pcb_cli"):
            if install:
                path.chmod(0o700)
            require(os.access(path, os.X_OK), f"{rel} 실행 권한이 없습니다.")


def run_image(image, *cmd, binds=(), env=None, cwd="/"):
    capacity()
    args = ["apptainer", "exec" if cmd else "test", "--cleanenv", "--containall",
            "--no-mount", "cwd,hostfs", "--pwd", cwd]
    for spec in binds:
        args += ["--bind", spec]
    for key, value in {**THREADS, **(env or {})}.items():
        args += ["--env", f"{key}={value}"]
    clean = {k: v for k, v in os.environ.items() if not k.startswith(("APPTAINER", "SINGULARITY"))}
    subprocess.run([*args, image, *cmd], check=True, env=clean, timeout=240)


def check_dyna(source, bundle):
    backend = source / "platform/backend"
    run_image(bundle / "api.sif", "python", "-B", "-c", """
import fastapi, sqlalchemy, asyncpg
from hashlib import sha256
from pathlib import Path
from app.modules.sessions.receipt_material import verify_materials
p = Path('/tmp/model.json')
p.write_bytes(b'{}')
verify_materials(p.parent, {'model.json': sha256(b'{}').hexdigest(), 'model.k': 'unused'})
try:
    verify_materials(p.parent, {'model.json': 'wrong', 'model.k': 'wrong'})
except ValueError as e:
    if str(e) != 'storage_mismatch':
        raise
else:
    raise RuntimeError('변조한 명세가 수락됐습니다.')
""", binds=[f"{backend}:/review:ro"], cwd="/review")
    run_image(bundle / "mcp.sif", "python", "-B", "-c", "import mcp, httpx, PIL")
    run_image(bundle / "nginx.sif", "nginx", "-v")
    run_image(bundle / "postgres.sif", "postgres", "--version")
    run_image(bundle / "cli.sif", "sh", "-ec", """
test -x /opt/kooremapper/bin/KooRemapper
tar xOf /review.tar.gz bin/KooRemapper > /tmp/review-bin
cmp /tmp/review-bin /opt/kooremapper/bin/KooRemapper
""", binds=[f"{bundle}/koorm-bin.tar.gz:/review.tar.gz:ro"])


def smoke(name, source, bundle, core, commit):
    if name == "StepForge":
        image = bundle / "step_forge.sif"
        run_image(image)
        fixture = source / "fixtures/synthetic/i_bolted/i_bolted.step"
        probe = (HERE / "forge_review_geometry.py").read_text(encoding="utf-8")
        run_image(image, "python", "-B", "-c", probe, commit,
                  binds=[f"{fixture}:/synthetic.step:ro"], cwd="/app",
                  env={"STEPFORGE_DATA_DIR": "/tmp/forge-data", "STEPFORGE_DETECT_WORKERS": "1",
                       "STEPFORGE_MAX_JOBS": "1", "STEPFORGE_CORE_LINK": "off",
                       "STEPFORGE_OFFLOAD_CHILDREN": "1", "STEPFORGE_LOAD_PACE": "off",
                       "STEPFORGE_SECTION_ATLAS": "off"})
    elif name in ("LayoutForge", "HousingForge"):
        run_image(bundle / (name + ".sif"))
    elif name == "DynaForge":
        check_dyna(source, bundle)
    else:
        from forge_review_parts import check_part
        check_part(name, source, bundle, core, run_image)


def validate(folder, install):
    if install:
        receive("", folder, "--include", "/" + MANIFEST)
    apps, branch = read_manifest(folder)
    if install:
        size = sum(f["bytes"] for app in apps.values() for f in app["files"].values())
        require(shutil.disk_usage(folder).free >= size + 2 * 1024**3, "검토판을 받을 여유 공간이 부족합니다.")
        (folder / "source").mkdir()
    require(not (folder / "source").is_symlink(), "소스 경로가 링크입니다.")
    for i, name in enumerate(APPS, 1):
        capacity()
        app = apps[name]
        source = folder / "source" / name
        bundle = folder / app.get("folder", name)
        print(f"[{i}/{len(APPS)}] {name} {app['commit'][:10]} 검사 중")
        check_source(source, app, name, branch, install)
        if install:
            capacity()
            receive(bundle.name, bundle)
        require(not bundle.is_symlink(), f"{name} 실행본 경로가 링크입니다.")
        check_bundle(bundle, app["files"], install)
        for info in bundle.rglob("BUILD_INFO"):
            require(f"commit={app['commit']}" in info.read_text().splitlines(), f"{name} 빌드 판 불일치")
        smoke(name, source, bundle, folder / "source/StepForge/core", app["commit"])
        print(f"✓ {name} 소스와 파일 {len(app['files'])}개, 실행 검사 통과")


def update(root, verify):
    current = root / "current"
    target = root / (VERSION + "-" + PIN[:12])
    require(current.is_symlink() or not current.exists(), "검토판 current가 일반 파일 또는 폴더입니다.")
    if verify:
        require(current.is_symlink() and current.resolve() == target, "이 버전이 검토판으로 지정되지 않았습니다.")
    if target.exists():
        require(target.is_dir() and not target.is_symlink(), "검토판 경로 오류")
        validate(target, False)
    else:
        require(not verify, "검토판이 설치되지 않았습니다.")
        with tempfile.TemporaryDirectory(dir=root, prefix=".stage-") as temp:
            folder = Path(temp)
            validate(folder, True)
            folder.rename(target)
    if not verify and current.resolve() != target:
        capacity()
        with tempfile.TemporaryDirectory(dir=root) as temp:
            link = Path(temp) / "next"
            link.symlink_to(target.name)
            link.replace(current)
    print(f"11/11 검토판 검증 통과. {target}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="기존 검토판 재검증")
    args = parser.parse_args()
    limit_resources()
    capacity()
    base = os.environ.get("HWAX_FORGE_REVIEW_DIR", "~/.local/share/hwax/forge-review")
    root = Path(base).expanduser().resolve()
    if not args.verify:
        root.mkdir(parents=True, exist_ok=True, mode=0o700)
    require(root.stat().st_uid == os.getuid() and not root.stat().st_mode & 0o077,
            "본인 전용의 검토판 폴더(0700)를 사용하세요.")
    with (root / ".lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Deferred("다른 검토판 작업이 진행 중입니다.")
        update(root, args.verify)


if __name__ == "__main__":
    try:
        main()
    except Deferred as exc:
        print(exc, file=sys.stderr)
        sys.exit(75)
    except subprocess.CalledProcessError as exc:
        print(f"검토판 전환 중단. {exc.cmd[0]} 실행 실패({exc.returncode})", file=sys.stderr)
        sys.exit(1)
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        print(f"검토판 전환 중단. {exc}", file=sys.stderr)
        sys.exit(1)
