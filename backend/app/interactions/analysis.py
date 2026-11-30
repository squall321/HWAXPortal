# 상호작용 활용층 — 집계(가공층만) · 평가셋 내보내기 · 실패 지도와 플랫폼 요청서 초안 · 지식 후보를 AIDataHub 로(docs/interaction-data PLAN 4-4 · M6)
"""넷 다 가린 것만 낸다.
  · 집계 — 가공층(processed)만 읽는다(원문 칸을 읽지 않는다). 사람은 가명으로만 세고, 소속은 서로 다른 사람이 K_MIN(5) 명 이상인 것만 이름을
    보이며 나머지는 '5명 미만 소속 묶음' 한 칸으로 접는다(그 묶음도 5명 미만이면 숨기고 숨긴 수만 적는다 — OD-9 와 같은 k).
  · 평가셋 — ① 도구 검색 정답 후보: 실사용 질의 → 찾은 뒤 성공한 호출(게이트웨이 tool_search_eval/pairs.jsonl 의 줄 꼴 — 사람이 검토해 박스
    정답쌍(POST /search-review)으로 올린다, source 'interactions' · reviewed false) ② A/B 재생 질문: 대화마다 첫 사람 발화(에이전트 서버
    tools/delib_ab.py --questions 가 읽는 꼴 — 한 줄에 하나 · '#' 주석). 글은 개인정보 가림(pii) 뒤다.
  · 실패 지도 — 앱마다 결과 신호의 수와 실패가 많은 도구, 그 앱 세션에 보낼 요청서 초안(마크다운 — 가린 사례 앞부분). 박스 안에서만 만들고 보낸다.
  · 지식 후보 — 분석가가 올리고(가린 질문 · 답) 다른 사람(승인자)이 승인해야 AIDataHub 로 간다. AIDataHub 의 검색은 기록 상태를 거르지 않아
    보내는 순간 다른 사람의 근거가 되므로 승인 전에는 보내지 않는다(PLAN §7)."""
from __future__ import annotations

import hashlib
import json
import re
import time
from collections import Counter, defaultdict

import httpx

from app.config import Settings
from app.interactions import pii
from app.interactions.process import FAILURE_SIGNALS, SIGNALS
from app.interactions.store import InteractionStore

K_MIN = 5
FOLDED = "5명 미만 소속 묶음"
TOPICS_TOP = 30
GOLD_RX = re.compile(r"^[^:\s]+:\S+$")       # 게이트웨이 평가셋 정답 꼴 '앱키:원래 이름'(/search-review 검사와 같다)
QUERY_MAX = 500                              # /search-review 의 질의 상한
REPLAY_MAX_CHARS = 2000
AIDH_SOURCE = "hwax-interactions"
AIDH_DEFAULT = {"data_type": "DOC", "team": "HE", "group": "CAE", "doc_type": "faq", "status": "approved"}
_SLASH = re.compile(r"^\s*/\S+\s*")


def since_day(days: int, now: float | None = None) -> str:
    t = int(time.time() if now is None else now) - max(0, int(days) - 1) * 86400
    return time.strftime("%Y-%m-%d", time.gmtime(t + 9 * 3600))


def _sig(raw) -> list[str]:
    try:
        v = json.loads(raw or "[]")
    except ValueError:
        return []
    return [x for x in v if isinstance(x, str)] if isinstance(v, list) else []


# ── 집계(가공층만) ──────────────────────────────────────────────────────────────
def aggregate(store: InteractionStore, days: int = 30) -> dict:
    rows = store.processed_rows(since_day=since_day(days), cols=("day", "surface", "app", "intent", "topic", "signals", "pseudo", "affiliation",
                                                                  "role"))
    by_day: Counter = Counter()
    by_surface: Counter = Counter()
    by_app: Counter = Counter()
    by_intent: Counter = Counter()
    by_signal: Counter = Counter()
    topics: dict[str, dict] = defaultdict(lambda: {"n": 0, "people": set(), "not_found": 0})
    aff: dict[str, dict] = defaultdict(lambda: {"n": 0, "people": set()})
    app_intent: Counter = Counter()
    people: set = set()
    for day, surface, app, intent, topic, sig, pseudo, affiliation, _role in rows:
        s = _sig(sig)
        by_day[day] += 1
        by_surface[surface] += 1
        by_app[app or "(앱 없음)"] += 1
        for x in s:
            by_signal[x] += 1
        if intent:
            by_intent[intent] += 1
            app_intent[(app or "(앱 없음)", intent)] += 1
        if topic:
            t = topics[topic]
            t["n"] += 1
            if pseudo:
                t["people"].add(pseudo)
            if "tool_not_found" in s:
                t["not_found"] += 1
        if pseudo:
            people.add(pseudo)
            a = aff[affiliation or "(소속 없음)"]
            a["n"] += 1
            a["people"].add(pseudo)
    shown, folded_n, folded_p, hidden = [], 0, set(), 0
    for name, a in sorted(aff.items(), key=lambda kv: -kv[1]["n"]):
        if len(a["people"]) >= K_MIN:
            shown.append({"affiliation": name, "events": a["n"], "people": len(a["people"])})
        else:
            folded_n += a["n"]
            folded_p |= a["people"]
    if folded_n:
        if len(folded_p) >= K_MIN:
            shown.append({"affiliation": FOLDED, "events": folded_n, "people": len(folded_p)})
        else:
            hidden = folded_n
    top = sorted(topics.items(), key=lambda kv: (-kv[1]["n"], kv[0]))[:TOPICS_TOP]
    demand = sorted(((k, v) for k, v in topics.items() if v["not_found"]), key=lambda kv: (-kv[1]["not_found"], kv[0]))[:TOPICS_TOP]
    return {"days": days, "since": since_day(days), "events": len(rows), "people": len(people),
            "by_day": dict(sorted(by_day.items())), "by_surface": dict(by_surface.most_common()), "by_app": dict(by_app.most_common(40)),
            "by_intent": dict(by_intent.most_common()), "by_signal": {k: by_signal.get(k, 0) for k in SIGNALS},
            "topics": [{"topic": k, "events": v["n"], "people": len(v["people"])} for k, v in top],
            "demand": [{"topic": k, "not_found": v["not_found"], "events": v["n"]} for k, v in demand],
            "app_intent": [{"app": a, "intent": i, "events": n} for (a, i), n in app_intent.most_common(60)],
            "affiliations": shown, "affiliations_hidden_events": hidden, "k_min": K_MIN,
            "llm_filled": sum(by_intent.values())}


# ── 실패 지도 ───────────────────────────────────────────────────────────────────
def failure_map(store: InteractionStore, days: int = 30) -> dict:
    rows = store.processed_rows(since_day=since_day(days), cols=("app", "tool", "surface", "signals"))
    apps: dict[str, dict] = defaultdict(lambda: {"total": 0, "signals": Counter(), "tools": defaultdict(Counter)})
    for app, tool, _surface, sig in rows:
        a = apps[app or "(앱 없음)"]
        a["total"] += 1
        s = _sig(sig)
        for x in s:
            a["signals"][x] += 1
        if tool:
            a["tools"][tool]["calls"] += 1
            for x in s:
                if x in FAILURE_SIGNALS:
                    a["tools"][tool][x] += 1
    out = []
    for name, a in apps.items():
        fails = sum(v for k, v in a["signals"].items() if k in FAILURE_SIGNALS)
        tools = sorted(({"tool": t, "calls": c["calls"], **{k: c[k] for k in FAILURE_SIGNALS if c[k]}} for t, c in a["tools"].items()
                        if any(c[k] for k in FAILURE_SIGNALS)), key=lambda x: -sum(v for k, v in x.items() if k in FAILURE_SIGNALS))[:15]
        out.append({"app": name, "total": a["total"], "failures": fails, "rate": round(fails / a["total"], 3) if a["total"] else 0.0,
                    "signals": {k: a["signals"].get(k, 0) for k in SIGNALS}, "tools": tools})
    out.sort(key=lambda x: (-x["failures"], x["app"]))
    return {"days": days, "since": since_day(days), "apps": out}


def request_draft(store: InteractionStore, app: str, days: int = 30, examples: int = 5) -> str:
    """그 앱 세션에 보낼 요청서 초안(마크다운) — 수 · 실패가 많은 도구 · 가린 사례 앞부분. 사람이 다듬어 보낸다(리포 · Drive 에 싣지 않는다)."""
    fm = next((a for a in failure_map(store, days)["apps"] if a["app"] == app), None)
    if fm is None:
        raise LookupError(f"그 기간({days}일)에 '{app}' 의 가공본이 없다")
    where, args = ("app = ?", (app,)) if app != "(앱 없음)" else ("app IS NULL", ())
    samples = store.processed_rows(since_day=since_day(days), cols=("tool", "signals", "masked_input", "masked_output"),
                                   where=f"{where} AND signals NOT LIKE '[\"ok\"%'", args=args, limit=examples * 20)   # ok 가 맨 앞이면 실패 신호가 없다
    now = time.strftime("%Y-%m-%d %H:%M", time.gmtime(time.time() + 9 * 3600))
    lines = [f"# {app} — 상호작용 실패 지도 요청서 초안", "",
             f"- 기간: 최근 {days}일({since_day(days)} ~) · 만든 때 {now} KST",
             "- 출처: HWAX 포털 상호작용 가공층(개인정보 · 비밀을 가린 사본 — 원문 아님). 사람이 다듬어 그 앱 세션에 보낸다.", "",
             "## 수", "", "| 신호 | 수 |", "|---|---|", f"| 전체 사건 | {fm['total']} |"]
    lines += [f"| {k} | {v} |" for k, v in fm["signals"].items() if v]
    lines += ["", f"실패 신호 합 {fm['failures']} · 비율 {fm['rate']:.1%}", ""]
    if fm["tools"]:
        lines += ["## 실패가 많은 도구", "", "| 도구 | 호출 | 실패 신호 |", "|---|---|---|"]
        for t in fm["tools"]:
            lines.append(f"| `{t['tool']}` | {t['calls']} | " + " · ".join(f"{k} {v}" for k, v in t.items() if k in FAILURE_SIGNALS) + " |")
        lines.append("")
    picked = [r for r in samples if FAILURE_SIGNALS.intersection(_sig(r[1]))][:examples]
    if picked:
        lines += ["## 사례(가린 글 앞부분)", ""]
        for i, (tool, sig, q, a) in enumerate(picked, 1):
            body = re.sub(r"\s+", " ", (a or q or "")).strip()[:300]
            lines.append(f"{i}. `{tool or '-'}` — {' · '.join(x for x in _sig(sig) if x in FAILURE_SIGNALS)}: {body}")
        lines.append("")
    lines += ["## 청하는 것", "", "- (사람이 쓴다) 위 도구의 실패 원인 확인 · 설명 · 오류 글 개선 · 빠진 기능", ""]
    return "\n".join(lines)


# ── 평가셋 내보내기 ─────────────────────────────────────────────────────────────
def _norm(q: str) -> str:
    return re.sub(r"\s+", " ", q or "").strip()


def search_pairs(store: InteractionStore, days: int = 30, limit: int = 50_000) -> list[dict]:
    """도구 검색 정답 후보 — 실사용 질의(가린 것) → 찾은 뒤 성공한 호출. 같은 질의(빈칸 · 대소문자 무시)는 하나로 합치고 정답을 모은다(10개까지)."""
    merged: dict[str, dict] = {}
    evs = store.events_rows(surface="tool_search", since=int(time.time()) - days * 86400, limit=limit)
    for ev in sorted(evs, key=lambda e: (e["ts"], e["id"])):          # 오래된 것부터 — 정답 차례가 처음 본 차례다
        q = _norm(pii.mask_text(ev.get("input") or "") or "")
        if not q or len(q) > QUERY_MAX:
            continue
        outs = [o for o in (ev.get("meta") or {}).get("outcomes") or [] if isinstance(o, dict)]
        gold = [o["t"] for o in sorted(outs, key=lambda o: (o.get("r") is None, o.get("r") or 0))
                if o.get("ok") and isinstance(o.get("t"), str) and GOLD_RX.match(o["t"])]
        if not gold:
            continue
        k = q.lower()
        m = merged.setdefault(k, {"query": q, "gold": [], "n": 0, "ok": 0, "events": []})
        m["n"] += 1
        m["ok"] += len(gold)
        m["events"].append(ev["id"])
        for g in gold:
            if g not in m["gold"] and len(m["gold"]) < 10:
                m["gold"].append(g)
    out = []
    for k, m in sorted(merged.items(), key=lambda kv: (-kv[1]["n"], kv[0])):
        out.append({"id": "ix-" + hashlib.sha1(k.encode("utf-8")).hexdigest()[:10], "query": m["query"], "gold": m["gold"],
                    "source": "interactions", "reviewed": False, "ref": f"상호작용 원장 tool_search {m['n']}건",
                    "note": f"실사용 질의 {m['n']}번 · 찾은 뒤 성공한 호출 {m['ok']}번 — 사람이 검토해 정답으로(POST /search-review)"})
    return out


def replay_questions(store: InteractionStore, days: int = 30, surfaces: tuple[str, ...] = ("web_delib", "think", "web_chat"),
                     limit: int = 200) -> list[str]:
    """A/B 재생 질문 — 대화마다 첫 사람 발화(가린 것 · 한 줄 · 앞의 슬래시 명령을 뗀다). 같은 질문은 하나."""
    seen, out = set(), []
    since = int(time.time()) - days * 86400
    for surface in surfaces:
        first: dict[str, tuple[int, int, str]] = {}
        for ev in store.events_rows(surface=surface, since=since, limit=200_000):
            if not ev.get("input") or not ev.get("conv_id"):
                continue
            turn = int(ev["turn_id"]) if str(ev.get("turn_id") or "").isdigit() else 0
            if ev["conv_id"] not in first or turn < first[ev["conv_id"]][0]:
                first[ev["conv_id"]] = (turn, int(ev["ts"]), ev["input"])
        for _turn, _ts, q in sorted(first.values(), key=lambda v: (v[1], v[2])):      # 대화가 열린 차례

            line = _norm(_SLASH.sub("", pii.mask_text(q) or ""))[:REPLAY_MAX_CHARS]
            if len(line) < 5 or line.lower() in seen:
                continue
            seen.add(line.lower())
            out.append(line)
            if len(out) >= limit:
                return out
    return out


def replay_text(questions: list[str], days: int) -> str:
    head = [f"# 상호작용 원장에서 뽑은 A/B 재생 질문 — 최근 {days}일 · 대화마다 첫 사람 발화 · 개인정보 가림 뒤({len(questions)}개)",
            "# 에이전트 서버 tools/delib_ab.py --questions <이 파일> 이 읽는 꼴(한 줄에 하나 · # 주석). 박스 밖으로 내보내지 않는다."]
    return "\n".join(head + [q.lstrip("#") for q in questions]) + "\n"


# ── 지식 후보 → AIDataHub ───────────────────────────────────────────────────────
class SendOff(Exception):
    """보낼 곳이 없다(키가 비었다) — 승인은 그대로 두고 보내지 않는다."""


def aidh_record(settings: Settings, cand: dict) -> dict:
    """승인된 후보 → AIDataHub 기록 한 장(import 꼴). 머리는 기본값 위에 박스 설정(INTERACTIONS_AIDH_RECORD)을 덮는다. 같은 후보는 같은
    _external_id 라 다시 보내면 같은 기록을 바꾼다."""
    head = {**AIDH_DEFAULT, **(settings.interactions_aidh_record or {})}
    rec = {**head, "_external_id": cand["id"], "year": int(time.strftime("%Y", time.gmtime(time.time() + 9 * 3600))),
           "title": cand["title"], "summary": cand["question"][:300], "source_system": AIDH_SOURCE,
           "tags": sorted({*head.get("tags", []), "interactions"}),
           "content": {"question": cand["question"], "answer": cand["answer"], "source": AIDH_SOURCE,
                       "approved_by": cand.get("decided_by"), "approved_at": cand.get("decided_at"), "candidate_id": cand["id"]}}
    if cand.get("agent_key"):
        rec["agents"] = [cand["agent_key"]]
    return rec


async def send_knowledge(settings: Settings, cand: dict, client: httpx.AsyncClient | None = None) -> dict:
    """AIDataHub /api/records/import(auto_seq · external_source) → {id, action}. 실패면 RuntimeError(까닭 — 키 · 주소는 싣지 않는다)."""
    key = settings.interactions_aidh_api_key.strip()
    if not key:
        raise SendOff("AIDataHub 키(INTERACTIONS_AIDH_API_KEY)가 없어 보내지 않는다 — 승인은 남는다")
    base = (settings.interactions_aidh_url or settings.embed_base_url).rstrip("/")
    own = client is None
    cli = client or httpx.AsyncClient()
    try:
        r = await cli.post(f"{base}/api/records/import", params={"auto_seq": "true", "external_source": AIDH_SOURCE},
                           headers={"X-API-Key": key}, json={"records": [aidh_record(settings, cand)]}, timeout=60)
    except httpx.HTTPError as exc:
        raise RuntimeError(f"AIDataHub 에 닿지 못했다({type(exc).__name__})") from exc
    finally:
        if own:
            await cli.aclose()
    if r.status_code != 200:
        raise RuntimeError(f"AIDataHub 가 HTTP {r.status_code} 로 답했다" + (" — 키를 받지 않았다" if r.status_code in (401, 403) else ""))
    try:
        res = (r.json().get("results") or [None])[0]
    except (ValueError, AttributeError) as exc:
        raise RuntimeError("AIDataHub 답의 꼴이 다르다(results)") from exc
    if not isinstance(res, dict) or res.get("error") or not res.get("id"):
        raise RuntimeError(f"AIDataHub 가 기록을 받지 않았다 — {str((res or {}).get('error') or res)[:200]}")
    return {"id": res["id"], "action": res.get("action")}
