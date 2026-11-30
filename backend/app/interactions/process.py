# 상호작용 가공층 밤 배치 — 원장의 사건마다 가린 사본(가명 · 앱 · 결과 신호 · 요지 · 주제 · 의도 · 요지 임베딩)을 짓는다(docs/interaction-data PLAN 4-3 · M5)
"""세 단계 — 한 주기(INTERACTIONS_PROCESS_S 초마다, KST 창 INTERACTIONS_PROCESS_HOURS 안에서만)에 차례로 돈다.

  ① 규칙 — 가공본이 없는 사건마다 한 줄: 개인정보 가림(pii — 게이트웨이 규칙 사본) · 가명(이메일의 키 해시 — 키는 박스 비밀) · 앱 · 역할 · 결과
     신호(성공 · 도구 못 찾음 · 도구 오류 · 자기검증 고침 · 확인 거절 · 사람이 다시 물음). 외부 호출이 없다.
  ② LLM — 사람 말이 든 겉면(LLM_SURFACES)의 줄만 요지 · 주제 · 의도 · 근거 없음을 채운다. 가린 글만 보낸다(원문은 보내지 않는다). 심의 · 띵킹 ·
     카드 대조가 돌거나 모르면 부르지 않는다(_busy — 다음 주기에 다시). 동시 수는 INTERACTIONS_LLM_CONCURRENCY.
  ③ 임베딩 — 요지를 AIDataHub /api/embed(포털 대화 의미검색과 같은 임베더 — conv_search.embed)로. 공간 표지를 벡터마다 남긴다.

가공본은 원문 id(event_id)를 가리킨다 — 본인 지우기 · 리스크 폐기가 원문 · 가공본 · 임베딩을 한 번에 지운다(store._cascade).
실패가 정상처럼 보이지 않게(IX-9) — 단계마다 상태 · 까닭 · 잇단 실패를 들고 /health/interactions(process 칸 · 문제 코드)와 분석가 화면 머리에 낸다."""
from __future__ import annotations

import asyncio
import contextlib
import hashlib
import hmac
import json
import logging
import re
import time

import httpx

from app.agent import conv_search
from app.config import Settings
from app.interactions import pii
from app.interactions.store import InteractionStore

logger = logging.getLogger(__name__)

RULE_VER = 1
TEXT_MAX = 4000             # 가린 글 상한(글자) — 가공층은 원문 전체가 필요 없다
CONTEXT_MAX = 1000          # 답 줄에 싣는 앞 질문(가린 것)
LOOKBACK = 500
RULE_BATCH = 500
RULE_PER_TICK = 50_000
LLM_SURFACES = frozenset({"web_chat", "web_delib", "think", "shared_claude", "routine", "risk"})
LLM_SKIP_ROLES = frozenset({"persona"})       # 심의 좌석 발언 — 수가 많고 질문 · 결정문이 그 심의를 말한다
LLM_PER_TICK = 200
LLM_MAX_TRIES = 3
LLM_IN_MAX = 3000
LLM_TIMEOUT_S = 120
BUSY_CACHE_S = 30
EMBED_BATCH = 64
EMBED_PER_TICK = 512
FAILING_AFTER = 3
RE_ASK_WINDOW_S = 900       # 앞 질문 뒤 이 안에 다시 물었고
RE_ASK_SIM = 0.5            # 글자 두 자 조각 자카드가 이 이상이면 '다시 물음'
SIGNALS = ("ok", "tool_not_found", "tool_error", "self_check_fixed", "confirm_rejected", "no_evidence", "re_asked")
FAILURE_SIGNALS = frozenset({"tool_not_found", "tool_error", "confirm_rejected", "no_evidence", "re_asked"})
INTENTS = ("조회", "해석", "비교", "작성", "운영", "기타")
_ERROR_SURFACES = frozenset({"mcp_call", "procedure", "routine", "risk"})
_NOT_FOUND = re.compile(r"unknown tool|tool not found|no such tool|알 수 없는 도구|도구를 찾지 못", re.I)
# 확인 카드 거절 — 에이전트 서버 _confirm_reply 의 거절 꼴(부정 · '취소' 로 시작)을 가볍게 옮겼다. 근사다(번호 · 지난 카드는 보지 않는다).
_DECLINE = re.compile(r"^\s*(?:\[?\d+\]?\s*)?(취소|아니|아뇨|거절|안\s*해|하지\s*마|그만|no\b|cancel\b)", re.I)
_SURFACE_LABEL = {"web_chat": "웹 챗", "web_delib": "웹 심의", "think": "띵킹", "shared_claude": "공유한 Claude 대화", "routine": "분석 루틴",
                  "risk": "리스크 심사"}


class Off(Exception):
    """켜지 않았다 · 돌 수 없다(키 없음) — 까닭을 남기고 부르지 않는다."""


# ── 규칙 ───────────────────────────────────────────────────────────────────────
def pseudonym(key: str, actor: str | None) -> str | None:
    """이메일 → 가명 'p-' + HMAC-SHA256 앞 16자. 키가 같으면 늘 같은 가명(사람별로 묶을 수 있다) · 키 없이는 되돌릴 수 없다."""
    if not actor:
        return None
    return "p-" + hmac.new(key.encode("utf-8"), str(actor).strip().lower().encode("utf-8"), hashlib.sha256).hexdigest()[:16]


def kst_day(ts: int | float) -> str:
    return time.strftime("%Y-%m-%d", time.gmtime(int(ts) + 9 * 3600))


def _grams(s: str) -> set[str]:
    t = re.sub(r"\s+", "", s or "").lower()
    return {t[i:i + 2] for i in range(len(t) - 1)} if len(t) > 1 else ({t} if t else set())


def similar(a: str, b: str) -> float:
    """글자 두 자 조각 자카드(0 ~ 1)."""
    ga, gb = _grams(a), _grams(b)
    return len(ga & gb) / len(ga | gb) if ga and gb else 0.0


def _clip(s: str | None, n: int) -> str | None:
    if not s:
        return None
    m = pii.mask_text(s)
    return m if len(m) <= n else m[:n]


def role_of(ev: dict) -> str | None:
    meta = ev.get("meta") or {}
    if ev.get("source") == "conversations":
        return str(meta.get("role") or "") or None
    return {"mcp_call": "call", "procedure": "call", "tool_search": "query", "shared_claude": "session", "risk": "run"}.get(
        ev.get("surface"), "run" if meta.get("kind") == "run" else "call")


def app_of(ev: dict) -> str | None:
    if ev.get("app"):
        return str(ev["app"])
    if ev.get("surface") == "tool_search":
        meta = ev.get("meta") or {}
        ok = [o.get("t") for o in meta.get("outcomes") or [] if isinstance(o, dict) and o.get("ok") and isinstance(o.get("t"), str)]
        top = [t for t in meta.get("top") or [] if isinstance(t, str)]
        first = (ok or top or [None])[0]
        return first.split(":", 1)[0] if first and ":" in first else None
    return None


def signals_of(ev: dict, prev_user: dict | None, prev_asst: dict | None) -> list[str]:
    """결과 신호(규칙 몫) — LLM 이 나중에 근거 없음(no_evidence)을 더할 수 있다. 실패 신호가 없고 상태가 오류가 아니면 ok."""
    sig: list[str] = []
    surface, meta, status = ev.get("surface"), ev.get("meta") or {}, ev.get("status")
    text = (ev.get("output") or "")[:4000]
    if surface in _ERROR_SURFACES and status == "error":
        sig.append("tool_not_found" if _NOT_FOUND.search(text) else "tool_error")
    if surface == "tool_search":
        outs = [o for o in meta.get("outcomes") or [] if isinstance(o, dict)]
        if not outs:
            sig.append("tool_not_found")                 # 찾았는데 아무것도 부르지 않았다
        elif not any(o.get("ok") for o in outs):
            sig.append("tool_error")                     # 찾아 불렀는데 모두 실패
    turn = meta.get("turn") if isinstance(meta.get("turn"), dict) else {}
    sc = turn.get("self_check")
    if isinstance(sc, dict) and sc.get("status") == "fixed":
        sig.append("self_check_fixed")
    if role_of(ev) == "user" and ev.get("input"):
        pturn = (prev_asst or {}).get("meta", {}).get("turn") if prev_asst else None
        if isinstance(pturn, dict) and pturn.get("confirm") and _DECLINE.match(ev["input"]):
            sig.append("confirm_rejected")
        if prev_user and prev_user.get("input") and 0 <= int(ev.get("ts") or 0) - int(prev_user.get("ts") or 0) <= RE_ASK_WINDOW_S \
                and similar(ev["input"], prev_user["input"]) >= RE_ASK_SIM:
            sig.append("re_asked")
    if not FAILURE_SIGNALS.intersection(sig) and status != "error":
        sig.insert(0, "ok")
    return sig


def rule_row(ev: dict, key: str, store: InteractionStore) -> dict:
    """사건 하나 → 가공본 한 줄(LLM 칸은 비운다). 대화 저장소 원천이면 같은 대화의 바로 앞 줄들로 다시 물음 · 확인 거절을 가리고, 답 줄의
    masked_input 에는 바로 앞 사람 발화(가린 것)를 싣는다 — 질문과 답을 짝지어 보게."""
    role = role_of(ev)
    prev_user = prev_asst = None
    # 앞 줄은 사람 말(다시 물음 · 확인 거절)과 답(앞 질문)에만 쓴다 — 좌석 발언마다 찾으면 수천 줄 심의 하나가 제곱으로 느려진다
    if role in ("user", "assistant") and ev.get("source") == "conversations" and ev.get("conv_id") \
            and str(ev.get("turn_id") or "").isdigit():
        for nb in store.conv_neighbors(ev["conv_id"], int(ev["turn_id"])):
            r = str((nb.get("meta") or {}).get("role") or "")
            if r == "user" and prev_user is None:
                prev_user = nb
            elif r == "assistant" and prev_asst is None:
                prev_asst = nb
            if prev_user and prev_asst:
                break
    inp = ev.get("input")
    if role == "assistant" and not inp and prev_user:
        masked_in = _clip(prev_user.get("input"), CONTEXT_MAX)
    else:
        masked_in = _clip(inp, TEXT_MAX)
    masked_out = _clip(ev.get("output"), TEXT_MAX)
    llm = ev.get("surface") in LLM_SURFACES and role not in LLM_SKIP_ROLES and bool(masked_in or masked_out)
    return {"event_id": ev["id"], "ts": int(ev.get("ts") or time.time()), "day": kst_day(ev.get("ts") or time.time()),
            "surface": ev.get("surface"), "role": role, "pseudo": pseudonym(key, ev.get("actor")), "affiliation": ev.get("affiliation"),
            "app": app_of(ev), "tool": ev.get("tool"), "status": ev.get("status"), "masked_input": masked_in, "masked_output": masked_out,
            "signals": signals_of(ev, prev_user, prev_asst), "llm_state": "pending" if llm else "skip", "rule_ver": RULE_VER}


def rules_step(settings: Settings, store: InteractionStore) -> int:
    """가공본이 없는 사건에 규칙 칸을 짓는다 → 넣은 줄 수. 사건 하나의 규칙이 터져도 그 사건은 빈 신호 줄로 남긴다(창이 지나가도 막히지 않게)."""
    key = settings.interactions_pseudo_key
    try:
        cur = int(store.cursor("process") or 0)
    except ValueError:
        cur = 0
    n = seen = 0
    while seen < RULE_PER_TICK:
        evs, nxt = store.unprocessed(cur, LOOKBACK, RULE_BATCH)
        rows = []
        for ev in evs:
            try:
                rows.append(rule_row(ev, key, store))
            except Exception as exc:  # noqa: BLE001 — 사건 하나가 배치를 막지 않는다
                logger.warning("상호작용 가공 — 사건 %s 의 규칙이 터졌다(%s) — 빈 신호로 남긴다", ev.get("id"), type(exc).__name__)
                rows.append({"event_id": ev["id"], "ts": ev.get("ts"), "surface": ev.get("surface"), "signals": [],
                             "llm_error": f"rule: {type(exc).__name__}", "rule_ver": RULE_VER})
        n += store.put_processed(rows)
        seen += len(evs)
        moved = nxt != cur
        cur = nxt
        store.set_cursor("process", str(cur))
        if len(evs) < RULE_BATCH or not moved:
            break
    return n


# ── LLM ────────────────────────────────────────────────────────────────────────
_PROMPT_SYS = ("너는 사내 포털의 대화 기록을 분류하는 도우미다. 주어진 글은 개인정보를 가린 기록이다. 다른 말 없이 JSON 객체 하나만 답한다.")


def _prompt(row: dict) -> str:
    label = _SURFACE_LABEL.get(row["surface"], row["surface"])
    q = (row.get("masked_input") or "")[:LLM_IN_MAX]
    a = (row.get("masked_output") or "")[:LLM_IN_MAX]
    parts = [f"기록 종류: {label} · 역할: {row.get('role') or '-'}"]
    if q:
        parts.append(f"[질문 · 입력]\n{q}")
    if a:
        parts.append(f"[답 · 결과]\n{a}")
    parts.append('다음 꼴의 JSON 하나로만 답한다 — {"summary": "한두 문장 요지(80자 안)", "topic": "주제(20자 안의 짧은 구)", '
                 '"intent": "조회 · 해석 · 비교 · 작성 · 운영 · 기타 가운데 하나", '
                 '"no_evidence": 답 · 결과 글이 수치나 사실을 말하는데 도구 결과 · 출처 없이 말했으면 true, 아니면(질문만 있으면) false}')
    return "\n\n".join(parts)


def parse_llm(text: str) -> dict:
    """모델 답 → {summary, topic, intent, no_evidence}. 첫 '{' 부터 끝 '}' 까지를 JSON 으로 읽는다 — 못 읽으면 ValueError."""
    i, j = (text or "").find("{"), (text or "").rfind("}")
    if i < 0 or j <= i:
        raise ValueError("답에 JSON 객체가 없다")
    d = json.loads(text[i:j + 1])
    if not isinstance(d, dict):
        raise ValueError("답이 JSON 객체가 아니다")
    summary = str(d.get("summary") or "").strip()[:300]
    if not summary:
        raise ValueError("요지가 비었다")
    intent = str(d.get("intent") or "").strip()
    return {"summary": summary, "topic": (str(d.get("topic") or "").strip()[:60] or None),
            "intent": intent if intent in INTENTS else "기타", "no_evidence": d.get("no_evidence") is True}


async def _llm_call(cli: httpx.AsyncClient, settings: Settings, row: dict) -> dict:
    headers = {"Authorization": f"Bearer {settings.interactions_llm_key}"} if settings.interactions_llm_key else {}
    r = await cli.post(f"{settings.interactions_llm_url.rstrip('/')}/chat/completions", headers=headers, timeout=LLM_TIMEOUT_S,
                       json={"model": settings.interactions_llm_model, "temperature": 0, "max_tokens": 512,
                             "messages": [{"role": "system", "content": _PROMPT_SYS}, {"role": "user", "content": _prompt(row)}]})
    if r.status_code != 200:
        raise RuntimeError(f"LLM 답이 HTTP {r.status_code} 다")
    try:
        msg = r.json()["choices"][0]["message"]
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise RuntimeError("LLM 답의 꼴이 다르다(choices[0].message)") from exc
    out = parse_llm(str(msg.get("content") or ""))
    return {**out, "no_evidence": out["no_evidence"] and row.get("role") not in ("user", "query")}


async def busy(app, settings: Settings, cli: httpx.AsyncClient) -> str | None:
    """GLM 을 써도 되나 — 까닭 글이면 바쁘다(부르지 않는다), None 이면 한가하다. 모르면 바쁜 것으로 본다(닫힌 쪽).
    띵킹은 에이전트 서버 /health 에 수가 없고 슬래시로도 열려 요청만으로 가를 수 없다 — 이 포털에 도는 챗 턴이 하나라도 있으면 바쁘다(넉넉히)."""
    with contextlib.suppress(Exception):
        # 이 포털 프로세스의 도는 챗 턴(uvicorn 프로세스 하나)
        from app.agent.routes import _ACTIVE_TURNS, _TURN_STALE_S

        now = time.monotonic()
        if any(now - t < _TURN_STALE_S for ts in list(_ACTIVE_TURNS.values()) for t in ts):
            return "이 포털에 도는 챗 턴이 있다(띵킹일 수 있다)"
    try:
        r = await cli.get(f"{settings.agent_server_url.rstrip('/')}/health", timeout=5)
        h = r.json() if r.status_code == 200 else None
    except (httpx.HTTPError, ValueError):
        h = None
    if not isinstance(h, dict):
        return "에이전트 서버 상태를 모른다(/health 를 읽지 못했다)"
    nums = {k: h.get(k) for k in ("delib_active", "delib_queued", "review_active")}
    if not all(isinstance(v, int) and not isinstance(v, bool) for v in (nums["delib_active"], nums["delib_queued"])):
        return "에이전트 서버 /health 에 심의 수가 없다(옛 판 — 모른다)"
    on = [f"{k} {v}" for k, v in nums.items() if isinstance(v, int) and not isinstance(v, bool) and v > 0]
    return f"에이전트 서버가 바쁘다({' · '.join(on)})" if on else None


async def llm_step(app, settings: Settings, store: InteractionStore, cli: httpx.AsyncClient) -> dict:
    """요지 · 주제 · 의도 — 바쁘면 한 줄도 부르지 않는다. 부르는 동안에도 BUSY_CACHE_S 마다 다시 보고, 바빠지면 남은 줄은 다음 주기로."""
    if not settings.interactions_llm_url.strip() or not settings.interactions_llm_model.strip():
        raise Off("요지 LLM(INTERACTIONS_LLM_URL · INTERACTIONS_LLM_MODEL)이 비어 있다 — 요지 · 주제 · 의도를 채우지 않는다")
    why = await busy(app, settings, cli)
    if why:
        return {"done": 0, "failed": 0, "busy": why}
    rows = await asyncio.to_thread(store.llm_pending, LLM_PER_TICK, LLM_MAX_TRIES)
    sem = asyncio.Semaphore(max(1, min(8, int(settings.interactions_llm_concurrency or 1))))
    state = {"checked": time.monotonic(), "busy": None, "done": 0, "failed": 0, "last_error": None}
    lock = asyncio.Lock()

    async def one(row: dict) -> None:
        async with sem:
            async with lock:
                if state["busy"] is None and time.monotonic() - state["checked"] > BUSY_CACHE_S:
                    state["busy"], state["checked"] = await busy(app, settings, cli), time.monotonic()
            if state["busy"]:
                return
            try:
                got = await _llm_call(cli, settings, row)
                await asyncio.to_thread(store.set_llm, row["event_id"], ok=True, model=settings.interactions_llm_model, **got)
                state["done"] += 1
            except Exception as exc:  # noqa: BLE001 — 줄 하나의 실패는 그 줄의 시도 수로만
                why = f"{type(exc).__name__}: {str(exc)[:160]}"
                await asyncio.to_thread(store.set_llm, row["event_id"], ok=False, model=settings.interactions_llm_model, error=why,
                                        max_tries=LLM_MAX_TRIES)
                state["failed"] += 1
                state["last_error"] = why
    await asyncio.gather(*(one(r) for r in rows))
    if rows and state["done"] == 0 and state["failed"]:
        raise RuntimeError(f"요지 LLM 을 {state['failed']}번 불러 한 번도 받지 못했다 — {state['last_error']}")
    return {"done": state["done"], "failed": state["failed"], "busy": state["busy"], "pending_seen": len(rows)}


# ── 임베딩 ─────────────────────────────────────────────────────────────────────
async def embed_step(settings: Settings, store: InteractionStore) -> int:
    rows = await asyncio.to_thread(store.embed_pending, EMBED_PER_TICK)
    n = 0
    for i in range(0, len(rows), EMBED_BATCH):
        part = rows[i:i + EMBED_BATCH]
        vecs = await conv_search.embed([t for _, t in part], settings.embed_base_url, "passage")
        tag = conv_search.current_tag()
        n += await asyncio.to_thread(store.put_vectors, [(eid, tag, v) for (eid, _), v in zip(part, vecs, strict=True)])
    return n


# ── 한 주기 · 상태 ─────────────────────────────────────────────────────────────
def _new_status() -> dict:
    return {k: {"state": "waiting", "why": None, "last_ok": None, "fails": 0, "rows": 0} for k in ("rules", "llm", "embed")} | {
        "last_run": None, "window": None}


def in_window(settings: Settings, now: float | None = None) -> bool:
    """KST 창 '시작-끝'(끝은 빼고 · 시작 > 끝이면 자정을 넘는다) 안인가. 비면 늘 · 꼴이 틀리면 돌지 않는다(자동 파이프라인 야간 창과 같은 읽기)."""
    raw = (settings.interactions_process_hours or "").strip()
    if not raw:
        return True
    try:
        a, b = (int(x) for x in raw.split("-"))
    except ValueError:
        return False
    if not (0 <= a <= 23 and 0 <= b <= 23) or a == b:
        return False
    h = time.gmtime(int(time.time() if now is None else now) + 9 * 3600).tm_hour
    return a <= h < b if a < b else (h >= a or h < b)


async def run_once(app, settings: Settings, store: InteractionStore, *, client: httpx.AsyncClient | None = None,
                   now: float | None = None) -> dict:
    """한 번 돈다 → 단계별 {state, …}. 예외를 내지 않는다. 키가 없으면 아무것도 하지 않고 rules 가 off(까닭)다. 창 밖이면 돌지 않는다."""
    st = getattr(app.state, "interactions_process", None) or _new_status()
    app.state.interactions_process = st
    st["last_run"] = time.time()
    if not settings.interactions_pseudo_key.strip():
        st["rules"].update(state="off", why="가명 키(INTERACTIONS_PSEUDO_KEY)가 없다 — 가공층이 돌지 않는다")
        return {"rules": {"off": st["rules"]["why"]}}
    if not in_window(settings, now):
        st["window"] = f"창({settings.interactions_process_hours} KST) 밖 — 다음 창에서 돈다"
        return {"window": st["window"]}
    st["window"] = None
    own = client is None
    cli = client or httpx.AsyncClient()
    out: dict = {}
    try:
        steps = (("rules", lambda: asyncio.to_thread(rules_step, settings, store)),
                 ("llm", lambda: llm_step(app, settings, store, cli)),
                 ("embed", lambda: embed_step(settings, store)))
        for name, step in steps:
            s = st[name]
            try:
                got = await step()
                rows = got if isinstance(got, int) else got.get("done", 0)
                busy_why = got.get("busy") if isinstance(got, dict) else None
                s.update(state="busy" if busy_why else "ok", why=busy_why, fails=0, rows=s["rows"] + rows,
                         last_ok=s["last_ok"] if busy_why else time.time())
                out[name] = got
            except asyncio.CancelledError:
                raise
            except Off as exc:
                s.update(state="off", why=str(exc), fails=0)
                out[name] = {"off": str(exc)}
            except Exception as exc:  # noqa: BLE001 — 까닭을 남기고 다음 단계로
                why = f"{type(exc).__name__}: {str(exc)[:200]}"
                s.update(state="error", why=why, fails=s["fails"] + 1)
                out[name] = {"error": why}
                if s["fails"] in (1, FAILING_AFTER) or s["fails"] % 10 == 0:
                    logger.warning("상호작용 가공 — %s 단계 실패(%d번째 · 다음 주기에 다시): %s", name, s["fails"], why)
    finally:
        if own:
            await cli.aclose()
    return out


def problems(app, settings: Settings) -> list[str]:
    """가공층 문제 코드 — 켰는데 키가 없음 · 단계가 잇달아 실패. 꺼진 박스(INTERACTIONS_PROCESS_S 0)는 빈 목록."""
    if int(settings.interactions_process_s or 0) <= 0:
        return []
    if not settings.interactions_pseudo_key.strip():
        return ["process_no_key"]
    out = []
    task = getattr(app.state, "interactions_process_task", None)
    if task is None or task.done():
        out.append("process_dead")
    st = getattr(app.state, "interactions_process", None) or {}
    for name in ("rules", "llm", "embed"):
        if (st.get(name) or {}).get("fails", 0) >= FAILING_AFTER:
            out.append(f"failing:process_{name}")
    return out


def health_view(app, settings: Settings) -> dict | None:
    """/health/interactions 의 process 칸(무인증 — 상태 낱말 · 시각만). 꺼진 박스는 None(칸을 싣지 않는다)."""
    if int(settings.interactions_process_s or 0) <= 0:
        return None
    st = getattr(app.state, "interactions_process", None) or _new_status()
    return {k: {"state": st[k]["state"], "last_ok": int(st[k]["last_ok"]) if st[k]["last_ok"] else None} for k in ("rules", "llm", "embed")} | {
        "in_window": in_window(settings)}


def detail_view(app) -> dict | None:
    """분석가 화면 머리 — 단계별 상태와 까닭 글(세션 뒤라 글을 싣는다)."""
    st = getattr(app.state, "interactions_process", None)
    return None if st is None else json.loads(json.dumps(st, default=str))


async def run(app, settings: Settings, store: InteractionStore, every: float) -> None:
    delay = min(every, 30.0)
    while True:
        await asyncio.sleep(delay)
        delay = every
        await run_once(app, settings, store)


def start(app, settings: Settings, store: InteractionStore) -> asyncio.Task | None:
    """기동 때 — INTERACTIONS_PROCESS_S 가 0 이하면 띄우지 않는다(기본 — 가공층이 비어 있고 지금과 같다)."""
    every = int(settings.interactions_process_s or 0)
    if every <= 0:
        return None
    if not settings.interactions_pseudo_key.strip():
        logger.warning("상호작용 가공 — INTERACTIONS_PROCESS_S 는 켜졌는데 가명 키(INTERACTIONS_PSEUDO_KEY)가 없어 돌지 않는다(/health/interactions 가 붉다)")
    return asyncio.get_running_loop().create_task(run(app, settings, store, float(every)), name="interactions-process")


async def stop(task: asyncio.Task | None) -> None:
    if task is None:
        return
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task
