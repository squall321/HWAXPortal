# 자동 파이프라인 실행을 심의 근거로 옮기는 다리 — 해석 단계의 결과 봉투와 보고서 단계의 글(docs/auto-pipeline AP-32 · 사용자 결정 11-30 「사람이 눌러 시작」)
"""판정이 기준을 넘은 실행(fail · marginal)을 사람이 「심의로 넘기기」 로 연다. 실행은 서비스 신원이 낸 것이지만 심의는 **누른 사람의 이름 · GLM 몫**으로
열린다 — 서비스 신원이 심의를 여는 길은 만들지 않는다. 절차 실행 → 심의(docs/procedures W-114)와 같은 꼴이다: 브라우저는 실행 id 만 보내고 근거는
중계(app/agent/routes.py)가 원장에서 지어 싣는다(브라우저가 지은 근거는 믿지 않는다).

근거는 앱이 낸 날것이다 — 결론을 지어 넣지 않는다(심의 헌법 P1). 다만 그 단계가 **어떻게 끝났는지**(막힘 · 실패 · 판정)는 날것의 일부라 결과 머리에
한 줄로 적는다. 끝나지 않은 단계(대기 · 제출됨 · 도는 중)는 근거가 아니다. 상한은 절차 다리와 같다 — 40건 · 결과 150,000자, 넘친 것은 근거 안에서 말한다.
"""
from __future__ import annotations

import json

EVID_ITEMS = 40
EVID_RESULT_MAX = 150_000
ESCALATE_VERDICTS = ("fail", "marginal")       # 심의로 넘기기를 권하는 판정 — 화면 단추가 뜨는 조건
_ENDED = ("done", "failed", "blocked")          # 근거가 되는 단계 상태 — 끝난 것만
_STATE_KO = {"done": "완료", "failed": "실패", "blocked": "막힘"}
_VERDICT_KO = {"pass": "통과", "marginal": "경계", "fail": "실패"}


def _clip(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    tail = f"\n…[원문 {len(text):,}자 가운데 앞부분만 실었다 — 전문은 자동 파이프라인 실행 원장에 있다]"
    return text[:max(0, limit - len(tail))] + tail


def _spec_steps(store, run: dict) -> dict:
    spec = store.version_spec(run["rule_id"], run["version_no"]) or {}
    return {s.get("id"): s for s in spec.get("steps") or [] if isinstance(s, dict)}


def _items(store, run: dict) -> list[dict]:
    """근거 후보 — 끝난 해석 단계(결과 봉투 · 막힘 · 실패의 까닭)와 쓴 보고서. 단계 차례 그대로."""
    rule = store.get_rule(run["rule_id"]) or {}
    title = rule.get("title") or run["rule_id"]
    specs = _spec_steps(store, run)
    out = []
    for s in store.steps(run["id"]):
        sid, kind, state = s["step_id"], s.get("kind"), s.get("state")
        sp = specs.get(sid) or {}
        where = f"자동 파이프라인 «{title}» 판 {run['version_no']} · 과제 {run['project']} · 차수 {run['revision']} · 단계 {sid}"
        if kind == "analysis" and state in _ENDED:
            app, profile = sp.get("app") or "?", sp.get("profile") or "?"
            head = f"[단계 {_STATE_KO.get(state, state)}"
            if s.get("verdict"):
                head += f" · 판정 {_VERDICT_KO.get(s['verdict'], s['verdict'])}"
            head += "]"
            body = s.get("result") if isinstance(s.get("result"), dict) else None
            if body is not None:
                text = head + "\n" + json.dumps(body, ensure_ascii=False, indent=1)
            else:
                text = head + (f" 까닭 — {s['error']}" if s.get("error") else "")
            out.append({"source": where, "tool": f"{app}:auto_result",
                        "args": json.dumps({"project": run["project"], "revision": run["revision"], "profile": profile}, ensure_ascii=False),
                        "result": _clip(text, EVID_RESULT_MAX), "_verdict": s.get("verdict"), "_state": state})
        elif kind and kind.startswith("report") and s.get("report_md"):
            out.append({"source": f"{where}(코드가 쓴 보고서)", "tool": "auto_pipeline:report", "args": "",
                        "result": _clip(str(s["report_md"]), EVID_RESULT_MAX), "_verdict": None, "_state": state})
    return out


def summary(store, run: dict) -> dict:
    """화면에 보일 것 — 실을 근거 수 · 판정 셈 · 상한을 넘겨 뺀 수. 근거 본문은 내지 않는다(심의를 열 때 서버가 싣는다)."""
    items = _items(store, run)
    verdicts: dict = {}
    for it in items:
        if it["_verdict"]:
            verdicts[it["_verdict"]] = verdicts.get(it["_verdict"], 0) + 1
    rule = store.get_rule(run["rule_id"]) or {}
    return {"run_id": run["id"], "title": f"{rule.get('title') or run['rule_id']} · {run['project']} · {run['revision']}",
            "state": run["state"], "evidence_count": min(len(items), EVID_ITEMS), "dropped": max(0, len(items) - EVID_ITEMS),
            "verdicts": verdicts, "escalate": any(verdicts.get(v) for v in ESCALATE_VERDICTS)}


def evidence(store, run: dict) -> list[dict]:
    """심의 근거 `[{source, tool, args, result}]` — 끝난 단계가 하나도 없으면 빈 목록(부르는 쪽이 422 로 거절한다)."""
    items = _items(store, run)
    picked = [{k: v for k, v in it.items() if not k.startswith("_")} for it in items[:EVID_ITEMS]]
    if len(items) > EVID_ITEMS and picked:
        picked[-1]["result"] = (picked[-1]["result"] + f"\n[자동 파이프라인 근거 상한 {EVID_ITEMS}건 — 뒤 {len(items) - EVID_ITEMS}건은 싣지 않았다]")
    return picked
