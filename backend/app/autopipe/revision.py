# 자동 개정 따라가기(HB-RL2) — 자동 파이프라인 박자 안의 감시 W1(덱 미리 등록) · W2(계획 넘기기), 지금은 W1 그림자만(docs/cad-revision-loop hb-rl2-design)
"""엔진이 박자마다 DynaForge 원천 auto_changes 를 **따로 둔 커서**로 읽어 여기로 넘긴다 — 해석 규칙(auto_* 단계)과 따로 간다(모델을 짓는 일이라 —
설계 §2). 규칙의 원천 커서와 나누어, 따라가기를 나중에 켜도 이미 묶인 세션을 처음부터 다 본다.

스위치 AUTO_PIPELINE_REVISION_FOLLOW = off(기본) | shadow | click | auto. 지은 것은 shadow 의 W1 하나다(사용자 결정 2026-12-12 — 앱 창구가 착지하기
전에 그림자만 미리). click · auto 를 적어도 shadow 로 돌고 창구 · 화면이 그렇다고 밝힌다 — 실제 등록은 DynaForge 서비스 신원 내려받기 허락 ·
StepForge 덱 등록 REST(SF-RL1)가 착지한 뒤에 짓는다. 쓰기 0 · LLM 0.

W1 — DynaForge auto_changes 줄에 links.step_forge(그 세션이 묶인 StepForge 개정 — linked_cad.project_id)가 있고 덱 꼴 입력이 하나(ready.deck_ready)면
「이 세션의 덱을 그 개정에 등록했을 것」 을 원장 revision_follow 에 적는다. 덱이 바뀌면(sha256) 같은 줄을 고치고 사건을 남긴다. 덱 꼴 입력이 하나가
아니면 주 덱을 짐작하지 않고 막힘으로 적는다 — 인클루드가 .k 인 세션이 여기 걸린다(DynaForge 에 주 덱 표지를 청할 거리 — RL-D22).
"""
from __future__ import annotations

MODES = ("off", "shadow", "click", "auto")
BUILT = ("shadow",)                 # 지은 모드 — click · auto 는 앱 창구 착지 뒤(hb-rl2-design §4)
DF_APP = "kooremapper_mcp"          # DynaForge 원천 앱 id(자동 파이프라인 계약 — 준비 키 kooremapper_mcp.final 과 같은 이름)
CURSOR_PREFIX = "follow:"           # 따라가기 커서 — auto_cursors 에서 규칙의 원천 커서(백엔드 키 그대로)와 갈린다
W1_STATES = ("would_register", "registered", "reused", "blocked", "failed")
REASONS = {"no_deck": "덱 꼴 입력이 없다", "main_deck_ambiguous": "덱 꼴 입력이 여럿이라 주 덱을 정하지 못했다(인클루드가 .k 인 세션)"}


def mode_of(settings) -> str:
    """적힌 모드 — 모르는 값은 off(닫힌 쪽)."""
    m = str(getattr(settings, "auto_pipeline_revision_follow", "off") or "off").strip().lower()
    return m if m in MODES else "off"


def effective(mode: str) -> str:
    """돌아가는 모드 — 짓지 않은 click · auto 는 shadow 로 돈다(쓰기 0)."""
    if mode == "off":
        return "off"
    return mode if mode in BUILT else "shadow"


def w1_observe(store, item: dict, now: int, mode: str) -> str | None:
    """DynaForge auto_changes 항목 하나 → W1 원장 줄(그림자). 묶이지 않은 세션 · DynaForge 가 아닌 줄은 건너뛴다(None).
    돌려주는 것 — 남긴 사건 이름(같은 내용이면 None)."""
    sid = ((item.get("subject") or {}).get("refs") or {}).get("dynaforge")
    sf = (item.get("links") or {}).get("step_forge")
    if not sid or not sf:
        return None
    decks = [x for x in item.get("inputs") or [] if x.get("kind") == "deck"]
    if len(decks) == 1 and (item.get("ready") or {}).get("deck_ready"):
        d = decks[0]
        return store.follow_put(watch="W1", session_id=sid, sf_project=sf, state="would_register", reason=None, mode=mode,
                                deck=d.get("name"), deck_ref=d.get("ref"), deck_sha256=d.get("sha256"), n_decks=1, now=now)
    return store.follow_put(watch="W1", session_id=sid, sf_project=sf, state="blocked",
                            reason="no_deck" if not decks else "main_deck_ambiguous", mode=mode,
                            deck=None, deck_ref=None, deck_sha256=None, n_decks=len(decks), now=now)
