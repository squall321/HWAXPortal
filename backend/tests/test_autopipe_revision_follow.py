# 자동 개정 따라가기 HB-RL2 W1 그림자 — DynaForge 원천을 따로 둔 커서로 읽어 「묶인 세션의 덱을 그 StepForge 개정에 등록했을 것」 만 원장에(docs/cad-revision-loop RL-D22)
"""가짜는 진짜 꼴로 — DynaForge auto_changes 항목은 KooRemapper modules/auto/services.py changes() 꼴 그대로다(subject.refs.dynaforge ·
inputs[{kind: deck|file, ref: 파일 id, name, sha256, at}] · ready.deck_ready(덱 꼴 입력이 하나) · ready.main_deck(다른 입력 덱이 부르지 않는 덱이
딱 하나일 때만 그 이름 — 아니면 칸이 없다, 그쪽 4b21f04e) · links.step_forge(묶인 개정이 있을 때만))."""
from __future__ import annotations

import pytest
from autopipe_fakes import DROP, SRC, T0, FakeSource, Harness, iso

from app.autopipe import contract as C
from app.autopipe import revision as RF
from app.config import Settings

FOLLOW_KEY = RF.CURSOR_PREFIX + DROP


def df_item(sid: str, *, linked: str | None = "sf-p1", decks=(("model.k", "a" * 64),), files=(), at: int = T0, main: str | None = None) -> dict:
    inputs = [{"kind": "deck", "ref": f"{sid}-d{i}", "name": n, "sha256": s, "at": iso(at)} for i, (n, s) in enumerate(decks)]
    inputs += [{"kind": "file", "ref": f"{sid}-f{i}", "name": n, "sha256": "f" * 64, "at": iso(at)} for i, n in enumerate(files)]
    it = {"subject": {"project": None, "revision": None, "refs": {"dynaforge": sid}}, "inputs": inputs,
          "ready": {"deck_ready": len(decks) == 1, **({"main_deck": main} if main else {})}, "updated_at": iso(at), "title": f"세션 {sid}"}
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


def test_RL_D45_덱이_여럿이어도_앱이_일러_준_주_덱을_등록할_덱으로_고르고_입력에_없는_이름이면_고르지_않는다(tmp_path):
    h, df = harness(tmp_path)
    two = (("mesh.k", "c" * 64), ("run/main.k", "b" * 64))
    df.items += [df_item("s1", decks=two, main="run/main.k"), df_item("s2", decks=two), df_item("s3", decks=two, main="gone.k"), df_item("s4", main="model.k"),
                 df_item("s5", decks=two, main="run/main.k"), df_item("s6", decks=(), files=("a.csv",), main="a.csv")]
    df.items[4]["ready"]["final"] = False
    tick(h)
    got = rows(h)
    assert [got["s1"][k] for k in ("state", "deck", "deck_ref", "deck_sha256", "n_decks")] == ["would_register", "run/main.k", "s1-d1", "b" * 64, 2]
    assert [(got[s]["state"], got[s]["reason"], got[s]["deck"]) for s in ("s2", "s3")] == [("blocked", "main_deck_ambiguous", None)] * 2, "짐작하지 않는다"
    assert (got["s4"]["state"], got["s4"]["deck"], got["s4"]["n_decks"]) == ("would_register", "model.k", 1)
    assert (got["s5"]["state"], got["s5"]["reason"]) == ("blocked", "draft_session"), "파생 초안은 주 덱을 알아도 등록하지 않는다"
    assert (got["s6"]["state"], got["s6"]["reason"]) == ("blocked", "no_deck"), "덱 꼴이 아닌 입력은 주 덱이 아니다"


def test_RL_D45_막혔던_줄은_앱이_주_덱을_일러_주면_등록할_줄로_풀린다(tmp_path):
    h, df = harness(tmp_path)
    two = (("mesh.k", "c" * 64), ("main.k", "b" * 64))
    df.items.append(df_item("s1", decks=two))
    tick(h)
    assert rows(h)["s1"]["reason"] == "main_deck_ambiguous"
    h.t += 60
    df.items.append(df_item("s1", decks=two, main="main.k"))
    tick(h)
    assert (rows(h)["s1"]["state"], rows(h)["s1"]["reason"], rows(h)["s1"]["deck"]) == ("would_register", None, "main.k")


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
    first_since = next(a.get("since") for bk, o, a in h.gw.calls if o == "auto_changes" and bk == DROP)
    assert first_since is None and set(rows(h)) == {"s1", "s2"}, "규칙 커서를 따라가지 않는다"
    assert h.store.cursor(DROP) == "2" and h.store.cursor(FOLLOW_KEY) == "2", "두 커서가 따로 간다"
    calls = len(h.gw.calls)
    tick(h)
    assert [a.get("since") for bk, o, a in h.gw.calls[calls:] if o == "auto_changes" and bk == DROP] == ["2"], "다음 박자는 따라가기 커서에서"


@pytest.mark.parametrize("raw, want", [("click", "click"), ("AUTO ", "auto"), ("shadow", "shadow"), ("yes", "off"), ("", "off")])
def test_모드는_적은_대로_모르는_값은_꺼짐(raw, want):
    assert RF.effective(RF.mode_of(Settings(_env_file=None, auto_pipeline_revision_follow=raw))) == want


# ── 실제 등록(RL-D37). 답 꼴은 게이트웨이 dynaforge_deck_to_step_forge 의 done() 그대로다 — 성공 {ok, deck_id, reused, …} · 실패 isError + {ok: false,
# code, error, retry?}.
class FakeReg:
    backend = "_gateway"
    tools = ["dynaforge_deck_to_step_forge"]
    service_only = ["step_forge_carryover_to_dynaforge"]

    def __init__(self):
        self.calls = []
        self.derives = []             # W2 넘기기의 인자
        self.derive_ans = []          # [(isError, 답), …](마지막 것은 되풀이) — 비면 새 세션
        self.ans = {}                 # 세션 → [(isError, 답), …](마지막 것은 되풀이)

    def handle(self, tool, args):
        if tool in self.service_only:
            self.derives.append(args)
            q = self.derive_ans
            if not q:
                return False, {"ok": True, "session_id": f"n-{args['plan_key'][:4]}", "prior_session_id": "s-old", "created": True, "state": "final",
                               "job_state": "queued", "new_parts": 2, "left_out": 0, "left_out_parts": [], "files_count": 3, "bytes": 10, "source": args}
            return q.pop(0) if len(q) > 1 else q[0]
        self.calls.append(args)
        q = self.ans.get(args["session_id"])
        if not q:
            return False, {"ok": True, "deck_id": f"d-{args['session_id']}", "reused": False}
        return q.pop(0) if len(q) > 1 else q[0]


def refuse(code, retry=False):
    return True, {"ok": False, "code": code, "error": "사람이 읽는 글", **({"retry": True} if retry else {})}


def reg_harness(tmp_path, mode):
    df, reg = FakeSource(DROP), FakeReg()
    return Harness(tmp_path, df, reg, settings_over={"auto_pipeline_revision_follow": mode}), df, reg


def test_자동은_등록하고_같은_입력이_다시_와도_한_번뿐이며_인클루드만_바뀌어도_다시_넣는다(tmp_path):
    h, df, reg = reg_harness(tmp_path, "auto")
    df.items.append(df_item("s1", files=("part.inc",)))
    out = tick(h)
    assert out["follow_register"] == {"registered": 1} and reg.calls == [{"session_id": "s1", "deck": "model.k", "project_id": "sf-p1"}]
    r = rows(h)["s1"]
    assert (r["state"], r["sf_deck_id"], r["mode"], r["reason"]) == ("registered", "d-s1", "auto", None)
    assert any(t == "tok-follow-w1" for t in h.gw.tokens)
    df.items.append(df_item("s1", files=("part.inc",)))
    tick(h)
    assert len(reg.calls) == 1 and rows(h)["s1"]["state"] == "registered", "같은 입력이면 등록을 되돌리지 않는다"
    it = df_item("s1", files=("part.inc",))
    it["inputs"][1]["sha256"] = "9" * 64                 # 주 덱은 그대로 · 인클루드만 바뀜
    df.items.append(it)
    tick(h)
    assert len(reg.calls) == 2, "주 덱 지문만 보면 놓친다"


def test_그림자는_등록_도구를_부르지_않고_한_번_눌러는_누른_줄만(tmp_path):
    (tmp_path / "a").mkdir()
    h, df, reg = reg_harness(tmp_path / "a", "shadow")
    df.items.append(df_item("s1"))
    out = tick(h)
    assert "follow_register" not in out and reg.calls == []
    h, df, reg = reg_harness(tmp_path, "click")
    df.items += [df_item("s1"), df_item("s2")]
    assert tick(h)["follow_register"] == {} and reg.calls == []
    h.store.follow_set(watch="W1", session_id="s2", sf_project="sf-p1", state="queued", reason=None, now=h.t, by="op@example.com")
    df.items.append(df_item("s2"))                       # 누른 뒤 원천이 같은 것을 다시 내도 줄에서 빠지지 않는다
    tick(h)
    assert [c["session_id"] for c in reg.calls] == ["s2"] and rows(h)["s1"]["state"] == "would_register"


def test_파생_초안은_넣지_않고_확정되면_넣는다(tmp_path):
    h, df, reg = reg_harness(tmp_path, "auto")
    it = df_item("s1")
    it["ready"]["final"] = False
    df.items.append(it)
    tick(h)
    assert (rows(h)["s1"]["state"], rows(h)["s1"]["reason"]) == ("blocked", "draft_session") and reg.calls == []
    it = df_item("s1")
    it["ready"]["final"] = True
    df.items.append(it)
    tick(h)
    assert rows(h)["s1"]["state"] == "registered"


def test_비공개로_막힌_줄은_세션이_바뀌어_다시_나올_때만_다시_본다(tmp_path):
    h, df, reg = reg_harness(tmp_path, "auto")
    reg.ans["s1"] = [refuse("private_session"), (False, {"ok": True, "deck_id": "d9", "reused": True})]
    df.items.append(df_item("s1"))
    tick(h)
    assert (rows(h)["s1"]["state"], rows(h)["s1"]["reason"]) == ("blocked", "private_session")
    h.t += RF.RECHECK_S * 4
    tick(h)
    assert len(reg.calls) == 1, "공개 범위는 DynaForge 가 다시 알려 준다 — 시간으로 되묻지 않는다"
    df.items.append(df_item("s1"))                       # 공개로 바꾸면 세션의 바뀐 때가 움직여 같은 입력으로 다시 나온다
    tick(h)
    assert rows(h)["s1"]["state"] == "reused" and rows(h)["s1"]["sf_deck_id"] == "d9"


def test_주인_권한으로_막힌_줄은_간격을_두고_다시_보되_사건을_쌓지_않는다(tmp_path):
    h, df, reg = reg_harness(tmp_path, "auto")
    reg.ans["s1"] = [refuse("owner_no_step_forge")]
    df.items.append(df_item("s1"))
    tick(h)
    n = len(rows(h)["s1"]["events"])
    tick(h)
    assert len(reg.calls) == 1
    h.t += RF.RECHECK_S
    tick(h)
    assert len(reg.calls) == 2 and len(rows(h)["s1"]["events"]) == n
    h.t += RF.RECHECK_S
    reg.ans["s1"] = []
    tick(h)
    assert rows(h)["s1"]["state"] == "registered"


def test_결과를_모르면_간격을_늘려_다섯_번까지_다시_하고_거절은_다시_하지_않는다(tmp_path):
    h, df, reg = reg_harness(tmp_path, "auto")
    reg.ans["s1"], reg.ans["s2"] = [refuse("upstream", retry=True)], [refuse("refused")]
    df.items += [df_item("s1"), df_item("s2")]
    tick(h)
    assert (rows(h)["s1"]["state"], rows(h)["s2"]["state"]) == ("queued", "failed")
    tick(h)
    assert len(reg.calls) == 2, "간격 전에는 되묻지 않는다"
    for gap in RF.RETRY_S:
        h.t += gap
        tick(h)
    s1 = [c for c in reg.calls if c["session_id"] == "s1"]
    assert len(s1) == 1 + len(RF.RETRY_S) and rows(h)["s1"]["state"] == "failed", "처음 + 다시 다섯"
    h.t += 10 ** 6
    tick(h)
    assert len(reg.calls) == len(s1) + 1


def test_박스_설정에서_막히면_줄은_그대로_두고_까닭을_상태에(tmp_path):
    df, reg = FakeSource(DROP), FakeReg()
    h = Harness(tmp_path, df, reg, settings_over={"auto_pipeline_revision_follow": "auto"}, allowed={f"{DROP}:auto_changes"})
    df.items += [df_item("s1"), df_item("s2")]
    out = tick(h)
    assert out["follow_register"] == {"error": "permission"} and reg.calls == [] and "dynaforge_deck_to_step_forge — permission" in h.engine.follow_errors["W1"]
    assert {r["state"] for r in rows(h).values()} == {"would_register"}, "허용 목록이 빠진 것은 줄의 잘못이 아니다"
    h.gw.allowed = None
    tick(h)
    assert {r["state"] for r in rows(h).values()} == {"registered"} and h.engine.follow_errors == {}


def test_한_박자에_몇_개만_하고_멈춤이_오면_접는다(tmp_path):
    h, df, reg = reg_harness(tmp_path, "auto")
    df.items += [df_item(f"s{i}") for i in range(RF.W1_PER_TICK + 2)]
    tick(h)
    assert len(reg.calls) == RF.W1_PER_TICK
    orig = reg.handle

    def pausing(tool, args):
        h.engine.paused_until = h.t + 900
        return orig(tool, args)
    reg.handle = pausing
    assert tick(h)["follow_register"] == {"registered": 1, "paused": True} and len(reg.calls) == RF.W1_PER_TICK + 1


def test_12월_12일_판_원장에_더한_칸을_붙이고_옛_줄도_등록한다(tmp_path):
    import sqlite3
    db = tmp_path / "wb.sqlite"
    c = sqlite3.connect(db)
    c.execute("""CREATE TABLE revision_follow (watch TEXT NOT NULL, session_id TEXT NOT NULL, sf_project TEXT NOT NULL, state TEXT NOT NULL,
        mode TEXT NOT NULL, reason TEXT, deck TEXT, deck_ref TEXT, deck_sha256 TEXT, n_decks INTEGER, sf_deck_id TEXT, plan_key TEXT,
        derived_session TEXT, first_seen INTEGER NOT NULL, updated_at INTEGER NOT NULL, events_json TEXT NOT NULL DEFAULT '[]',
        PRIMARY KEY (watch, session_id, sf_project))""")
    c.execute("INSERT INTO revision_follow (watch, session_id, sf_project, state, mode, deck, deck_sha256, n_decks, first_seen, updated_at)"
              " VALUES ('W1','old','p','would_register','shadow','m.k','a',1,1,1)")
    c.commit()
    c.close()
    h, _df, reg = reg_harness(tmp_path, "auto")
    tick(h)
    assert rows(h)["old"]["state"] == "registered" and reg.calls[0]["session_id"] == "old"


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


# ── W2 — 이월 계획을 DynaForge 새 세션으로(RL-D38). StepForge 줄의 carryover 는 app/mcp_server.py _auto_carryover 꼴 그대로(칸 넷은 늘 있다 · 다 선 것만
# plan_key · review), 계보 답은 DynaForge sessions/derive.py lineage 꼴 그대로다.
K1, K2 = "a1" * 6, "b2" * 6


class FakeDF(FakeSource):
    """DynaForge — 원천 auto_changes 와 계보 session_lineage. 세션 → (잡 상태, 파생 상태), 또는 읽기 실패 글."""

    def __init__(self):
        super().__init__(DROP)
        self.tools = ["auto_changes", "session_lineage"]
        self.job = {}
        self.polls = []

    def handle(self, tool, args):
        if tool == "auto_changes":
            return super().handle(tool, args)
        sid = args["session_id"]
        self.polls.append(sid)
        got = self.job.get(sid, ("running", "final"))
        if isinstance(got, str):
            return True, got
        job, state, *summ = got
        return False, {"session_id": sid, "derived_from": {"session_id": "s-old", "plan_key": K1, "state": state}, "view": "summary", "ancestors": [],
                       "children_total": 0, "head_session_id": sid, "job": job and {"id": "j1", "state": job, "detail": None}, "summary": summ[0] if summ else None}


def sf_item(pid, *carry, current=True, rev="dv2"):
    return {"kind": "stepforge.revision.changed", "subject": {"project": "TASK-A", "revision": rev, "refs": {"step_forge": pid}}, "inputs": [],
            "ready": {"parsed": True, "current": current}, "updated_at": iso(T0),
            **({"carryover": [{"deck_id": d, "plan_key": k, "state": st, "review": r} for d, st, k, r in carry]} if carry else {})}


def plan_harness(tmp_path, mode, **kw):
    df, reg = FakeDF(), FakeReg()
    return Harness(tmp_path, df, reg, settings_over={"auto_pipeline_revision_follow": mode}, **kw), df, reg


def plan(h, deck="d1", pid="p2"):
    return h.store.follow_get(watch="W2", session_id=f"deck:{deck}", sf_project=pid)


def test_W2_덱에_넣지_않은_새_파트를_이름까지_적는다(tmp_path):
    """새 세션은 그 파트 없이 확정으로 선다(12-24 실물 시험) — 적지 않으면 빠진 것을 아무도 모른다. 수 · 목록이 꼴 밖이면 적지 않는다."""
    base = {"ok": True, "session_id": "n1", "prior_session_id": "s-old", "created": True, "state": "final", "job_state": "queued"}
    rows = [{"name": f"보스 {i}", "why": "닮은 옛 파트가 덱에서 지워졌다"} for i in range(5)]
    for i, (body, want) in enumerate([({"new_parts": 1, "left_out": 5, "left_out_parts": rows}, {"left_out": 5, "left_out_names": ["보스 0", "보스 1", "보스 2"]}),
                                      ({"new_parts": 0, "left_out": 3, "left_out_open": 2, "left_out_proposed": 1, "left_out_parts": rows[:1]},
                                       {"left_out": 3, "left_out_open": 2, "left_out_proposed": 1, "left_out_names": ["보스 0"]}),
                                      ({"new_parts": 0, "left_out": 1, "left_out_open": "x", "left_out_parts": rows[:1]}, {"left_out": 1, "left_out_open": 0, "left_out_names": ["보스 0"]}),
                                      ({"new_parts": 0, "left_out": 1, "left_out_parts": "x"}, {"left_out": 1, "left_out_names": []}),
                                      ({"new_parts": 1, "left_out": True, "left_out_parts": rows}, {}), ({"new_parts": 1}, {})]):
        h, _df, reg = plan_harness(tmp_path / str(i), "auto")
        reg.derive_ans = [(False, {**base, **body})]
        h.src.items.append(sf_item("p2", ("d1", "done", K1, 0)))
        tick(h)
        extra = plan(h)["extra"]
        assert {k: v for k, v in extra.items() if k.startswith("left_out")} == want and extra["new_parts"] == body["new_parts"], body


def test_더_새_세션이_이은_초안은_사람을_부르지_않는다(tmp_path):
    """실물 시험의 두 길(12-24) — 사람이 판정을 정해 같은 덱의 계획이 바뀌거나, 앞 덱을 고쳐 올려 다른 덱으로 다시 서거나. 앞 초안의 줄은 어느 쪽도 저절로
    지워지지 않는다."""
    h, df, reg = plan_harness(tmp_path, "auto")

    def draft_line(sid, pid):
        df.items.append({"subject": {"project": "TASK-A", "revision": "DV2", "refs": {"dynaforge": sid}}, "updated_at": iso(h.t), "links": {"step_forge": pid},
                         "inputs": [{"kind": "deck", "ref": sid, "name": "m.k", "sha256": "d" * 64, "at": iso(h.t)}], "ready": {"deck_ready": True, "final": False}})

    def heirs():
        return {(r["watch"], r["session_id"], r["sf_project"]): r.get("superseded_by") for r in h.store.follow_list(limit=50)["rows"]}

    df.job.update({"n-a1a1": ("done", "draft"), "n-b2b2": ("done", "draft"), "n-c3c3": ("done", "final")})
    h.src.items.append(sf_item("p2", ("d1", "done", K1, 1)))
    draft_line("n-a1a1", "p2")
    draft_line("n-zz", "p2")                                             # 이 감시가 짓지 않은 초안 — 누가 이었는지 모른다
    tick(h)
    assert plan(h)["state"] == "derived_draft" and set(heirs().values()) == {None}
    h.t += 60
    h.src.items.append(sf_item("p2", ("d1", "done", K2, 1)))              # 판정 하나를 정했지만 볼 것이 또 있다
    draft_line("n-b2b2", "p2")
    tick(h)
    assert heirs() == {("W2", "deck:d1", "p2"): None, ("W1", "n-a1a1", "p2"): "n-b2b2", ("W1", "n-b2b2", "p2"): None, ("W1", "n-zz", "p2"): None}
    h.t += 60
    h.src.items.append(sf_item("p2", ("d1", "done", K2, 1), ("d9", "done", "c3" * 6, 0)))       # 앞 덱을 고쳐 올려 다른 등록으로 섰다
    tick(h)
    assert plan(h, "d9")["state"] == "derived"
    assert heirs() == {("W2", "deck:d1", "p2"): "n-c3c3", ("W2", "deck:d9", "p2"): None, ("W1", "n-a1a1", "p2"): "n-c3c3", ("W1", "n-b2b2", "p2"): "n-c3c3",
                       ("W1", "n-zz", "p2"): None}
    assert [r["superseded_by"] for r in h.store.follow_list(watch="W2", state="derived_draft")["rows"]] == ["n-c3c3"], "거른 쪽에서도 같다"
    h.t += 60
    df.job["n-d4d4"] = ("done", "draft")
    h.src.items.append(sf_item("p2", ("d1", "done", "d4" * 6, 1)))         # 확정 뒤에 선 새 초안은 사람이 볼 것이다
    tick(h)
    assert plan(h)["state"] == "derived_draft" and heirs()[("W2", "deck:d1", "p2")] is None


def test_다른_앞_세션이나_다른_개정의_확정은_초안을_잇지_않는다(tmp_path):
    h, df, reg = plan_harness(tmp_path, "auto")
    df.job.update({"n-a1a1": ("done", "draft"), "n-b2b2": ("done", "final"), "n-c3c3": ("done", "final")})
    base = {"ok": True, "created": True, "state": "final", "job_state": "queued", "new_parts": 0}
    reg.derive_ans = [(False, {**base, "session_id": "n-a1a1", "prior_session_id": "s-1"}), (False, {**base, "session_id": "n-b2b2", "prior_session_id": "s-2"}),
                      (False, {**base, "session_id": "n-c3c3", "prior_session_id": "s-1"})]
    h.src.items += [sf_item("p2", ("d1", "done", K1, 1))]
    tick(h)
    h.t += 60
    h.src.items += [sf_item("p2", ("d1", "done", K1, 1), ("d2", "done", K2, 0))]
    tick(h)
    h.t += 60
    h.src.items += [sf_item("p3", ("d1", "done", "c3" * 6, 0))]
    tick(h)
    assert [plan(h, "d2")["state"], plan(h, "d1", "p3")["state"], plan(h, "d1", "p3")["extra"]["prior_session"]] == ["derived", "derived", "s-1"]
    row = next(r for r in h.store.follow_list(watch="W2", state="derived_draft")["rows"])
    assert (row["session_id"], row["sf_project"]) == ("deck:d1", "p2") and "superseded_by" not in row


def test_W2_이월이_서면_넘기고_적용이_끝날_때까지_보고_새_세션을_적는다(tmp_path):
    h, df, reg = plan_harness(tmp_path, "auto")
    h.src.items += [sf_item("p2", ("d1", "running", None, None)), sf_item("p9")]
    out = tick(h)
    assert out["follow_plans"] == "ok" and plan(h)["state"] == "waiting" and reg.derives == [] and h.store.follow_list(watch="W2")["total"] == 1
    h.src.items.append(sf_item("p2", ("d1", "done", K1, 3)))
    out = tick(h)
    assert reg.derives == [{"project_id": "p2", "deck_id": "d1", "plan_key": K1, "dev_rev": "dv2"}] and out["follow_derive"] == {"applying": 2}, out
    r = plan(h)
    assert (r["state"], r["derived_session"], r["plan_key"]) == ("applying", "n-a1a1", K1)
    assert r["extra"] == {"review": 3, "dev_rev": "dv2", "prior_session": "s-old", "applying_since": h.t, "new_parts": 2}
    df.job["n-a1a1"] = ("done", "draft", {"plan_key": K1, "ok": True, "refusals": {"include": {"count": 2, "pids": [7]}, "other": {"count": 1, "pids": []}},
                                          "rebind": {"count": 5, "refused": 1, "max_mm": 0.4}, "truncated": False})
    h.src.items.append(sf_item("p2", ("d1", "done", K1, 3)))            # 같은 계획이 다시 나와도 처음으로 돌리지 않는다
    tick(h)
    r = plan(h)
    assert r["state"] == "derived_draft" and len(reg.derives) == 1 and [e["state"] for e in r["events"]] == ["waiting", "would_derive", "applying", "derived_draft"]
    assert {k: r["extra"][k] for k in ("refused", "rebound", "rebind_refused", "new_parts")} == {"refused": 3, "rebound": 5, "rebind_refused": 1, "new_parts": 2}
    n = len(df.polls)
    tick(h)
    assert len(df.polls) == n, "끝난 줄은 더 묻지 않는다"


def test_W2_그림자는_적기만_하고_한_번_눌러는_누른_줄만(tmp_path):
    (tmp_path / "a").mkdir()
    h, _df, reg = plan_harness(tmp_path / "a", "shadow")
    h.src.items.append(sf_item("p2", ("d1", "done", K1, 0)))
    out = tick(h)
    assert plan(h)["state"] == "would_derive" and "follow_derive" not in out and {o for _b, o, _a in h.gw.calls} == {"auto_changes"}
    h, _df, reg = plan_harness(tmp_path, "click")
    h.src.items.append(sf_item("p2", ("d1", "done", K1, 0), ("d2", "done", K2, 0)))
    tick(h)
    assert reg.derives == []
    h.store.follow_set(watch="W2", session_id="deck:d2", sf_project="p2", state="queued", reason=None, now=h.t, by="op@example.com")
    tick(h)
    assert [d["deck_id"] for d in reg.derives] == ["d2"] and plan(h)["state"] == "would_derive"


def test_W2_지금_판이_아닌_개정과_서지_못한_계획은_저절로_넘기지_않는다(tmp_path):
    h, _df, reg = plan_harness(tmp_path, "auto")
    h.src.items += [sf_item("p1", ("d0", "done", K1, 0), current=False), sf_item("p2", ("d1", "failed", None, None), ("d2", "blocked", None, None))]
    tick(h)
    assert reg.derives == [] and [(plan(h, d, p)["state"], plan(h, d, p)["reason"]) for d, p in (("d0", "p1"), ("d1", "p2"), ("d2", "p2"))] == \
        [("blocked", "not_current"), ("blocked", "carryover_failed"), ("blocked", "carryover_blocked")]
    h.src.items.append(sf_item("p1", ("d0", "done", K1, 0)))              # 그 개정이 지금 판이 되면 다시 나온다
    tick(h)
    assert [d["project_id"] for d in reg.derives] == ["p1"]


def test_W2_제자리에서_밀린_덱은_멈추고_사람이_누르면_본_것으로_넘긴다(tmp_path):
    """RL-D49 — 앞 개정을 안 따라온 덱일 수 있다. 저절로는 다시 하지 않고, 누른 줄만 accept_off_place 를 싣는다. 새 계획이면 처음부터 다시 묻는다."""
    h, _df, reg = plan_harness(tmp_path, "auto")
    ok = (False, {"ok": True, "session_id": "n1", "prior_session_id": "s-old", "created": True, "state": "final", "job_state": "queued", "new_parts": 0, "off_place": 2})
    stop = (True, {"ok": False, "code": "deck_off_place", "error": "사람이 읽는 글", "off_place": 2, "prior_session_id": "s-old"})
    reg.derive_ans = [stop, refuse("unreachable", retry=True), ok, stop]
    h.src.items.append(sf_item("p2", ("d1", "done", K1, 0)))
    tick(h)
    r = plan(h)
    assert (r["state"], r["reason"], r["next_at"], r["extra"]["off_place"]) == ("blocked", "deck_off_place", None, 2)
    h.t += RF.RECHECK_S * 4
    h.src.items.append(sf_item("p2", ("d1", "done", K1, 0)))              # 원천이 같은 계획을 다시 내도 저절로 넘기지 않는다
    tick(h)
    assert len(reg.derives) == 1 and "accept_off_place" not in reg.derives[0] and plan(h)["state"] == "blocked"
    h.store.follow_set(watch="W2", session_id="deck:d1", sf_project="p2", state="queued", reason=None, now=h.t, by="op@example.com")
    tick(h)
    h.t += RF.RETRY_S[0]
    tick(h)                                                              # 끊긴 뒤의 재시도도 누른 사람의 말을 잇는다
    assert [d.get("accept_off_place") for d in reg.derives] == [None, True, True] and plan(h)["derived_session"] == "n1" and plan(h)["extra"]["off_place"] == 2
    h.src.items.append(sf_item("p2", ("d1", "done", K2, 0)))
    tick(h)
    assert "accept_off_place" not in reg.derives[-1] and len(reg.derives) == 4 and plan(h)["reason"] == "deck_off_place", "앞 계획에 누른 것이 새 계획으로 넘어가지 않는다"


def test_W2_밀린_수가_꼴_밖이어도_누르면_넘어간다(tmp_path):
    for i, word in enumerate((None, "3", True, 0, -2)):
        h, _df, reg = plan_harness(tmp_path / str(i), "auto")
        reg.derive_ans = [(True, {"ok": False, "code": "deck_off_place", "error": "x", "off_place": word})]
        h.src.items.append(sf_item("p2", ("d1", "done", K1, 0)))
        tick(h)
        assert plan(h)["extra"]["off_place"] == 1 and RF.w2_args(plan(h))["accept_off_place"] is True, word


def test_W2_넘긴_뒤_그_개정이_대체되어도_결과는_남고_새_계획이면_다시_넘긴다(tmp_path):
    h, df, reg = plan_harness(tmp_path, "auto")
    df.job["n-a1a1"] = ("done", "final")
    h.src.items.append(sf_item("p2", ("d1", "done", K1, 0)))
    tick(h)
    h.src.items.append(sf_item("p2", ("d1", "done", K1, 0), current=False))
    tick(h)
    assert plan(h)["state"] == "derived"
    h.src.items.append(sf_item("p2", ("d1", "running", None, None)))        # 이월이 다시 돌다가
    tick(h)
    assert plan(h)["state"] == "waiting" and plan(h)["derived_session"] is None
    h.src.items.append(sf_item("p2", ("d1", "done", K1, 0)))              # 같은 계획으로 돌아왔다
    tick(h)
    assert (plan(h)["state"], plan(h)["derived_session"], len(reg.derives)) == ("derived", "n-a1a1", 1)
    df.job["n-b2b2"] = ("done", "final")
    h.src.items.append(sf_item("p2", ("d1", "done", K2, 0)))
    tick(h)
    assert [d["plan_key"] for d in reg.derives] == [K1, K2] and plan(h)["derived_session"] == "n-b2b2"
    assert "plan_changed" in [e["kind"] for e in plan(h)["events"]]


def test_W2_적용_실패와_못_읽는_새_세션과_너무_오래_걸리는_적용(tmp_path):
    h, df, _reg = plan_harness(tmp_path, "auto")
    h.src.items.append(sf_item("p2", ("d1", "done", K1, 0), ("d2", "done", K2, 0)))
    df.job.update({"n-a1a1": ("failed", "final"), "n-b2b2": "세션을 찾을 수 없습니다."})
    tick(h)
    assert (plan(h)["state"], plan(h)["reason"]) == ("failed", "apply_failed") and plan(h)["derived_session"] == "n-a1a1"
    for gap in RF.RETRY_S:
        assert plan(h, "d2")["state"] == "applying"
        h.t += gap
        tick(h)
    assert (plan(h, "d2")["state"], plan(h, "d2")["reason"]) == ("failed", "derived_unreadable") and df.polls.count("n-b2b2") == 1 + len(RF.RETRY_S)
    (tmp_path / "b").mkdir()
    h, df, _reg = plan_harness(tmp_path / "b", "auto")
    h.src.items.append(sf_item("p2", ("d1", "done", K1, 0)))
    tick(h)
    h.t += RF.APPLY_MAX_S + 1
    tick(h)
    assert (plan(h)["state"], plan(h)["reason"]) == ("failed", "apply_stuck")


def test_W2_주인_권한은_다시_보고_앱의_거절_낱말은_사람을_기다리며_결과를_모르면_다시_한다(tmp_path):
    h, _df, reg = plan_harness(tmp_path, "auto")
    h.src.items.append(sf_item("p2", ("d1", "done", K1, 0)))
    reg.derive_ans = [refuse("owner_no_step_forge"), refuse("upstream", retry=True), refuse("deck_not_found")]
    tick(h)
    assert plan(h)["reason"] == "owner_no_step_forge"
    h.src.items.append(sf_item("p2", ("d1", "done", K1, 0)))              # 원천이 다시 나왔다고 막힘을 풀지 않는다 — 간격으로 다시 본다
    tick(h)
    assert len(reg.derives) == 1 and plan(h)["state"] == "blocked"
    h.t += RF.RECHECK_S
    tick(h)
    assert (plan(h)["state"], plan(h)["reason"], plan(h)["attempts"]) == ("queued", "upstream", 1)
    h.t += RF.RETRY_S[0]
    tick(h)
    h.t += 10 ** 6
    tick(h)
    assert (plan(h)["state"], plan(h)["reason"], len(reg.derives)) == ("blocked", "deck_not_found", 3)


def test_W2_허용_목록이_빠지면_줄은_그대로이고_어느_도구인지_적는다(tmp_path):
    allowed = {f"{SRC}:auto_changes", f"{DROP}:auto_changes"}
    h, df, reg = plan_harness(tmp_path, "auto", allowed=allowed)
    h.src.items.append(sf_item("p2", ("d1", "done", K1, 0)))
    out = tick(h)
    assert out["follow_derive"] == {"error": "permission"} and plan(h)["state"] == "would_derive"
    assert h.engine.follow_errors["W2"].startswith("_gateway:step_forge_carryover_to_dynaforge — permission")
    allowed.add("_gateway:step_forge_carryover_to_dynaforge")
    tick(h)
    assert plan(h)["state"] == "applying" and h.engine.follow_errors["W2"].startswith(f"{DROP}:session_lineage — permission"), "넘긴 뒤 계보만 막혀도 줄은 남는다"
    allowed.add(f"{DROP}:session_lineage")
    df.job["n-a1a1"] = ("done", "final")
    tick(h)
    assert plan(h)["state"] == "derived" and h.engine.follow_errors == {}


def test_W2_한_박자에_몇_개만_하고_멈춤이_오면_접는다(tmp_path):
    h, _df, reg = plan_harness(tmp_path, "auto")
    h.src.items.append(sf_item("p2", *[(f"d{i}", "done", f"{i:012x}", 0) for i in range(RF.W2_PER_TICK + 2)]))
    tick(h)
    assert len(reg.derives) == RF.W2_PER_TICK
    orig = reg.handle

    def pausing(tool, args):
        h.engine.paused_until = h.t + 900
        return orig(tool, args)
    reg.handle = pausing
    assert tick(h)["follow_derive"] == {"applying": 1, "paused": True} and len(reg.derives) == RF.W2_PER_TICK + 1


def test_검증기는_carryover_의_맞는_줄만_남기고_지문은_바꾸지_않는다():
    row = {"deck_id": "d1", "plan_key": K1, "state": "done", "review": 0}
    it = {**sf_item("p2"), "carryover": [row, {**row, "state": "이상"}, {**row, "deck_id": ""}, "글", {**row, "deck_id": "d2", "plan_key": "짧다", "review": True}]}
    got = C.changes_ok({"items": [it], "next_since": None, "complete": True})["items"][0]
    assert got["carryover"] == [row, {"deck_id": "d2", "state": "done", "plan_key": None, "review": None}]
    assert "carryover" not in C.changes_ok({"items": [{**it, "carryover": {"목록": "아님"}}], "next_since": None, "complete": True})["items"][0]
    assert C.fingerprint({SRC: got["inputs"]}) == C.fingerprint({SRC: C.changes_ok({"items": [sf_item("p2")], "next_since": None, "complete": True})["items"][0]["inputs"]})
