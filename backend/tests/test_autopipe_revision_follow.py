# 자동 개정 따라가기 HB-RL2 W1 그림자 — DynaForge 원천을 따로 둔 커서로 읽어 「묶인 세션의 덱을 그 StepForge 개정에 등록했을 것」 만 원장에(docs/cad-revision-loop RL-D22)
"""가짜는 진짜 꼴로 — DynaForge auto_changes 항목은 KooRemapper modules/auto/services.py changes() 꼴 그대로다(subject.refs.dynaforge ·
inputs[{kind: deck|file, ref: 파일 id, name, sha256, at}] · ready.deck_ready(덱 꼴 입력이 하나) · links.step_forge(묶인 개정이 있을 때만))."""
from __future__ import annotations

import pytest
from autopipe_fakes import DROP, SRC, T0, FakeSource, Harness, iso

from app.autopipe import contract as C
from app.autopipe import revision as RF
from app.config import Settings

FOLLOW_KEY = RF.CURSOR_PREFIX + DROP


def df_item(sid: str, *, linked: str | None = "sf-p1", decks=(("model.k", "a" * 64),), files=(), at: int = T0) -> dict:
    inputs = [{"kind": "deck", "ref": f"{sid}-d{i}", "name": n, "sha256": s, "at": iso(at)} for i, (n, s) in enumerate(decks)]
    inputs += [{"kind": "file", "ref": f"{sid}-f{i}", "name": n, "sha256": "f" * 64, "at": iso(at)} for i, n in enumerate(files)]
    it = {"subject": {"project": None, "revision": None, "refs": {"dynaforge": sid}}, "inputs": inputs,
          "ready": {"deck_ready": len(decks) == 1}, "updated_at": iso(at), "title": f"세션 {sid}"}
    if linked:
        it["links"] = {"step_forge": linked}
    return it


def harness(tmp_path, mode: str | None = "shadow") -> tuple[Harness, FakeSource]:
    df = FakeSource(DROP)
    h = Harness(tmp_path, df, settings_over={} if mode is None else {"auto_pipeline_revision_follow": mode})
    return h, df


def tick(h: Harness) -> dict:
    return h.loop.run_until_complete(h.engine.tick())


def rows(h: Harness, **kw) -> dict[str, dict]:
    return {r["session_id"]: r for r in h.store.follow_list(**kw)["rows"]}


def test_꺼져_있으면_DynaForge_를_따라가기로_읽지도_않는다(tmp_path):
    h, df = harness(tmp_path, mode=None)
    df.items.append(df_item("s1"))
    out = tick(h)
    assert "follow" not in out and df.calls == [] and h.store.follow_list()["total"] == 0
    assert Settings(_env_file=None).auto_pipeline_revision_follow == "off", "기본 꺼짐"


def test_그림자는_묶인_세션의_덱을_등록했을_것으로만_적고_쓰기는_0(tmp_path, caplog):
    h, df = harness(tmp_path)
    df.items += [df_item("s1"), df_item("s2", linked=None), df_item("s3", decks=(("main.k", "b" * 64), ("parts.k", "c" * 64))),
                 df_item("s4", decks=(), files=("mesh.inp",)), df_item("s5", files=("mat.csv",))]
    out = tick(h)
    assert out["follow"] == "ok", out
    got = rows(h)
    assert set(got) == {"s1", "s3", "s4", "s5"}, "묶이지 않은 세션(s2)은 적지 않는다"
    assert (got["s1"]["state"], got["s1"]["deck"], got["s1"]["deck_sha256"], got["s1"]["sf_project"], got["s1"]["mode"]) == \
        ("would_register", "model.k", "a" * 64, "sf-p1", "shadow")
    assert (got["s3"]["state"], got["s3"]["reason"], got["s3"]["n_decks"]) == ("blocked", "main_deck_ambiguous", 2), "주 덱을 짐작하지 않는다"
    assert (got["s4"]["state"], got["s4"]["reason"]) == ("blocked", "no_deck")
    assert got["s5"]["state"] == "would_register" and got["s5"]["deck"] == "model.k", "덱 아닌 입력은 세지 않는다"
    assert {o for _bk, o, _a in h.gw.calls} == {"auto_changes"}, "그림자는 원천을 읽기만 한다 — 다른 도구 0"
    assert any(t == f"tok-follow-{DROP}" for t in h.gw.tokens), "서비스 토큰은 따라가기 몫(run=follow)으로 찍는다"
    assert h.store.follow_list(state="blocked")["total"] == 2 and h.store.follow_counts() == {"W1": {"would_register": 2, "blocked": 2}}
    assert not [r for r in caplog.records if "개정 따라가기" in r.getMessage()], \
        "묶이지 않은 세션은 오류 없이 건너뛴다(원장 제약에 기대지 않는다 — 줄 실패 로그 0)"


def test_같은_내용은_그대로이고_덱이_바뀌면_같은_줄을_고쳐_사건을_남긴다(tmp_path):
    h, df = harness(tmp_path)
    df.items.append(df_item("s1"))
    tick(h)
    first = rows(h)["s1"]
    assert [e["kind"] for e in first["events"]] == ["seen"]
    h.t += 60
    df.items.append(df_item("s1"))                        # 앱이 같은 세션을 다시 냈다(같은 내용)
    tick(h)
    again = rows(h)["s1"]
    assert again["events"] == first["events"] and again["updated_at"] == first["updated_at"], "같은 내용이면 줄을 건드리지 않는다"
    h.t += 60
    df.items.append(df_item("s1", decks=(("model.k", "d" * 64),)))
    tick(h)
    now = rows(h)["s1"]
    assert now["deck_sha256"] == "d" * 64 and [e["kind"] for e in now["events"]] == ["seen", "deck_changed"] and now["updated_at"] == h.t
    h.t += 60
    df.items.append(df_item("s1", decks=(("model.k", "d" * 64), ("inc.k", "e" * 64))))
    tick(h)
    last = rows(h)["s1"]
    assert (last["state"], last["reason"], last["deck"]) == ("blocked", "main_deck_ambiguous", None)
    assert [e["kind"] for e in last["events"]][-1] == "state", "그림자 줄의 상태가 바뀌면 사건"


def test_다른_개정에_다시_묶이면_새_줄이고_앞_줄은_이력으로_남는다(tmp_path):
    h, df = harness(tmp_path)
    df.items.append(df_item("s1", linked="sf-p1"))
    tick(h)
    h.t += 60
    df.items.append(df_item("s1", linked="sf-p2"))
    tick(h)
    got = {(r["session_id"], r["sf_project"]) for r in h.store.follow_list()["rows"]}
    assert got == {("s1", "sf-p1"), ("s1", "sf-p2")}


def test_따라가기_커서는_규칙의_원천_커서와_따로라_나중에_켜도_처음부터_본다(tmp_path):
    h, df = harness(tmp_path)
    df.items += [df_item("s1"), df_item("s2")]
    h.store.cursor_ok(DROP, "2", T0 - 10)                 # 해석 규칙이 이미 끝까지 읽은 원천
    tick(h)
    first_since = next(a.get("since") for _bk, o, a in h.gw.calls if o == "auto_changes")
    assert first_since is None and set(rows(h)) == {"s1", "s2"}, "규칙 커서를 따라가지 않는다"
    assert h.store.cursor(DROP) == "2" and h.store.cursor(FOLLOW_KEY) == "2", "두 커서가 따로 간다"
    calls = len(h.gw.calls)
    tick(h)
    assert [a.get("since") for _bk, o, a in h.gw.calls[calls:] if o == "auto_changes"] == ["2"], "다음 박자는 따라가기 커서에서"


@pytest.mark.parametrize("raw, want", [("click", "shadow"), ("auto", "shadow"), ("AUTO ", "shadow"), ("yes", "off"), ("", "off")])
def test_짓지_않은_모드는_그림자로_모르는_값은_꺼짐(tmp_path, raw, want):
    s = Settings(_env_file=None, auto_pipeline_revision_follow=raw)
    assert RF.effective(RF.mode_of(s)) == want
    if want == "shadow":
        h, df = harness(tmp_path, mode=raw)
        df.items.append(df_item("s1"))
        tick(h)
        assert rows(h)["s1"]["mode"] == "shadow" and rows(h)["s1"]["state"] == "would_register", "적은 값이 auto 여도 쓰지 않는다"


def test_원천_앱이_없거나_답이_틀리면_따라가기만_멈추고_해석_박자는_돈다(tmp_path):
    (tmp_path / "bare").mkdir()
    bare = Harness(tmp_path / "bare", settings_over={"auto_pipeline_revision_follow": "shadow"})      # 이 박스 게이트웨이에 DynaForge 가 없다
    out = bare.loop.run_until_complete(bare.engine.tick())
    assert out["follow"] == "no_backend" and "error" not in out
    h, df = harness(tmp_path)
    h.gw.unreachable.add(DROP)
    out = tick(h)
    assert out["follow"] == "unreachable" and "error" not in out and h.store.cursor(FOLLOW_KEY) is None
    h.gw.unreachable.clear()
    df.raw = {"items": "꼴 틀림"}
    out = tick(h)
    assert out["follow"] == "invalid" and h.store.cursor(FOLLOW_KEY) is None, "꼴이 틀리면 커서를 나아가지 않는다"
    errs = {c["source"]: c["last_error"] for c in h.store.cursors()}
    assert "꼴이 틀렸다" in (errs.get(FOLLOW_KEY) or "")


def test_검증기는_links_와_입력_name_을_남기되_지문은_바꾸지_않는다():
    ans = {"items": [df_item("s1", files=("mat.csv",))], "next_since": "1", "complete": True}
    got = C.changes_ok(ans)
    it = got["items"][0]
    assert it["links"] == {"step_forge": "sf-p1"} and [x["name"] for x in it["inputs"]] == ["model.k", "mat.csv"]
    bare = [{k: v for k, v in x.items() if k != "name"} for x in it["inputs"]]
    assert C.fingerprint({DROP: it["inputs"]}) == C.fingerprint({DROP: bare}), "이름은 지문에 넣지 않는다 — 이름만 바뀐 파일로 새 실행이 서지 않게"
    odd = C.changes_ok({"items": [{**df_item("s2"), "links": {"step_forge": ["목록"]}, "inputs": [
        {"kind": "deck", "ref": "r", "name": "x" * 400}]}], "next_since": None, "complete": True})
    assert odd is not None and "links" not in odd["items"][0] and "name" not in odd["items"][0]["inputs"][0], \
        "모르는 꼴의 덧칸은 버린다(답 전체를 버리지 않는다)"
    plain = C.changes_ok({"items": [{"subject": {"project": "P", "revision": "dv1", "refs": {"step_forge": "p"}},
                                     "inputs": [], "ready": {}}], "next_since": None, "complete": True})
    assert "links" not in plain["items"][0], "없는 칸을 만들지 않는다"


def test_해석_규칙의_원천_읽기는_그대로다(tmp_path):
    h, df = harness(tmp_path)
    h.src.add("TASK-A", "dv1")
    h.rule()
    tick(h)
    assert h.store.cursor(SRC) is not None and h.store.subjects(limit=10), "StepForge 원천 · 주제는 지금처럼"
