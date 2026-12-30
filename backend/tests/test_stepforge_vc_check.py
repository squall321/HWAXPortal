# 실제 제품 이름이나 CAD 없이 VC 자동 갱신 시험의 통과·실패·보류를 구별한다.
import runpy
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "infra/scripts/stepforge-vc-check.py"
check = runpy.run_path(str(SCRIPT))
vc = "/trial/sub/set.stp/part#2"
twin = "/trial/sub/set.stp/part"


def test_single_selected_occurrence():
    before = {vc: b"a", twin: b"a"}
    after = {vc: b"b", twin: b"a"}
    assert check["verify"](vc, before, after, before, after, after, (1, 2, 2)) == 2


@pytest.mark.parametrize("problem", [
    "wrong_path", "stale", "reopened", "missing", "same", "neighbour", "version", "version_back",
])
def test_cannot_pass_with_incomplete_or_stale_evidence(problem):
    before = {vc: b"a", twin: b"a"}
    after = {vc: b"b", twin: b"a"}
    if problem == "same":
        after = before
    if problem == "neighbour":
        after[twin] = b"b"
    screen = after.copy()
    if problem == "missing":
        del screen[twin]
    if problem == "stale":
        screen = before
    versions = {"version": (1, 1, 1), "version_back": (1, 2, 1)}.get(problem, (1, 2, 2))
    with pytest.raises(check["Mismatch"]):
        check["verify"](twin if problem == "wrong_path" else vc, before, after, before,
                        screen, before if problem == "reopened" else after, versions)


def test_no_evidence_is_not_a_pass(tmp_path):
    assert check["run"](tmp_path) == 2


def test_capture_requires_announcement_and_ignores_other_responses(tmp_path):
    from types import SimpleNamespace

    collect = runpy.run_path(str(SCRIPT.with_name("stepforge-vc-capture.py")))["collect"]
    base = "https://example.invalid/apps/step_forge"
    callbacks = {}
    page = SimpleNamespace(
        url=f"{base}/view/trial", on=callbacks.__setitem__,
        remove_listener=lambda name, fn: callbacks.pop(name),
        locator=lambda _: SimpleNamespace(first=SimpleNamespace(wait_for=lambda **kw: None)),
        evaluate=lambda *_: None,
    )

    def navigate(*args, **kw):
        if announced:
            callbacks["console"](SimpleNamespace(text="vc-check:2"))
        for address in (base, base.replace("example.", "other.")):
            for project in ("trial", "another"):
                callbacks["response"](SimpleNamespace(
                    url=f"{address}/api/projects/{project}/artifacts/glb/a?v=2",
                    status=200, body=lambda: b"glTF",
                ))

    page.wait_for_event = navigate
    folder = tmp_path / "view"
    announced = False
    with pytest.raises(ValueError, match="자동 갱신 신호"):
        collect(page, page.url, folder, automatic=True)
    assert not folder.exists() and not callbacks
    announced = True
    collect(page, page.url, folder, automatic=True)
    assert (folder / "v.txt").read_text() == "2"
    assert len(list(folder.glob("*.glb"))) == 1
    assert not callbacks


def test_update_proposes_without_running_product_test():
    root = SCRIPT.parents[2]
    proposal = "docs/cae00-inbox/2026-12-30-stepforge-vc-auto-view.md"
    text = (root / proposal).read_text(encoding="utf-8")
    assert SCRIPT.name in text and "stepforge-vc-capture.py" in text
    source = (SCRIPT.parent / "update-all.sh").read_text(encoding="utf-8")
    tail = source[source.rindex('if [ "$FAIL" = 1 ]; then'):]
    assert "stepforge-vc-check.py" not in source and "stepforge-vc-capture.py" not in source
    for fail, notice, expected in [(0, proposal, True), (1, proposal, False), (0, "", False)]:
        result = subprocess.run(
            ["bash", "-uc", "ok() { :; }\n" + tail],
            env={"FAIL": str(fail), "INBOX_NOTE": notice},
            text=True, capture_output=True, check=False,
        )
        assert result.returncode == fail
        assert ("플랫폼 연동 시험 제안" in result.stdout) == expected
