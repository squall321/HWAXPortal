# 게이트웨이 /tools-map 을 읽어 도구 전부를 앱 · 영역 · 읽기/쓰기로 정리해 붙여 넣기 좋은 쪽으로 나눠 찍는 읽기 전용 점검(묶음 보기 설계용)
"""cae00 에서 dev 로 도구 목록 전체를 사람이 붙여 넣어 옮길 때 쓴다(사용자 요청 12-04 — 역할별 묶음 보기 설계).

- 게이트웨이의 무인증 로컬 창구 `GET /tools-map` 하나만 읽는다. 쓰기 · 토큰 · 재기동 없음.
- 붙여 넣기는 5만 자에서 표시 없이 잘린다 — 쪽마다 38,000 자 안쪽으로 나눠 `--part N` 으로 하나씩 찍는다(쪽 머리에 N/전체).
- 주소처럼 보이는 글(http://… · 숫자 IP)은 가린다. 사람 이름 · 토큰은 /tools-map 에 없다.

받기 전 박스에서도 돈다(파일 위치에 기대지 않는다):
    git fetch -q origin && git show origin/main:infra/scripts/tool-inventory.py | python3 - --part 1
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import urllib.request
from collections import Counter, defaultdict

PART_CHARS = 38_000
_ADDR = re.compile(r"https?://\S+|\b\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?\b")


def _clean(s: object, limit: int = 160) -> str:
    t = _ADDR.sub("<주소>", " ".join(str(s or "").split()))
    t = t.replace("|", "/")
    return t if len(t) <= limit else t[: limit - 1] + "…"


def _blocks(d: dict) -> list[str]:
    tmap: dict = d.get("map") or {}
    areas: dict = d.get("areas") or {}
    tclass: dict = d.get("tool_class") or {}
    writes = set(d.get("write") or [])
    apps = d.get("apps") or []
    area_meta = {a.get("area"): a for a in (d.get("area_meta") or [])}
    unclassified = d.get("unclassified") or []
    purposes = (d.get("purposes") or {}).get("items") or []

    def is_write(name: str) -> bool:
        c = (tclass.get(name) or {}).get("class")
        return name in writes or c in ("write", "destructive")

    by_app: dict[str, list[str]] = defaultdict(list)
    for name, app in tmap.items():
        by_app[app].append(name)

    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    out: list[str] = []
    out.append(
        f"# 게이트웨이 도구 목록 — {now}\n\n"
        f"- 도구 {len(tmap)} · 앱(백엔드) {len(by_app)} · 영역 {len(area_meta)} · 미분류 {len(unclassified)} · 쓰기 {sum(is_write(n) for n in tmap)}\n"
        f"- 보기 {', '.join(d.get('views') or [])} · 목적 {len(purposes)}"
        + (f" · 포털 연결의 기본 보기 {d.get('default_view')}" if d.get("default_view") else "") + "\n"
    )

    lines = ["## A. 앱별\n", "| 앱 | 라벨 | 역할 | 도구 | 쓰기 | 닿음 | 영역 분포 |", "|---|---|---|---|---|---|---|"]
    meta = {a.get("app"): a for a in apps}
    for app in sorted(by_app, key=lambda a: -len(by_app[a])):
        m = meta.get(app) or {}
        names = by_app[app]
        dist = Counter(areas.get(n) or "?" for n in names)
        lines.append(
            f"| {app} | {_clean(m.get('label'), 40)} | {_clean(m.get('role'), 20)} | {len(names)} | {sum(is_write(n) for n in names)} | "
            f"{'예' if m.get('reachable', True) else '아니오'} | {' '.join(f'{k}×{v}' for k, v in dist.most_common())} |"
        )
    out.append("\n".join(lines) + "\n")

    lines = ["## B. 앱 설명\n"]
    for app in sorted(by_app, key=lambda a: -len(by_app[a])):
        m = meta.get(app) or {}
        lines.append(f"- {app} — {_clean(m.get('description'), 220)}")
    out.append("\n".join(lines) + "\n")

    lines = ["## C. 영역별\n", "| 영역 | 라벨 | 도구 | 쓰기 | 앱(도구 수) |", "|---|---|---|---|---|"]
    by_area: dict[str, list[str]] = defaultdict(list)
    for n in tmap:
        by_area[areas.get(n) or "?"].append(n)
    for area in sorted(by_area, key=lambda a: -len(by_area[a])):
        names = by_area[area]
        per_app = Counter(tmap[n] for n in names)
        lines.append(
            f"| {area} | {_clean((area_meta.get(area) or {}).get('label'), 30)} | {len(names)} | {sum(is_write(n) for n in names)} | "
            f"{', '.join(f'{a}({c})' for a, c in per_app.most_common())} |"
        )
    out.append("\n".join(lines) + "\n")

    roles = [r for r in d.get("roles") or [] if isinstance(r, dict)]
    if roles:
        # 역할 묶음(HWAXPortal docs/token-saving TS-22) — 묶음 도구 수는 게이트웨이가 센 것(권한 · 끄기 거르기 전, 게이트웨이 자체 도구 빼고 · 형제는 읽기만)
        lines = ["## A2. 역할 묶음\n", "| 역할 | 라벨 | 영역 | 묶음 도구 | 기본 |", "|---|---|---|---|---|"]
        for r in roles:
            lines.append(f"| {_clean(r.get('key'), 32)} | {_clean(r.get('label'), 30)} | {', '.join(map(str, r.get('areas') or []))} | "
                         f"{r.get('tool_count', '?')} | {'예' if r.get('default') else ''} |")
        out.append("\n".join(lines) + "\n")

    if purposes:
        lines = ["## D. 목적(목적 보기의 단위)\n"]
        for p in purposes:
            lines.append(f"- {p.get('key')} — {_clean(p.get('title'), 60)}")
        out.append("\n".join(lines) + "\n")

    lines = ["## E. 도구 이름 전부 — 앱 · 영역별(* = 쓰기)\n"]
    for app in sorted(by_app, key=lambda a: -len(by_app[a])):
        grp: dict[str, list[str]] = defaultdict(list)
        for n in sorted(by_app[app]):
            grp[areas.get(n) or "?"].append(n + ("*" if is_write(n) else ""))
        for area in sorted(grp, key=lambda a: -len(grp[a])):
            lines.append(f"- {app} [{area}] {len(grp[area])}: {', '.join(grp[area])}")
    out.append("\n".join(lines) + "\n")
    return out


def _paginate(blocks: list[str], limit: int = PART_CHARS) -> list[str]:
    """블록을 쪽으로 — 한 블록이 넘치면 줄 단위로 자른다(줄은 자르지 않는다)."""
    parts: list[str] = []
    cur = ""
    for b in blocks:
        for line in b.splitlines(keepends=True):
            if cur and len(cur) + len(line) > limit:
                parts.append(cur)
                cur = ""
            cur += line
        cur += "\n"
    if cur.strip():
        parts.append(cur)
    return parts


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--url", default="http://127.0.0.1:9110/tools-map")
    ap.add_argument("--file", help="창구 대신 저장해 둔 /tools-map JSON 파일을 읽는다")
    ap.add_argument("--part", type=int, default=1, help="찍을 쪽(1부터)")
    a = ap.parse_args(argv)
    try:
        if a.file:
            d = json.load(open(a.file, encoding="utf-8"))
        else:
            with urllib.request.urlopen(a.url, timeout=30) as r:
                d = json.load(r)
    except Exception as exc:  # noqa: BLE001 — 사람이 읽을 한 줄로
        print(f"✗ /tools-map 을 못 읽었다({type(exc).__name__}: {_clean(exc, 120)}) — 게이트웨이가 떠 있는지(:9110) 본다", file=sys.stderr)
        return 2
    parts = _paginate(_blocks(d))
    if not 1 <= a.part <= len(parts):
        print(f"✗ 쪽은 1 ~ {len(parts)} 이다", file=sys.stderr)
        return 2
    print(f"[쪽 {a.part}/{len(parts)} — 다음 쪽은 --part {a.part + 1}]" if a.part < len(parts) else f"[쪽 {a.part}/{len(parts)} — 끝]")
    print(parts[a.part - 1])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
