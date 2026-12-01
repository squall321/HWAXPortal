# 분석 루틴 보고서가 단계가 받은 그림(원장 결과 끝의 '그림 저장 —' 줄의 ref)을 RA 초안 몫으로 넘기는지(docs/report-figures RF-44)
"""왜 — RF-13 은 분석 루틴의 RA 초안이 그림 길을 타지 않는다고 남겼다(루틴 원장은 글만 둔다). 사용자 결정(12-01) 「짓는다」. 게이트웨이 그림 보관은
도구 결과의 그림을 파일로 두고 결과 끝에 「그림 저장 — fig_… (png · 12 KB) …」 한 줄을 덧붙인다 — 그 줄은 원장 결과 글에 남는다. 포털은 보고서를
렌더할 때 그 ref 를 단계 · 도구와 함께 모아 ra.figures 로 돌려주고(저장본에도), 게이트웨이(routine_report_submit)가 그 사람 명의로 올려 그림 칸으로
싣는다. 주인 · 형식 · 기한 검사는 게이트웨이 몫이다(이 줄은 도구 결과 안이라 앱이 흉내 낼 수 있다). 고정하는 것.
  · 성공한 호출의 그 줄만 · 원장 차례 · ref 마다 하나 · 단계 제목과 도구.
  · 그림이 없으면 ra 칸이 종전과 같다(figures 칸 없음). 끝난 실행에 다시 내면 저장본의 같은 figures.
  · 줄의 꼴은 게이트웨이 _fig_note 와 같다(형제 리포 대조).
"""
import re
from pathlib import Path

import pytest

from app.procedures.routines import figures_of
from tests.test_routines_api import PREFIX, _call, _login, _start, client  # noqa: F401 — client 는 픽스처

_GATEWAY = Path(__file__).resolve().parents[2].parent / "HWAXMcpGateway" / "gateway.py"
R1, R2, R3 = "fig_" + "a" * 22, "fig_" + "b" * 21 + "-", "fig_" + "c" * 20 + "_x"
NOTE = (f"그림 저장 — {R1} (png · 12 KB), {R2} (svg · 3 KB) · 파일로 받기 figure_get · 보고서에 넣기 figure_to_report"
        " (보고서 · 문서에는 png 등 래스터 ref 만 들어간다)")
STEPS = [{"id": "voc", "title": "VOC"}, {"id": "geo", "title": "형상"}]


def _c(cid, step, result, ok=True, backend="heax-step_forge", tool="section_view"):
    return {"call_id": cid, "step_id": step, "backend": backend, "tool": tool, "ok": ok, "result": result}


def test_성공한_호출의_그림_저장_줄에서_ref_를_원장_차례로_하나씩():
    calls = [_c("voc.c1", "voc", '{"rows": 1}'),
             _c("geo.c1", "geo", f'{{"view": "A"}}\n{NOTE}'),
             _c("geo.c2", "geo", f"x\n그림 저장 — {R3} (png · 1 KB), {R1} (png · 12 KB) · 파일로 받기 figure_get", tool="section_batch"),
             _c("geo.c3", "geo", f"그림 저장 — {'fig_' + 'd' * 22} (png · 1 KB)", ok=False),
             _c("geo.c4", "geo", f"본문에 적힌 {'fig_' + 'e' * 22} (png · 1 KB) 는 그림 저장 줄이 아니다\n  그림 저장 — {'fig_' + 'f' * 22} (png)")]
    got = figures_of(STEPS, calls)
    assert got == [{"ref": R1, "step": "geo", "title": "형상", "tool": "heax-step_forge:section_view", "call_id": "geo.c1"},
                   {"ref": R2, "step": "geo", "title": "형상", "tool": "heax-step_forge:section_view", "call_id": "geo.c1"},
                   {"ref": R3, "step": "geo", "title": "형상", "tool": "heax-step_forge:section_batch", "call_id": "geo.c2"}]
    assert figures_of(STEPS, [{**calls[1], "result": None}]) == [] and figures_of(STEPS, []) == []
    assert figures_of(STEPS, [{k: v for k, v in calls[1].items() if k != "result"}]) == [], "결과 글이 없으면(읽지 않은 원장) 없다"


def test_ref_는_정확히_22자_뒤가_괄호일_때만():
    long_ = "fig_" + "a" * 23
    assert figures_of(STEPS, [_c("geo.c1", "geo", f"그림 저장 — {long_} (png · 1 KB), x{R1} (png · 1 KB)")]) == []


def test_보고서는_단계가_받은_그림을_ra_figures_로_돌려주고_저장본에도_남긴다(client):
    c, _ = client
    h = _login(c, "boss@corp.com")
    _, r = _start(c, h=h)
    run_id = r.json()["run"]["id"]
    _call(c, run_id, h=h, result=f'{{"product_code": "SM-S938", "n": 3}}\n{NOTE}')
    c.post(f"{PREFIX}/runs/{run_id}/steps/voc/done", json={"status": "ok", "summary": "VOC 요약 [voc.c1]"}, headers=h)
    c.post(f"{PREFIX}/runs/{run_id}/steps/delib/done", json={"status": "skipped"}, headers=h)
    rep = c.post(f"{PREFIX}/runs/{run_id}/report", json={"sections": {"insight": "스웰링 [voc.c1]"}}, headers=h)
    assert rep.status_code == 200, rep.text
    figs = rep.json()["ra"]["figures"]
    assert [f["ref"] for f in figs] == [R1, R2] and figs[0]["step"] == "voc" and figs[0]["tool"] == "signalforge:search_voc"
    assert figs[0]["call_id"] == "voc.c1" and figs[0]["title"]
    again = c.post(f"{PREFIX}/runs/{run_id}/report", json={}, headers=h)
    assert again.json()["ra"]["figures"] == figs, "끝난 실행에 다시 내면(RA 'ask' 의 나중 올리기) 같은 그림"


def test_그림이_없으면_ra_칸이_종전과_같다(client):
    c, _ = client
    h = _login(c, "boss@corp.com")
    _, r = _start(c, h=h)
    run_id = r.json()["run"]["id"]
    _call(c, run_id, h=h)
    c.post(f"{PREFIX}/runs/{run_id}/steps/voc/done", json={"status": "ok", "summary": "VOC 요약 [voc.c1]"}, headers=h)
    c.post(f"{PREFIX}/runs/{run_id}/steps/delib/done", json={"status": "skipped"}, headers=h)
    ra = c.post(f"{PREFIX}/runs/{run_id}/report", json={}, headers=h).json()["ra"]
    assert set(ra) == {"upload", "title", "blocks", "tags"}


def test_줄의_꼴은_게이트웨이_그림_보관과_같다():
    if not _GATEWAY.exists():
        pytest.skip(f"형제 리포 없음: {_GATEWAY}")
    src = _GATEWAY.read_text(encoding="utf-8")
    assert 'kept = [f"{ref} ({mime.split(\'/\')[1].split(\'+\')[0]} · {_fig_size(n)})"' in src, "ref 뒤 ' (' 꼴이 바뀌었다 — figures_of 도 고쳐라"
    assert 'return ("그림 저장 — " + ", ".join(kept)' in src
    m = re.search(r'_FIG_REF_RE = re\.compile\(r"(fig_\[A-Za-z0-9_-\]\{22\})"\)', src)
    assert m, "게이트웨이 ref 꼴(fig_ + 22자)이 바뀌었다 — figures_of 도 고쳐라"
