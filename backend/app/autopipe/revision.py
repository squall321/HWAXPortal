# 자동 개정 따라가기(HB-RL2) — 자동 파이프라인 박자 안의 감시 W1(덱 미리 등록) · W2(이월 계획 넘기기)(docs/cad-revision-loop hb-rl2-design)
"""엔진이 박자마다 DynaForge 원천 auto_changes 를 **따로 둔 커서**로 읽어 여기로 넘긴다 — 해석 규칙(auto_* 단계)과 따로 간다(모델을 짓는 일이라 —
설계 §2). 규칙의 원천 커서와 나누어, 따라가기를 나중에 켜도 이미 묶인 세션을 처음부터 다 본다.

스위치 AUTO_PIPELINE_REVISION_FOLLOW = off(기본) | shadow(「등록했을 것」 만 · 쓰기 0) | click(화면의 한 번 눌러) | auto. LLM 0.

W1 — DynaForge auto_changes 줄에 links.step_forge(그 세션이 묶인 StepForge 개정 — linked_cad.project_id)가 있고 주 덱이 정해지면(덱 꼴 입력이 하나거나
DynaForge 가 ready.main_deck 으로 일러 준다 — 다른 입력 덱이 부르지 않는 덱이 딱 하나)
원장 revision_follow 에 적고(w1_observe), click · auto 면 박자 끝에 게이트웨이 도구 dynaforge_deck_to_step_forge 를 서비스 신원으로 불러 등록한다
(w1_register). 넣어도 되는 세션인지 — 전사 공개만(사용자 결정 12-22 · 12-23) · 지금도 그 과제에 묶였나 · 주인이 StepForge 를 쓸 수 있나 — 는 게이트웨이가
넣기 바로 앞에 보고 낱말만 돌려준다(주인 이메일은 여기로 오지 않는다 — RL-D37). 덱 꼴 입력이 여럿인데 main_deck 이 없으면 주 덱을 짐작하지 않고
막힘으로 적는다(RL-D22 · RL-D45).

W2 — StepForge auto_changes 줄의 carryover(새 개정에 선 이월 계획 — 덱 등록마다)를 역시 따로 둔 커서로 읽어 적고(w2_observe), click · auto 면 박자
끝에 게이트웨이 도구 step_forge_carryover_to_dynaforge 로 DynaForge 파생 연산에 넘긴다(w2_judge). 새 세션이 서면 적용 잡이 끝날 때까지
session_lineage 로 본다(w2_poll). 앞 세션이 누구 것인지 · 지금도 앞 판에 묶였나 · 주인이 StepForge 를 쓸 수 있나는 W1 처럼 게이트웨이가 본다.
공개 범위는 보지 않는다 — 새 세션은 앞 세션의 주인과 공개 범위를 그대로 물려받는다(RL-D32 · RL-D38).
"""
from __future__ import annotations

MODES = ("off", "shadow", "click", "auto")
BUILT = ("shadow", "click", "auto")
DF_APP = "kooremapper_mcp"          # DynaForge 원천 앱 id(자동 파이프라인 계약 — 준비 키 kooremapper_mcp.final 과 같은 이름)
CURSOR_PREFIX = "follow:"           # 따라가기 커서 — auto_cursors 에서 규칙의 원천 커서(백엔드 키 그대로)와 갈린다
W1_TOOL = ("_gateway", "dynaforge_deck_to_step_forge")
W1_STATES = ("would_register", "queued", "registered", "reused", "blocked", "failed")
W1_TIMEOUT_S = 540.0                # 등록 하나의 벽시계 — 덱을 통째로 옮긴다(합 2 GB 까지). 박자 잠금(600초)보다 짧아야 한다
W1_PER_TICK = 3                     # 한 박자에 등록하는 수 — 해석 박자와 update-all 의 기다림을 붙들지 않게
RETRY_S = (60, 300, 1800, 7200, 21600)      # 결과를 모르는 실패를 다시 하는 간격 — 다 쓰면 failed
RECHECK_S = 6 * 3600                # 앱 밖에서 풀리는 막힘(주인의 권한 등)은 DynaForge 가 다시 알려 주지 않는다 — 자동 모드가 이 간격으로 다시 본다
LOCAL_REASONS = frozenset({"no_deck", "main_deck_ambiguous", "draft_session"})       # 등록을 부르지 않은 막힘 — 눌러도 부를 것이 없다
RECHECK_REASONS = frozenset({"owner_no_step_forge", "owner_not_in_portal", "owner_unknown", "service_refused"})
SF_APP = "step_forge"                # StepForge 원천 앱 id
W2_TOOL = ("_gateway", "step_forge_carryover_to_dynaforge")
W2_STATES = ("waiting", "would_derive", "queued", "applying", "derived", "derived_draft", "blocked", "failed")
W2_PER_TICK = 2                     # 한 박자에 넘기는 수 — 하나가 묶음 전체를 옮긴다
W2_POLL_TOOL = "session_lineage"
W2_POLL_PER_TICK = 10
APPLY_MAX_S = 24 * 3600             # 적용이 이보다 오래 안 끝나면 실패로 적는다 — 사람이 「다시」 를 누르면 같은 세션을 이어 본다
PLAN_LOCAL_REASONS = frozenset({"carryover_failed", "carryover_blocked", "not_current"})    # 넘기기 전에 정한 막힘 — 원천이 바뀌면 다시 정한다
PLAN_PRESSABLE = frozenset({"not_current"})     # 그 가운데 계획은 서 있어 사람이 눌러 넘길 수 있는 것
OFF_PLACE = "deck_off_place"        # 덱의 파트가 앞 판 CAD 의 제자리에서 밀려 있다 — 저절로는 넘기지 않고 사람이 누르면 그대로 넘긴다(RL-D49)
FRESH = {"W1": "would_register", "W2": "would_derive"}
GLOBAL_WORDS = frozenset({"permission", "tool_missing", "no_token", "not_configured", "forbidden"})    # 줄이 아니라 박스의 설정 — 줄을 건드리지 않고 그 박자를 멈춘다


def mode_of(settings) -> str:
    """적힌 모드 — 모르는 값은 off(닫힌 쪽)."""
    m = str(getattr(settings, "auto_pipeline_revision_follow", "off") or "off").strip().lower()
    return m if m in MODES else "off"


def effective(mode: str) -> str:
    """돌아가는 모드 — 짓지 않은 모드가 생기면 shadow 로 돈다(쓰기 0)."""
    if mode == "off":
        return "off"
    return mode if mode in BUILT else "shadow"


def w1_observe(store, item: dict, now: int, mode: str, inputs_fp: str) -> str | None:
    """DynaForge auto_changes 항목 하나 → W1 원장 줄. 묶이지 않은 세션 · DynaForge 가 아닌 줄은 건너뛴다(None). inputs_fp 는 입력 전체의 지문 —
    주 덱이 그대로이고 인클루드만 바뀌어도 다시 등록한다. 돌려주는 것 — 남긴 사건 이름(같은 내용이면 None)."""
    sid = ((item.get("subject") or {}).get("refs") or {}).get("dynaforge")
    sf = (item.get("links") or {}).get("step_forge")
    if not sid or not sf:
        return None
    decks = [x for x in item.get("inputs") or [] if x.get("kind") == "deck"]
    ready = item.get("ready") or {}
    if len(decks) == 1 and ready.get("deck_ready") and decks[0].get("name"):
        d = decks[0]
    else:                                             # DynaForge 가 일러 준 주 덱 — 입력에 없는 이름이면 고르지 않는다
        d = next((x for x in decks if x.get("name") and x["name"] == item.get("main_deck")), None)
    if d is not None:
        ok = ready.get("final") is not False          # 파생 초안 — 사람이 볼 것이 남은 모델을 그 개정의 덱으로 삼지 않는다
        return store.follow_put(watch="W1", session_id=sid, sf_project=sf, state="would_register" if ok else "blocked",
                                reason=None if ok else "draft_session", mode=mode, deck=d["name"], deck_ref=d.get("ref"),
                                deck_sha256=d.get("sha256"), n_decks=len(decks), inputs_fp=inputs_fp, now=now)
    return store.follow_put(watch="W1", session_id=sid, sf_project=sf, state="blocked",
                            reason="main_deck_ambiguous" if len(decks) > 1 else "no_deck", mode=mode,
                            deck=None, deck_ref=None, deck_sha256=None, n_decks=len(decks), inputs_fp=inputs_fp, now=now)


def w1_judge(rep, attempts: int, now: int) -> dict:
    """등록 답(autopipe Reply) → 원장에 적을 칸 — {state, reason, attempts, next_at, sf_deck_id} 또는 {global: 낱말, detail}. attempts 는 이 줄을 다시 한 수."""
    body = rep.data if isinstance(rep.data, dict) else {}
    if rep.ok and body.get("deck_id"):
        return {"state": "reused" if body.get("reused") else "registered", "reason": None, "attempts": 0, "next_at": None,
                "sf_deck_id": str(body["deck_id"])[:200]}
    return _judge_fail(rep, attempts, now)


def _judge_fail(rep, attempts: int, now: int) -> dict:
    """못 한 답 → 원장에 적을 칸 — 박스 설정이면 {global}, 결과를 모르면 간격을 늘려 다시, 거절이면 failed, 그 밖의 낱말은 사람이 볼 blocked."""
    body = rep.data if isinstance(rep.data, dict) else {}
    word = str(body.get("code") or rep.error or "unknown").removeprefix("app:")[:60]
    if word in GLOBAL_WORDS:
        return {"global": word, "detail": str(rep.detail or body.get("error") or "")[:300]}
    if rep.transient or body.get("retry") is True:
        if attempts >= len(RETRY_S):
            return {"state": "failed", "reason": word, "attempts": attempts, "next_at": None}
        return {"state": "queued", "reason": word, "attempts": attempts + 1, "next_at": now + RETRY_S[attempts]}
    if word in ("refused", "unknown", "bad_args") or rep.error in ("not_json", "error_in_success", "tool_error"):
        return {"state": "failed", "reason": word, "attempts": attempts, "next_at": None}
    return {"state": "blocked", "reason": word, "attempts": 0, "next_at": now + RECHECK_S if word in RECHECK_REASONS else None}


def due_states(watch: str, mode: str) -> tuple:
    """지금 할 줄의 상태 — 한 번 눌러면 사람이 누른 것(queued)만, 자동이면 볼 것과 다시 볼 때가 된 막힘도."""
    return ("queued", FRESH[watch], "blocked") if mode == "auto" else ("queued",)


def w2_observe(store, item: dict, now: int, mode: str) -> int:
    """StepForge auto_changes 항목 하나(새 개정) → 덱 등록마다 W2 줄. 이월이 없는 과제는 건너뛴다. 돌려주는 것 — 남긴 사건 수.

    다 선 계획도 그 개정이 지금 판(ready.current)일 때만 저절로 넘긴다 — 대체된 옛 개정과 초안 개정의 모델을 따라가기를 켠 날 한꺼번에 짓지 않는다."""
    subj = item.get("subject") or {}
    sf = (subj.get("refs") or {}).get("step_forge")
    if not sf:
        return 0
    n = 0
    for c in item.get("carryover") or []:
        key = c["plan_key"] if c["state"] == "done" else None
        if key and (item.get("ready") or {}).get("current"):
            state, reason = "would_derive", None
        elif key:
            state, reason = "blocked", "not_current"
        elif c["state"] in ("queued", "running"):
            state, reason = "waiting", None
        else:
            state, reason = "blocked", "carryover_failed" if c["state"] == "failed" else "carryover_blocked"
        extra = {k: v for k, v in (("review", c["review"]), ("dev_rev", subj.get("revision"))) if v is not None}
        if store.follow_plan_put(session_id=f"deck:{c['deck_id']}", sf_project=sf, state=state, reason=reason, mode=mode, deck_id=c["deck_id"],
                                 plan_key=key, extra=extra, now=now, local=PLAN_LOCAL_REASONS):
            n += 1
    return n


def w2_judge(rep, attempts: int, now: int) -> dict:
    """넘긴 답 → 원장에 적을 칸. 새 세션이 섰으면 적용을 기다린다(applying) — 같은 계획을 다시 넘겨 앞 세션을 받아도(created false) 그 적용이
    실패했을 수 있으니 성패는 늘 계보로 읽는다(계약 §5)."""
    body = rep.data if isinstance(rep.data, dict) else {}
    if rep.ok and body.get("session_id"):
        num = lambda v: v if isinstance(v, int) and not isinstance(v, bool) else 0
        # 덱에 넣지 않은 새 파트 — 새 세션은 그 파트 없이 선다. 이름까지 적어야 사람이 넣을지 정한다(RL-D43). open 은 아직 정할 것 · proposed 는 LLM · 규칙이 빼자고 한 것(RL-D44)
        rows = body.get("left_out_parts") if isinstance(body.get("left_out_parts"), list) else []
        names = [str(r["name"])[:80] for r in rows if isinstance(r, dict) and r.get("name")][:3]
        return {"state": "applying", "reason": None, "attempts": 0, "next_at": None, "derived_session": str(body["session_id"])[:64],
                "extra": {"prior_session": str(body.get("prior_session_id") or "")[:64], "applying_since": now, "new_parts": num(body.get("new_parts")),
                          **({"left_out": num(body.get("left_out")), "left_out_names": names,
                              **{k: num(body[k]) for k in ("left_out_open", "left_out_proposed") if k in body}} if num(body.get("left_out")) else {})}}
    got = _judge_fail(rep, attempts, now)
    if got.get("reason") == OFF_PLACE:              # 이 칸이 선 줄은 사람이 다시 눌러야 줄에 선다 — 그때 넘기는 말이 된다(w2_args)
        got["extra"] = {"off_place": max(body["off_place"], 1) if type(body.get("off_place")) is int else 1}
    return got


def w2_args(row: dict) -> dict:
    """W2 줄 → 게이트웨이 도구의 인자. 밀린 덱(off_place)이 적힌 줄이 다시 줄에 섰다면 사람이 보고 누른 것이다 — 막힘은 저절로 다시 하지 않고, 계획이 바뀌면 칸이 지워진다."""
    ex = row["extra"]
    return {"project_id": row["sf_project"], "deck_id": row["sf_deck_id"], "plan_key": row["plan_key"], **({"dev_rev": ex["dev_rev"]} if ex.get("dev_rev") else {}),
            **({"accept_off_place": True} if ex.get("off_place") else {})}


def _applied(summary) -> dict:
    """계보의 적용 요약 → 사람이 볼 수 셋 — 거절 줄 · 자리로 다시 이은 엔티티 · 그 가운데 못 이은 것. 거절이 있어도 새 세션은 확정(final)으로 선다
    (초안은 계획의 볼 줄로만 정한다)이라 상태만으로는 안 보인다. 요약이 글자 상한에 걸려 던 칸은 싣지 않는다."""
    s = summary if isinstance(summary, dict) else {}
    num = lambda v: v if isinstance(v, int) and not isinstance(v, bool) else 0
    ref = s.get("refusals") if isinstance(s.get("refusals"), dict) else {}
    rb = s.get("rebind") if isinstance(s.get("rebind"), dict) else {}
    out = {"refused": sum(num(v.get("count")) for v in ref.values() if isinstance(v, dict)), "rebound": num(rb.get("count")),
           "rebind_refused": num(rb.get("refused"))}
    return {k: v for k, v in out.items() if v}


def w2_poll(rep, row: dict, now: int) -> dict:
    """새 세션의 계보 답 → 적용이 끝났나. 읽지 못하면 간격을 늘려 다섯 번까지 다시 본다(지운 세션도 읽기 실패로 온다)."""
    body = rep.data if isinstance(rep.data, dict) else {}
    att = int(row["attempts"] or 0)
    if not rep.ok:
        if rep.error in GLOBAL_WORDS and not rep.transient:
            return {"global": rep.error, "detail": str(rep.detail or "")[:300]}
        if att >= len(RETRY_S):
            return {"state": "failed", "reason": "derived_unreadable", "attempts": att, "next_at": None}
        return {"state": "applying", "reason": None, "attempts": att + 1, "next_at": now + RETRY_S[att]}
    job = body.get("job") if isinstance(body.get("job"), dict) else None
    origin = body.get("derived_from") if isinstance(body.get("derived_from"), dict) else {}
    word = str((job or {}).get("state") or "")
    if word == "failed":
        return {"state": "failed", "reason": "apply_failed", "attempts": 0, "next_at": None}
    if word == "done" or (job is None and origin.get("state")):
        return {"state": "derived_draft" if origin.get("state") == "draft" else "derived", "reason": None, "attempts": 0, "next_at": None,
                "extra": _applied(body.get("summary"))}
    if now - int((row.get("extra") or {}).get("applying_since") or now) > APPLY_MAX_S:
        return {"state": "failed", "reason": "apply_stuck", "attempts": 0, "next_at": None}
    return {"state": "applying", "reason": None, "attempts": 0, "next_at": None}
