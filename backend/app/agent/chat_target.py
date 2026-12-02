# 웹 챗 대화 대상 핀의 포털 몫 — 리스크 과제 목록 · 다음 걸음 답을 화면의 대상 꼴로, 챗 요청의 target 칸(docs/request-1125 WD-10 (가))
"""docs/request-1125 R25-32.

포털은 과제 목록을 쥐지 않는다 — 고르기 화면의 후보와 채우는 값은 그 사람의 PAT 로 게이트웨이의 리스크 앱 도구를 불러 받은 것이다(심의 주제
고르기와 같은 길, agent/subject.py). 고른 값은 챗 요청의 target 칸으로 에이전트 서버에 가서 이 턴의 안내 한 단락이 된다(HWAXAgentServer
chat_target.note) — 도구 인자는 바꾸지 않는다. 넷은 리스크 앱이 쥐지 않아 사람이 적는다.
"""
from __future__ import annotations

from pydantic import BaseModel, Field

# 게이트웨이의 호출 전용 별칭(<백엔드 키에서 하이픈 뺀 것>_<도구> — 겹침 · 접두와 무관하게 늘 선다). 백엔드 키는 권한표 risk 의 gateway 값이다.
RISK_BACKEND = "heax-hwax_risk"
LIST_CALL = f"{RISK_BACKEND.replace('-', '')}_risk_list_projects"
NEXT_CALL = f"{RISK_BACKEND.replace('-', '')}_risk_next_step"
FEATURE = "plat:risk"
PROJECTS_MAX = 200


def _s(v, cap: int) -> str | None:
    return v.strip()[:cap] or None if isinstance(v, str) else None


def project_rows(body: dict) -> dict:
    """risk_list_projects 답({projects[{id, code, name, stage, my_role, …}]}) → 고르기 화면의 행(앞 PROJECTS_MAX 개, 넘으면 truncated)."""
    rows = []
    projects = body.get("projects") if isinstance(body, dict) else None
    for p in projects if isinstance(projects, list) else []:
        if not isinstance(p, dict) or not _s(p.get("id"), 64):
            continue
        rows.append({"id": _s(p.get("id"), 64), "code": _s(p.get("code"), 80), "name": _s(p.get("name"), 200),
                     "stage": _s(p.get("stage"), 40), "my_role": _s(p.get("my_role"), 20)})
    return {"rows": rows[:PROJECTS_MAX], "count": len(rows), "truncated": len(rows) > PROJECTS_MAX}


def _source_ref(sources, kind: str) -> tuple[dict, dict]:
    """과제의 소스 카드 가운데 그 종류의 앞 카드 하나의 (ref, probe) — 리스크 앱 캡처도 종류마다 앞 카드만 읽는다."""
    for s in sources if isinstance(sources, list) else []:
        if isinstance(s, dict) and s.get("kind") == kind:
            ref = s.get("ref") if isinstance(s.get("ref"), dict) else {}
            probe = s.get("probe") if isinstance(s.get("probe"), dict) else {}
            return ref, probe
    return {}, {}


def target_of(body: dict) -> dict:
    """risk_next_step 답 → 대상 값(ChatTarget 의 칸, 넷 빼고). 과제 · 전작은 project 칸, 보드 · 설계 · 해석 모델은 facts.sources 의 카드 ref
    (ecad {odb_job_id} — 보드 이름 · 모델 · 판은 카드 probe.board), 비교 쌍은 facts.pair 다. 없는 칸은 싣지 않는다."""
    project = body.get("project") if isinstance(body.get("project"), dict) else {}
    facts = body.get("facts") if isinstance(body.get("facts"), dict) else {}
    sources = facts.get("sources")
    ecad, ecad_probe = _source_ref(sources, "ecad")
    board = ecad_probe.get("board") if isinstance(ecad_probe.get("board"), dict) else {}
    mcad, _ = _source_ref(sources, "mcad")
    dyna, _ = _source_ref(sources, "dyna")
    pair = facts.get("pair") if isinstance(facts.get("pair"), dict) else {}
    out = {
        "risk_project_id": _s(project.get("id"), 64), "code": _s(project.get("code"), 80), "name": _s(project.get("name"), 200),
        "stage": _s(project.get("stage"), 40), "predecessor_project_id": _s(project.get("predecessor_project_id"), 64),
        "ecad_job_id": _s(ecad.get("odb_job_id"), 64), "ecad_name": _s(board.get("name"), 200),
        "ecad_model": _s(board.get("model"), 120), "ecad_revision": _s(board.get("revision"), 80),
        "mcad_project_id": _s(mcad.get("stepforge_project_id"), 64),
        "dyna_session_id": _s(dyna.get("session_id"), 64), "dyna_file_id": _s(dyna.get("file_id"), 64),
        "base_snapshot_id": _s(pair.get("base_snapshot_id"), 64), "target_snapshot_id": _s(pair.get("target_snapshot_id"), 64),
    }
    return {k: v for k, v in out.items() if v}


class ChatTarget(BaseModel):
    """챗 요청의 대상 칸 — 사람이 고정한 리스크 과제와 그 과제의 사실(화면이 /agent/target/resolve 로 채운 것) · 사람이 적은 넷. 모르는 칸은
    422 다. 칸 이름 · 상한은 에이전트 서버 chat_target.FIELDS 와 같아야 한다(tests/test_chat_target.py 가 견준다)."""
    model_config = {"extra": "forbid"}

    risk_project_id: str = Field(min_length=1, max_length=64)
    code: str | None = Field(default=None, max_length=80)
    name: str | None = Field(default=None, max_length=200)
    stage: str | None = Field(default=None, max_length=40)
    predecessor_project_id: str | None = Field(default=None, max_length=64)
    ecad_job_id: str | None = Field(default=None, max_length=64)
    ecad_name: str | None = Field(default=None, max_length=200)
    ecad_model: str | None = Field(default=None, max_length=120)
    ecad_revision: str | None = Field(default=None, max_length=80)
    mcad_project_id: str | None = Field(default=None, max_length=64)
    dyna_session_id: str | None = Field(default=None, max_length=64)
    dyna_file_id: str | None = Field(default=None, max_length=64)
    base_snapshot_id: str | None = Field(default=None, max_length=64)
    target_snapshot_id: str | None = Field(default=None, max_length=64)
    net: str | None = Field(default=None, max_length=120)
