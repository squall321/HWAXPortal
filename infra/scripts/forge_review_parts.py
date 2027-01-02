# 부품·낙하 포지 7종을 임시 DB로 기동해 포트를 열지 않고 상태와 배포 파일을 검사한다.
from tempfile import TemporaryDirectory


# 각 앱의 deploy/hwax 배포 절차와 같은 소스 경로를 연결한다.
_PARTS = {
    "PackageForge": (8741, ()),
    "InterconnectForge": (8742, ("forge", "design", "docs/feedback-answers.json")),
    "ThermalForge": (8743, ("forge", "knowledge", "docs/feedback-answers.json")),
    "MagneticsForge": (8744, ("forge",)),
    "PCBForge": (8745, ()),
    "BatteryForge": (8751, ("forge", "tests/phone.py")),
    "DropForge": (8752, ("drop",)),
}

_PROBE = """
import sys
from pathlib import Path
from fastapi.testclient import TestClient
from core.matnexus import read_material
from server.main import app

slug, port, release, engine = sys.argv[1:]
if not callable(read_material) or not Path("dist/index.html").is_file():
    raise SystemExit("공통 물성 조회 또는 화면 파일이 없습니다.")
with TestClient(app, base_url="http://127.0.0.1:" + port) as client:
    response = client.get("/api/health", follow_redirects=False)
    if response.status_code != 200:
        raise SystemExit(f"{slug} /api/health HTTP {response.status_code}")
    data = response.json()
    if data.get("status") != "ok" or data.get("service") != slug or data.get("release") != release:
        raise SystemExit("상태 응답이 대상 앱 또는 지정 판과 다릅니다.")
    if slug == "pcbforge" and (not engine or data.get("engine_commit") != engine):
        raise SystemExit("PCB 엔진 버전이 배포 기록과 다릅니다.")
"""


def check_part(name, source, bundle, core, run_image):
    port, extras = _PARTS[name]
    slug = name.lower()
    dist, = bundle.glob("dist-*")
    info = dict(line.split("=", 1) for line in (dist / "BUILD_INFO").read_text().splitlines())
    root = f"/opt/{slug}"
    image = dist / "runtime.sif"
    if name != "PackageForge":
        root += "/app"
        image, = bundle.glob("runtime/*/runtime.sif")
        if image.parent.name != info["runtime"]:
            raise ValueError(f"{name} 실행 이미지와 배포 기록이 다릅니다.")
    # PackageForge의 /opt/packageforge/vendor가 가려지지 않도록 하위 경로만 연결한다.
    binds = [f"{source / p}:{root}/{p}:ro" for p in ("server", *extras)]
    binds += [f"{core / p}:{root}/core/{p}:ro" for p in ("__init__.py", "matnexus.py")]
    binds.append(f"{dist}/dist:{root}/dist:ro")
    if name in ("InterconnectForge", "BatteryForge"):
        binds.append(f"{dist}/KooRemapper:{root}/KooRemapper:ro")
    if name == "PCBForge":
        binds.append(f"{dist}/engine:{root}/engine:ro")
    with TemporaryDirectory() as data:
        binds.append(f"{data}:/var/lib/{slug}:rw")
        env = {name.upper() + "_TRIAL": "1", name.upper() + "_RELEASE": dist.name, "PCBFORGE_MEMORY_GB": "2"}
        run_image(image, "/usr/bin/python3.10", "-B", "-c", _PROBE, slug, str(port), dist.name,
                  info.get("engine", ""), binds=binds, env=env, cwd=root)
