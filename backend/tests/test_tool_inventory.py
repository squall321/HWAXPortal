# 도구 목록 점검 스크립트(infra/scripts/tool-inventory.py)가 쪽을 붙여 넣기 한도 안으로 나누고 주소를 가리는지 본다
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "infra/scripts/tool-inventory.py"


def _fake_map(n_apps: int = 30, per_app: int = 80) -> dict:
    tmap, areas, tclass = {}, {}, {}
    for a in range(n_apps):
        for t in range(per_app):
            name = f"app{a}_some_reasonably_long_tool_name_{t}"
            tmap[name] = f"heax-app{a}"
            areas[name] = ("cad", "report", "knowledge")[t % 3]
            tclass[name] = {"class": "write" if t % 5 == 0 else "read"}
    apps = [{"app": f"heax-app{a}", "label": f"앱 {a}", "description": f"설명 http://192.0.2.10:8080/x 와 198.51.100.7 을 쓴다 {a}",
             "tool_count": per_app, "reachable": True} for a in range(n_apps)]
    return {"map": tmap, "areas": areas, "tool_class": tclass, "write": [], "apps": apps,
            "area_meta": [{"area": "cad", "label": "CAD"}, {"area": "report", "label": "보고서"}, {"area": "knowledge", "label": "지식"}],
            "unclassified": [], "views": ["full", "bundle", "light"], "purposes": {"items": [{"key": "p1", "title": "목적 하나"}]},
            "roles": [{"key": "worker", "label": "디지털 워커", "areas": ["cad"], "tool_count": 800},
                      {"key": "report-knowledge", "label": "보고서 · 지식", "areas": ["report", "knowledge"], "tool_count": 1600, "default": True}],
            "default_view": "bundle:report,knowledge"}


def _run(tmp_path, part: int) -> subprocess.CompletedProcess:
    f = tmp_path / "tm.json"
    f.write_text(json.dumps(_fake_map(), ensure_ascii=False), encoding="utf-8")
    # 받기 전 박스에서 쓰는 꼴 그대로 — 표준입력으로 스크립트를 준다(파일 위치에 기대지 않는다)
    return subprocess.run([sys.executable, "-", "--file", str(f), "--part", str(part)], input=SCRIPT.read_text(encoding="utf-8"),
                          capture_output=True, text=True, timeout=60)


def test_쪽은_붙여_넣기_한도_안이고_도구_이름이_빠짐없이_한_번씩_나온다(tmp_path):
    first = _run(tmp_path, 1)
    assert first.returncode == 0, first.stderr
    total = int(first.stdout.split("/", 1)[1].split()[0])
    assert total >= 2, "2,400 개면 여러 쪽이어야 한다"
    seen = []
    for p in range(1, total + 1):
        r = _run(tmp_path, p)
        assert r.returncode == 0 and len(r.stdout) < 40_000, (p, len(r.stdout))
        assert r.stdout.startswith(f"[쪽 {p}/{total}")
        seen += [ln for ln in r.stdout.splitlines() if ln.startswith("- heax-app") and "[" in ln]
    names = [n.rstrip("*") for ln in seen for n in ln.split(": ", 1)[1].split(", ")]
    assert sorted(names) == sorted(_fake_map()["map"]), "E 절에 도구가 빠짐 · 겹침 없이"
    assert sum(ln.count("*") for ln in seen) == 30 * 16, "쓰기 표시"


def test_역할_묶음과_기본_보기를_싣는다(tmp_path):
    first = _run(tmp_path, 1).stdout
    assert "포털 연결의 기본 보기 bundle:report,knowledge" in first and "## A2. 역할 묶음" in first
    assert "| report-knowledge | 보고서 · 지식 | report, knowledge | 1600 | 예 |" in first


def test_주소는_가리고_없는_쪽은_실패로_말한다(tmp_path):
    out = "".join(_run(tmp_path, p).stdout for p in (1, 2))
    assert "192.0.2.10" not in out and "198.51.100.7" not in out and "http://" not in out and "<주소>" in out
    r = _run(tmp_path, 99)
    assert r.returncode == 2 and "쪽은 1 ~" in r.stderr
