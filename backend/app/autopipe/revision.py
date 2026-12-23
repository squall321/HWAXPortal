# 자동 개정 따라가기(HB-RL2) — 자동 파이프라인 박자 안의 감시 W1(덱 미리 등록) · W2(계획 넘기기 — 아직 짓지 않음)(docs/cad-revision-loop hb-rl2-design)
"""엔진이 박자마다 DynaForge 원천 auto_changes 를 **따로 둔 커서**로 읽어 여기로 넘긴다 — 해석 규칙(auto_* 단계)과 따로 간다(모델을 짓는 일이라 —
설계 §2). 규칙의 원천 커서와 나누어, 따라가기를 나중에 켜도 이미 묶인 세션을 처음부터 다 본다.

스위치 AUTO_PIPELINE_REVISION_FOLLOW = off(기본) | shadow(「등록했을 것」 만 · 쓰기 0) | click(화면의 한 번 눌러) | auto. LLM 0.

W1 — DynaForge auto_changes 줄에 links.step_forge(그 세션이 묶인 StepForge 개정 — linked_cad.project_id)가 있고 덱 꼴 입력이 하나(ready.deck_ready)면
원장 revision_follow 에 적고(w1_observe), click · auto 면 박자 끝에 게이트웨이 도구 dynaforge_deck_to_step_forge 를 서비스 신원으로 불러 등록한다
(w1_register). 넣어도 되는 세션인지 — 전사 공개만(사용자 결정 12-22 · 12-23) · 지금도 그 과제에 묶였나 · 주인이 StepForge 를 쓸 수 있나 — 는 게이트웨이가
넣기 바로 앞에 보고 낱말만 돌려준다(주인 이메일은 여기로 오지 않는다 — RL-D37). 덱 꼴 입력이 하나가 아니면 주 덱을 짐작하지 않고 막힘으로 적는다 —
인클루드가 .k 인 세션이 여기 걸린다(DynaForge 에 주 덱 표지를 청할 거리 — RL-D22).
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
        ok = ready.get("final") is not False          # 파생 초안 — 사람이 볼 것이 남은 모델을 그 개정의 덱으로 삼지 않는다
        return store.follow_put(watch="W1", session_id=sid, sf_project=sf, state="would_register" if ok else "blocked",
                                reason=None if ok else "draft_session", mode=mode, deck=d["name"], deck_ref=d.get("ref"),
                                deck_sha256=d.get("sha256"), n_decks=1, inputs_fp=inputs_fp, now=now)
    return store.follow_put(watch="W1", session_id=sid, sf_project=sf, state="blocked",
                            reason="main_deck_ambiguous" if len(decks) > 1 else "no_deck", mode=mode,
                            deck=None, deck_ref=None, deck_sha256=None, n_decks=len(decks), inputs_fp=inputs_fp, now=now)


def w1_judge(rep, attempts: int, now: int) -> dict:
    """등록 답(autopipe Reply) → 원장에 적을 칸 — {state, reason, attempts, next_at, sf_deck_id} 또는 {global: 낱말, detail}. attempts 는 이 줄을 다시 한 수."""
    body = rep.data if isinstance(rep.data, dict) else {}
    if rep.ok and body.get("deck_id"):
        return {"state": "reused" if body.get("reused") else "registered", "reason": None, "attempts": 0, "next_at": None,
                "sf_deck_id": str(body["deck_id"])[:200]}
    word = str(body.get("code") or rep.error or "unknown").removeprefix("app:")[:60]
    if word in GLOBAL_WORDS:
        return {"global": word, "detail": str(rep.detail or body.get("error") or "")[:300]}
    if rep.transient or body.get("retry") is True:
        if attempts >= len(RETRY_S):
            return {"state": "failed", "reason": word, "attempts": attempts, "next_at": None}
        return {"state": "queued", "reason": word, "attempts": attempts + 1, "next_at": now + RETRY_S[attempts]}
    if word in ("refused", "unknown") or rep.error in ("not_json", "error_in_success", "tool_error"):
        return {"state": "failed", "reason": word, "attempts": attempts, "next_at": None}
    return {"state": "blocked", "reason": word, "attempts": 0, "next_at": now + RECHECK_S if word in RECHECK_REASONS else None}
