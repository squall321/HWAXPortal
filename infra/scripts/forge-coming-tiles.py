#!/usr/bin/env python3
# 아직 화면이 없는 새 포지를 이 박스의 앱 화면에 「곧 공개」 타일로 더하고, 권한표에도 적는다. --apply 가 없으면 확인만 한다.
#
# 추적 파일(systems.yaml)에 적지 않는 까닭 — 앱이 설치될 때 제 register_hwax.py 가 박스 파일에 스스로 더하는데, 추적 파일에 같은 id 가
# 있으면 멈춘다(docs/forge-rollout FR-1). 박스 파일의 이 줄은 그 스크립트가 그대로 두고, 주소(routes.local.env)가 생기면 저절로 열린다.
# 권한표(access.local.yaml)에 없는 타일은 허가와 무관하게 모두에게 보인다 — 그래서 함께 적는다. 줄의 꼴이 앱의 register_hwax.py 와
# 한 칸이라도 다르면 그 스크립트가 멈추므로 똑같이 쓴다({id, label, systems:[id], gateway:[id]}).
import json
import os
import stat
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

import yaml

CONFIG = Path(os.environ.get("HWAX_PORTAL_CONFIG") or Path(__file__).resolve().parents[2] / "backend/config")
# id · 이름 · 한 줄 · 설명 · 색. 글은 각 앱의 plan.md 「한눈에」 에서 옮겼다
COMING = [
    ("powerforge", "PowerForge", "전압을 바꾸고 지키는 전원 회로 설계", "전지나 어댑터의 전압을 칩이 쓰는 전압으로 바꾸는 변환기, 이상할 때 끊는 보호, 전원이 켜지는 순서를 설계합니다.", "amber"),
    ("displayforge", "DisplayForge", "LED와 화면 패널의 구조와 밝기", "LED, 그림판, 휴대폰급 표시 패널의 층을 다루고, 흐르는 전류와 밝기, 보이는 그림을 계산합니다.", "sky"),
    ("cameraforge", "CameraForge", "카메라 모듈의 센서 출력과 쌓는 구조", "렌즈, 이미지 센서, 초점 구동기, 홀더를 쌓은 카메라 모듈에서 센서가 그림을 내주는 방법과 렌즈와 센서 사이의 거리를 정합니다.", "indigo"),
    ("actuatorforge", "ActuatorForge", "전기를 움직임으로 바꾸는 부품", "회전 모터, 진동자, 카메라 초점 구동기의 힘과 움직임을 계산합니다.", "teal"),
    ("speakerforge", "SpeakerForge", "스피커와 리시버의 움직임과 소리", "스피커와 리시버가 전기를 움직임으로, 움직임을 소리로 바꾸는 과정을 다룹니다.", "rose"),
    ("sensorforge", "SensorForge", "온도와 움직임을 재는 모듈", "칩, 작은 기판, 구멍, 하우징을 합친 센서 모듈이 읽은 값과 실제 값이 얼마나, 왜 다른지 답합니다.", "cyan"),
    ("shieldingforge", "ShieldingForge", "실드캔과 차폐 시트, 접지 접촉 설계", "실드캔, 차폐 시트, 개스킷, 접지 접촉이 전자파를 얼마나 막는지 설계합니다.", "violet"),
    ("performanceforge", "PerformanceForge", "방열 설계가 성능에 주는 영향", "AP 패키지와 기판, 방열 설계를 바꿔 가며 온도와 클럭, 작업이 끝나는 시간을 함께 견줍니다.", "emerald"),
]


def tile(name: str, tagline: str, description: str, accent: str) -> dict:
    return {"name": name, "tagline": tagline, "description": description, "category": "Engineering", "accent": accent,
            "integration_type": "external-url", "status": "coming_soon"}


def write(path: Path, text: str) -> None:
    with NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as out:
        out.write(text)
        os.fchmod(out.fileno(), stat.S_IMODE(path.stat().st_mode) if path.exists() else 0o644)
    os.replace(out.name, path)


def read(path: Path) -> tuple[str, dict]:
    if path.is_symlink():
        raise SystemExit(f"{path.name} 이 링크다 — 멈춘다.")
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    return text, yaml.safe_load(text) or {}


def with_rows(text: str, rows: list) -> str:
    """platforms 목록에만 줄을 넣는다 — 다른 절과 주석은 그대로 둔다."""
    lines = [json.dumps(r, ensure_ascii=False) for r in rows]
    if "platforms" not in (yaml.safe_load(text) or {}):
        return text + ("" if not text or text.endswith("\n") else "\n") + "platforms:\n" + "".join(f"  - {x}\n" for x in lines)
    node = next(v for k, v in yaml.compose(text).value if k.value == "platforms")
    if not isinstance(node, yaml.SequenceNode) or (node.flow_style and node.value):
        raise SystemExit("access.local.yaml 의 platforms 모양이 달라 멈춘다 — 손으로 본다.")
    pos = node.start_mark.index
    if node.flow_style:                      # platforms: []
        return text[:pos] + "\n" + "\n".join(f"  - {x}" for x in lines) + text[node.end_mark.index:]
    return text[:pos] + "".join(f"- {x}\n{' ' * node.start_mark.column}" for x in lines) + text[pos:]


def main() -> int:
    apply = "--apply" in sys.argv[1:]
    tracked = {s["id"] for s in yaml.safe_load((CONFIG / "systems.yaml").read_text(encoding="utf-8"))["systems"]}
    tiles, access = CONFIG / "systems.local.yaml", CONFIG / "access.local.yaml"
    tile_text, have = read(tiles)
    access_text, policy = read(access)
    rows = policy.get("platforms") or []
    known = {s for r in rows for s in (r.get("systems") or [])} | {r.get("id") for r in rows}
    new = {i: tile(*rest) for i, *rest in COMING if i not in have and i not in tracked}
    new_rows = [{"id": i, "label": name, "systems": [i], "gateway": [i]} for i, name, *_ in COMING if i not in known and i not in tracked]
    lacking = {r["id"] for r in new_rows}
    for i, *_ in COMING:
        print(f"  {i:<16} 타일 {'더할 것' if i in new else '이미 있다'} · 권한 {'더할 것' if i in lacking else '이미 있다'}")
    if not (new or new_rows) or not apply:
        print("확인만 했다. 더하려면 --apply." if new or new_rows else "더할 것이 없다.")
        return 0
    # 권한을 먼저 적는다 — 타일만 적힌 틈이 있으면 그동안 모두에게 보인다
    if new_rows:
        text = with_rows(access_text, new_rows)
        got = yaml.safe_load(text)
        if {k: v for k, v in got.items() if k != "platforms"} != {k: v for k, v in policy.items() if k != "platforms"} \
                or got["platforms"] != [*new_rows, *rows]:
            raise SystemExit("access.local.yaml 의 모양이 달라 멈춘다 — 손으로 본다.")
        write(access, text)
    if new:
        text = tile_text + ("" if not tile_text or tile_text.endswith("\n") else "\n")
        text += "".join(f"{i}: {json.dumps(t, ensure_ascii=False)}\n" for i, t in new.items())
        if yaml.safe_load(text) != {**have, **new}:
            raise SystemExit(f"{tiles.name} 의 모양이 달라 멈춘다 — 손으로 본다.")
        write(tiles, text)
    print(f"타일 {len(new)}개 · 권한 {len(new_rows)}개를 더했다. 포털을 다시 띄우면 보인다.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
