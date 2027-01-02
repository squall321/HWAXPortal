#!/usr/bin/env python3
# 하우징포지 설치판·기동·포털 연결·권한 설정을 계정이나 환경 변경 없이 구분한다.
"""포털 루트에서 python3 -B infra/scripts/check-housingforge.py. 정상 0, 점검 필요 1, 설정 판독 실패 2."""
import json
import os
import re
import socket
from http.client import HTTPConnection, HTTPException
from pathlib import Path

try:
    import yaml
except ImportError:
    print("PyYAML이 있는 포털 backend/.venv/bin/python으로 실행하세요.")
    raise SystemExit(2) from None

RELEASE = re.compile(r"HousingForge-[0-9a-f]{7,40}-[0-9a-f]{7,40}-portal")
ROUTE = "housingforge=http://127.0.0.1:8759/"


def read(path):
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return ""


def health(port, path):
    # 쿠키, 프록시, 리다이렉트 없이 루프백만 사용한다. 포털 기본 HTML도 200일 수 있다.
    conn = HTTPConnection("127.0.0.1", port, timeout=3)
    try:
        conn.request("GET", path)
        response = conn.getresponse()
        if response.status != 200:
            return f"HTTP {response.status}"
        body = json.loads(response.read(4096))
        if not isinstance(body, dict) or body.get("service") != "housingforge":
            return "다른 서비스 응답"
        release = body.get("release")
        if body.get("status") == "ok" and isinstance(release, str) and RELEASE.fullmatch(release):
            return release
        return "상태 응답 불일치"
    except (OSError, HTTPException):
        return "응답 없음"
    except (ValueError, RecursionError):
        return "상태 JSON 아님"
    finally:
        conn.close()


def diagnose(root):
    config = root / "backend/config"
    env = {}
    for line in read(root / "infra/.env").splitlines():
        key, _, value = line.strip().removeprefix("export ").partition("=")
        if key in ("HF_DIR", "HOUSINGFORGE_ENABLED", "HTTP_PORT"):
            env[key] = value.split(" #", 1)[0].strip().strip("\"'")
    port = int(env.get("HTTP_PORT") or 8088)
    if not 1 <= port <= 65535:
        raise ValueError
    base = Path(os.getenv("HF_DIR") or env.get("HF_DIR") or root.parent / "HousingForge")
    current = base / ".data/hwax/current"
    script = read(root / "infra/scripts/deploy-housingforge.sh")
    pin = re.search(r"^release=(.+)$", script, re.MULTILINE)
    expected = pin[1] if pin and RELEASE.fullmatch(pin[1]) else "설치판 지정 없음"
    name = current.resolve().name
    installed = name if current.is_dir() and RELEASE.fullmatch(name) else "설치 확인 불가"
    flag = os.getenv("HOUSINGFORGE_ENABLED") or env.get("HOUSINGFORGE_ENABLED", "")
    if flag not in ("", "1") or os.getenv("NO_RESTART") == "1":
        auto = "HOUSINGFORGE_ENABLED 및 NO_RESTART 확인"
    elif flag == "1" or current.exists() or socket.gethostname().split(".")[0] == "cae00":
        auto = "대상"
    else:
        auto = "최초 설치 대상 밖"

    routes = [line.strip() for file in ("routes.env", "routes.local.env")
              for line in read(config / file).splitlines()
              if line.partition("=")[0].strip().split("/")[0] == "housingforge"]
    direct = health(8759, "/api/health")
    ingress = health(port, "/housingforge/api/health") if routes == [ROUTE] else "경로 확인 후 점검"
    systems = yaml.safe_load(read(config / "systems.yaml")) or {}
    tiles = [s for s in systems.get("systems", []) if s["id"] == "housingforge"]
    tile = (len(tiles) == 1 and tiles[0].get("integration_type") == "proxy"
            and tiles[0].get("enabled", True) and tiles[0].get("status") == "available")
    platforms = {}
    for file in ("access.yaml", "access.local.yaml"):
        doc = yaml.safe_load(read(config / file)) or {}
        platforms.update({p["id"]: p for p in doc.get("platforms", [])})
    owners = {k for k, p in platforms.items() if "housingforge" in p.get("systems", [])}
    print(f"자동 설치 {auto}. 기대판 {expected}. 설치판 {installed}.")
    print(f"서비스 {direct}. 포털 경유 {ingress}.")
    print("카탈로그 등록." if tile else "카탈로그 등록 확인 필요.")
    print("경로 정상." if routes == [ROUTE] else "경로 누락." if not routes else "경로 대상 불일치 또는 중복.")
    print("StepForge 권한 필요. 개별 계정은 조회하지 않았습니다." if owners == {"stepforge"}
          else "권한표에서 HousingForge와 StepForge 연결을 점검하세요.")
    if auto != "대상" or expected != installed or direct != installed:
        print("설치 위치와 갱신 기록을 확인하고 기존 작업이 끝난 뒤 필요하면 update-all을 실행하세요.")
        return 1
    if not tile or owners != {"stepforge"} or routes != [ROUTE] or ingress != direct:
        print("포털 경로·카탈로그와 재기동 보류 기록을 확인하세요. 기존 경로와 권한은 보존하세요.")
        return 1
    print("설치와 연결은 정상입니다. 타일이 안 보이면 포털 로그인과 StepForge 권한을 확인하세요.")
    return 0


def main():
    try:
        return diagnose(Path(os.getenv("PORTAL_DIR") or Path(__file__).resolve().parents[2]))
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, AttributeError, yaml.YAMLError):
        print("설치 설정이나 카탈로그 판독 실패. 포털 경로와 설정 파일 형식·읽기 권한을 확인하세요.")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
