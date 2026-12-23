# 자동 파이프라인 — 설계안 세션(덱 후보 · CAD 설계안)이 그 (과제, 차수)의 공식 입력을 덮지 않는다(docs/cad-revision-loop RL-D41)
"""가짜는 진짜 꼴로 — DynaForge auto_changes 의 lineage {derived_from, state, plan_key, kind}(kind 는 12-23 뒤의 파생에만) 와 계보 답(sessions/derive.py lineage — 이월 적용 잡이 없으면 summary 가
null), StepForge get_project_meta 의 variant.variant_of(설계안만) · revision.decided(core/variant_store.meta · mcp_server.revision_meta)."""
from __future__ import annotations

import copy

import pytest
from autopipe_fakes import DROP, SPEC, SRC, T0, FakeAnalysis, FakeSource, Harness, iso

SPEC_DF = {**copy.deepcopy(SPEC), "trigger": {"ready_when": ["kooremapper_mcp.deck_ready"], "quiet_s": 600},
           "steps": [{"id": "a", "kind": "analysis", "app": "thermal_shock_mcp", "profile": "default"}]}
OFFICIAL = {"variant": None, "revision": {"decided": True}}
VARIANT = {"variant": {"variant_of": {"valid": True, "project_id": "sf-p1"}}, "revision": {"decided": False, "why": "정하지 않았다"}}
ORIGIN = {"variant": {"variants": [{"project_id": "v1"}], "variant_count": 1}, "revision": {"decided": False}}       # 설계안을 거느린 원본
SUMMARY = {"plan_key": "a1" * 6, "ok": None, "refusals": {}, "truncated": False}


class DF(FakeSource):
    def __init__(self):
        super().__init__(DROP)
        self.tools = ["auto_changes", "session_lineage"]
        self.lines: dict = {}

    def handle(self, tool, args):
        if tool == "auto_changes":
            return super().handle(tool, args)
        self.calls.append((tool, args))
        sid = args["session_id"]
        if sid not in self.lines:
            return True, "Error executing tool session_lineage: 세션을 찾을 수 없습니다."
        return False, {"session_id": sid, "derived_from": {"session_id": "s0", "plan_key": "a1" * 6, "state": "final"}, "view": "summary", "ancestors": [],
                       "children_total": 0, "head_session_id": sid, "job": None, "summary": self.lines[sid]}

    def put(self, sid, *, linked=None, summary=None, sha="b" * 64, at=T0 + 10, derived=True, state="final", kind=None):
        it = {"subject": {"project": "TASK-A", "revision": "DV1", "refs": {"dynaforge": sid}}, "title": sid, "updated_at": iso(at),
              "inputs": [{"kind": "deck", "ref": sid, "name": "main.k", "sha256": sha, "at": iso(at)}], "ready": {"deck_ready": True, "final": True}}
        if linked:
            it["links"] = {"step_forge": linked}
        if derived:
            it["lineage"] = {"derived_from": "s0", "state": state, "plan_key": "a1" * 6, **({"kind": kind} if kind else {})}
            self.lines[sid] = summary
        self.items.append(it)


def kit(tmp_path, *, mode="off", allowed=None):
    df = DF()
    h = Harness(tmp_path, df, FakeAnalysis("heax-thermal_shock_mcp", sync=True), settings_over={"auto_pipeline_revision_follow": mode}, allowed=allowed)
    h.meta = {"sf-p1": OFFICIAL, "sf-v1": VARIANT}
    plain = h.src.handle

    def handle(tool, args):
        if tool != "get_project_meta":
            return plain(tool, args)
        got = h.meta.get(args["project_id"])
        return (True, "과제를 찾을 수 없다") if got is None else (False, got)
    h.src.tools, h.src.handle = ["auto_changes", "get_project_meta"], handle
    return h, df


def deck(h) -> str:
    return h.store.subject("TASK-A\x1fDV1")["inputs"][DROP][0]["ref"]


@pytest.mark.parametrize("sid, linked, summary, why", [
    ("deck-variant", "sf-p1", None, "덱만 바꾼 일괄 후보 — 묶인 CAD 는 공식 개정 그대로다"),
    ("cad-variant", "sf-v1", SUMMARY, "StepForge 설계안에서 이월한 세션"),
    ("gone-cad", "sf-gone", SUMMARY, "지운 설계안 과제 — 공식 개정이면 과제가 있다"),
    ("no-cad", None, SUMMARY, "묶인 CAD 가 없는 파생")])
def test_설계안_세션은_공식_입력을_덮지_않고_뒤의_줄은_그대로_읽는다(tmp_path, sid, linked, summary, why):
    h, df = kit(tmp_path)
    h.rule(SPEC_DF)
    df.put("official", linked="sf-p1", derived=False)
    df.put(sid, linked=linked, summary=summary, sha="c" * 64, at=T0 + 20)
    df.items.append({**copy.deepcopy(df.items[0]), "subject": {"project": "TASK-B", "revision": "DV1", "refs": {"dynaforge": "other"}}, "updated_at": iso(T0 + 30)})
    out = h.tick(60)
    assert out["sources"][DROP] == "ok" and deck(h) == "official", why
    assert h.store.subject("TASK-B\x1fDV1") is not None and h.store.cursor(DROP) == "3"
    h.tick(700)
    assert {(r["project"], r["revision"]) for r in h.runs()} == {("TASK-A", "DV1"), ("TASK-B", "DV1")} and len(h.runs()) == 2


@pytest.mark.parametrize("meta", [OFFICIAL, ORIGIN, {"variant": VARIANT["variant"], "revision": {"decided": True}}, {"revision": {"decided": True}}])
def test_새_개정으로_이월한_세션과_개정으로_올린_설계안은_공식_입력이다(tmp_path, meta):
    h, df = kit(tmp_path)
    h.rule(SPEC_DF)
    h.meta["sf-p2"] = meta
    df.put("official", linked="sf-p1", derived=False)
    df.put("carried", linked="sf-p2", summary=SUMMARY, sha="c" * 64, at=T0 + 20)
    h.tick(60)
    assert deck(h) == "carried"


def test_파생의_갈래를_적어_주면_계보를_묻지_않고_모르는_낱말이면_묻는다(tmp_path):
    """요약이 없어도 갈래가 이월이면 이월이고(적용 전의 새 세션), 있어도 덱 후보면 후보다 — 갈래가 요약보다 먼저다."""
    h, df = kit(tmp_path)
    h.rule(SPEC_DF)
    df.put("carried", linked="sf-p1", kind="carryover")
    h.tick(60)
    assert deck(h) == "carried" and (h.gw.count("session_lineage"), h.gw.count("get_project_meta")) == (0, 1)
    df.put("cad-variant", linked="sf-v1", summary=SUMMARY, kind="carryover", at=T0 + 20)
    df.put("deck-variant", linked="sf-p1", summary=SUMMARY, kind="variant", at=T0 + 30)
    h.tick(60)
    assert deck(h) == "carried" and (h.gw.count("session_lineage"), h.gw.count("get_project_meta")) == (0, 2)
    df.put("odd", linked="sf-p1", kind="merge", at=T0 + 40)
    h.tick(60)
    assert deck(h) == "carried" and h.gw.count("session_lineage") == 1
    df.put("odd", linked="sf-p1", kind="carryover", at=T0 + 40)          # 같은 시각이라도 갈래가 달라지면 다시 정한다
    h.tick(60)
    assert deck(h) == "odd"


def test_파생이_아닌_세션은_묻지_않고_두_커서는_같은_답을_쓴다(tmp_path):
    h, df = kit(tmp_path, mode="shadow")
    h.rule(SPEC_DF)
    df.put("official", linked="sf-p1", derived=False)
    df.put("carried", linked="sf-p1", summary=SUMMARY, at=T0 + 20)
    df.put("cad-variant", linked="sf-v1", summary=SUMMARY, at=T0 + 30)
    df.put("deck-variant", linked="sf-p1", at=T0 + 40)
    out = h.tick(60)
    assert out["follow"] == "ok" and {r["session_id"] for r in h.store.follow_list(watch="W1")["rows"]} == {"official", "carried"}, \
        "후보 덱을 공식 CAD 개정의 덱으로 등록하지 않는다 — 다음 개정이 후보마다 이월된다"
    assert (h.gw.count("session_lineage"), h.gw.count("get_project_meta")) == (3, 2)
    df.put("cad-variant", linked="sf-v1", summary=SUMMARY, at=T0 + 100)
    h.meta["sf-v1"] = {**VARIANT, "revision": {"decided": True}}
    h.tick(60)
    assert deck(h) == "cad-variant" and h.gw.count("get_project_meta") == 3, "바뀐 세션은 다시 묻는다"


def test_묻지_못하면_커서를_멈추고_까닭을_보이며_풀리면_잇는다(tmp_path):
    allowed = {f"{SRC}:auto_changes", f"{DROP}:auto_changes", f"{DROP}:session_lineage"}
    h, df = kit(tmp_path, allowed=allowed)
    h.rule(SPEC_DF)
    df.put("official", linked="sf-p1", derived=False)
    df.put("cad-variant", linked="sf-v1", summary=SUMMARY, sha="c" * 64, at=T0 + 20)
    out = h.tick(60)
    assert out["sources"][DROP] == "proposal_unknown" and deck(h) == "official" and h.store.cursor(DROP) in (None, ""), out
    err = next(c for c in h.store.cursors() if c["source"] == DROP)["last_error"]
    assert "get_project_meta" in err and "permission" in err
    allowed.add(f"{SRC}:get_project_meta")
    h.gw.unreachable.add(SRC)
    assert h.tick(60)["sources"][DROP] == "proposal_unknown", "StepForge 가 잠깐 없을 때도 짐작하지 않는다"
    h.gw.unreachable.clear()
    assert h.tick(60)["sources"][DROP] == "ok" and deck(h) == "official" and h.store.cursor(DROP) == "2"


def test_update_all_이_기다리면_묻기를_접고_커서는_그대로다(tmp_path):
    h, df = kit(tmp_path)
    h.rule(SPEC_DF)
    df.put("carried", linked="sf-p1", summary=SUMMARY)
    df.put("carried2", linked="sf-p1", summary=SUMMARY, at=T0 + 20)
    ask, h.engine.paused_by = h.engine._proposal, "update-all"

    async def once(*a):
        got = await ask(*a)
        h.engine.paused_until = h.t + 600
        return got
    h.engine._proposal = once
    assert h.tick(60)["sources"][DROP] == "paused" and h.gw.count("session_lineage") == 1 and h.store.cursor(DROP) in (None, "")


def test_그_사이_지운_세션은_넘기지_않는다(tmp_path):
    h, df = kit(tmp_path)
    h.rule(SPEC_DF)
    df.put("official", linked="sf-p1", derived=False)
    df.put("carried", linked="sf-p1", summary=SUMMARY, at=T0 + 20)
    del df.lines["carried"]
    assert h.tick(60)["sources"][DROP] == "ok" and deck(h) == "official"
