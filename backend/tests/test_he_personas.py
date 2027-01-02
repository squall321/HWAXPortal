# HE팀 MCP 운영자 정본(he-team.json)·동기화 스크립트·조직도 라벨·에이전트서버 상한이 서로 맞는지
"""HE팀 페르소나는 네 곳이 맞물린다.

  정본      infra/personas/he-team.json          키·묶음·앱·사전 지식
  동기화    infra/scripts/sync-he-personas.py    system_prompt 조립·도구 이름 대조·AIDataHub upsert
  조직도    frontend/.../personaCatalog.ts       HE_GROUP_LABEL(묶음 라벨)
  에이전트  HWAXAgentServer/app.py               PERSONA_ROLE_MAX(역할을 이만큼만 싣는다)

한 곳만 고치면 조용히 샌다 — 묶음 라벨이 빠지면 조직도에 코드가 뜨고, 상한이 어긋나면 역할 뒤쪽
('답하는 법')이 잘린 채 돈다.
"""

import importlib.util
import json
import os
import re
import subprocess
import urllib.error
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[2]
_SPEC = _ROOT / "infra" / "personas" / "he-team.json"
_SCRIPT = _ROOT / "infra" / "scripts" / "sync-he-personas.py"
_CATALOG = _ROOT / "frontend" / "src" / "components" / "chat" / "personaCatalog.ts"
_AGENT = _ROOT.parent / "HWAXAgentServer" / "app.py"


def _sync():
    spec = importlib.util.spec_from_file_location("sync_he_personas", _SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _load():
    return json.loads(_SPEC.read_text(encoding="utf-8"))


def test_정본_키와_칸():
    spec = _load()
    keys = [p["key"] for p in spec["personas"]]
    assert len(keys) == len(set(keys)), "키가 겹친다"
    for p in spec["personas"]:
        m = re.fullmatch(r"he-([a-z]+)-([a-z0-9]+)", p["key"])
        assert m, f"{p['key']}: he-<묶음>-<앱> 형식이어야 조직도가 묶음으로 접는다"
        assert m.group(1) in spec["groups"], f"{p['key']}: 묶음 {m.group(1)} 이 groups 에 없다"
        for fld in ("name", "summary", "mission"):
            assert p[fld].strip(), f"{p['key']}: {fld} 가 비었다"
        for fld in ("can", "workflow", "concepts", "pitfalls", "samples"):
            assert p[fld], f"{p['key']}: {fld} 가 비었다"
        assert p["apps"], f"{p['key']}: 모는 앱이 없다"
        assert not set(p["writes"]) & set(p["confirm"]), f"{p['key']}: writes·confirm 겹침"


def test_한국어_문장은_콜론으로_끝나지_않는다():
    for p in _load()["personas"]:
        for fld in ("mission", "summary"):
            assert not p[fld].rstrip().endswith(":"), f"{p['key']}.{fld}"
        for fld in ("can", "workflow", "concepts", "pitfalls"):
            for s in p[fld]:
                assert not s.rstrip().endswith(":"), f"{p['key']}.{fld}: {s}"


def test_조직도_묶음_라벨이_정본과_같다():
    """라벨 정본은 orgTaxonomy.json 하나다 — 프론트가 import 하고, 포털이 /internal/org-taxonomy
    로 내보내 MCP 게이트웨이(클로드 조직도)도 같은 표를 쓴다. 어긋나면 조직도에 코드가 뜬다."""
    tax = json.loads((_CATALOG.parent / "orgTaxonomy.json").read_text(encoding="utf-8"))
    assert tax["he_group_label"] == _load()["groups"]


FAKE_MAP = {
    "map": {
        "predict_sed": "heax-thermal_shock_mcp",
        "get_dataset_summary": "heax-thermal_shock_mcp",
        "parse_raw_rows": "heax-thermal_shock_mcp",
        "predict_sed_batch": "heax-thermal_shock_mcp",
        "get_model_info": "heax-thermal_shock_mcp",
        "add_training_data": "heax-thermal_shock_mcp",
        "remove_training_data": "heax-thermal_shock_mcp",
        "train_model": "heax-thermal_shock_mcp",
        "activate_model": "heax-thermal_shock_mcp",
        "arp_search": "arp",
        "arp_get": "arp",
        # ARP 운영자가 정본에 적은 도구(docs/request-1030 HP-53) — 조회 둘은 10-29 QA 가 적은 이름(선택 칸 — 있을 때만 잇는다),
        # 올리기 넷은 10-30 cae00 /tools-map
        "search_data": "arp",
        "compare_items": "arp",
        "ai_score_submit": "arp",
        "arp_simflow_import": "arp",
        "arp_tarantula_import": "arp",
        **dict.fromkeys(("make_battery_press_report", "make_injection_compare_report", "make_injection_graph", "make_injection_single_report",
                         "make_injection_video", "make_integrated_report", "make_report"), "arp"),
    },
    "areas": {"predict_sed": "calc", "arp_search": "knowledge"},
    "area_meta": [
        {"area": "calc", "label": "해석 계산·예측"},
        {"area": "knowledge", "label": "사내 지식 검색"},
    ],
    "apps": [
        {"app": "heax-thermal_shock_mcp", "label": "Thermal Shock"},
        {"app": "arp", "label": "AI Ready Portal"},
    ],
}


def _one(key):
    spec = _load()
    return {**spec, "personas": [p for p in spec["personas"] if p["key"] == key]}


def test_조립한_프롬프트는_지식카드_안내를_끄고_앱을_묶는다():
    rows, skipped, errors = _sync().plan(_one("he-calc-thermalshock"), FAKE_MAP)
    assert not errors and not skipped
    (r,) = rows
    assert r["system_prompt"].startswith("<!-- no-tool-guide -->"), (
        "없으면 AIDataHub 가 agent_search 안내를 덧붙인다"
    )
    assert r["response_config"] == {
        "persona_kind": "mcp_operator",
        "mcp_apps": ["heax-thermal_shock_mcp"],
        "key_tools": _one("he-calc-thermalshock")["personas"][0]["key_tools"],
        "managed_by": "HWAXPortal/infra/personas/he-team.json",
    }
    assert "HE팀" in r["common_tags"] and "해석 계산·물성" in r["common_tags"]
    assert "## 답하는 법" in r["system_prompt"]


def test_게이트웨이에_없는_앱은_건너뛰고_없는_도구_이름은_멈춘다():
    sync = _sync()
    rows, skipped, errors = sync.plan(_one("he-cad-odbhub"), FAKE_MAP)
    assert rows == [] and skipped and not errors
    bad = _one("he-calc-thermalshock")
    bad["personas"][0] = {**bad["personas"][0], "key_tools": ["predict_sedd"]}
    _rows, _skipped, errors = sync.plan(bad, FAKE_MAP)
    assert errors and "predict_sedd" in errors[0], (
        "오타 난 도구 이름을 그대로 올리면 모델이 없는 도구를 부른다"
    )


def test_사전_지식이_얇은_앱은_도구_지도를_싣는다():
    rows, _s, errors = _sync().plan(_one("he-data-arp"), FAKE_MAP)
    assert not errors
    assert "## 도구 지도" in rows[0]["system_prompt"]
    assert "arp_search" in rows[0]["system_prompt"] and "arp_get" in rows[0]["system_prompt"]


def test_프롬프트_상한이_에이전트서버와_같다():
    if not _AGENT.exists():
        pytest.skip(f"형제 리포 없음: {_AGENT}")
    m = re.search(r"^PERSONA_ROLE_MAX\s*=\s*(\d+)", _AGENT.read_text(encoding="utf-8"), re.M)
    assert m, "app.py 에서 PERSONA_ROLE_MAX 를 못 찾았다"
    assert int(m.group(1)) == _sync().PROMPT_MAX, (
        "동기화가 허락한 길이를 에이전트서버가 자르면 역할 뒤쪽이 사라진다"
    )


# ── 다른 앱과 이름이 겹치는 도구 — 접두 이름으로 적는다 ───────────────────────────────────────────
# 게이트웨이는 붙어 있는 두 백엔드가 같은 도구 이름을 내놓으면 **양쪽 다** `<백엔드 키에서 하이픈을 뺀 것>_<이름>` 으로
# 노출한다(HWAXMcpGateway `_aggregate`). 동기화 스크립트는 정본의 이름을 그 노출 이름(/tools-map)과 대조하고, 에이전트
# 서버도 key_tools 를 같은 표에서 찾아 묶는다 — 겹치는 도구를 맨 이름으로 적으면 묶이지 않고 모델은 없는 도구를 부른다.
# 접두 이름으로 적는 이유는 '이 박스가 그렇게 내놓아서' 가 아니다 — 그 이름이 **언제나 부를 수 있는 별칭**이라서다. 노출 이름은
# 겹치는 상대가 붙어 있느냐로 뒤집히지만(ste 가 없는 박스는 list_jobs 를 맨 이름으로 낸다) 별칭은 어느 박스에서나 받는다.
# ste 가 게이트웨이에 붙으면서 list_jobs·submit_job·prepare_upload 가 맨 이름으로 안 나오게 됐는데 정본 세 곳이 맨 이름으로
# 남아, 동기화 미리보기가 '이 앱에 없는 도구' 로 멈췄다(2026-10-07). ste 는 페르소나가 없어 정본에서는 겹침이 안 보인다 —
# 그래서 그쪽 이름을 여기 적어 둔다(dev 게이트웨이 /tools-map 실측). ste 가 도구를 더 내놓으면 이 목록에 더한다.
_STE_NATIVE = frozenset({"list_jobs", "submit_job", "prepare_upload", "cancel_job"})
# cae00 에서 접두 이름으로만 있는 것 — 그 박스 미리보기가 '이 앱에 없는 도구' 로 exit 2 였다(10-27, docs/request-1027 HP-19).
# cae00 /tools-map 에는 heaxkooremapper_mcp_get_job · aidatahub_list_tags · reportarchive_get_guide · reportarchive_restore_version
# 으로만 있다(겹치는 상대 앱은 그 미리보기에 없다). dev 는 겹치는 상대가 없어 맨 이름으로 낸다 — 정본만 보면 겹침이 안 보인다.
_CAE00_PREFIXED = frozenset({"get_job", "list_tags", "get_guide", "restore_version"})
_TOOL_FIELDS = ("key_tools", "writes", "confirm")


def _native(name: str, apps: list[str]) -> str:
    """노출 이름 → 그 앱이 원래 내놓는 이름. 접두(앱 키에서 하이픈을 뺀 것 + '_')가 붙어 있으면 뗀다."""
    for app in apps:
        prefix = app.replace("-", "") + "_"
        if name.startswith(prefix):
            return name[len(prefix):]
    return name


def test_다른_앱과_이름이_겹치는_도구는_접두_이름으로_적는다():
    personas = _load()["personas"]
    assert len({tuple(p["apps"]) for p in personas}) == len(personas), "앱 묶음을 같이 쓰는 페르소나가 생겼다 — 아래 판정을 다시 본다"
    owners: dict[str, set[str]] = {}
    for p in personas:
        # 부품 앱(native_prefix)은 원래 이름이 앱 이름으로 시작해 겹칠 수 없다 — 접두를 떼고 세면 packageforge_upload_instructions 가 겹친 것이 된다
        pre = [] if p.get("native_prefix") else p["apps"]
        for fld in _TOOL_FIELDS:
            for name in p[fld]:
                owners.setdefault(_native(name, pre), set()).add(p["key"])
    # 겹치는 이름 = 두 페르소나(= 서로 다른 앱)가 같이 적은 이름 + ste 가 내놓는 이름
    shared = {n for n, who in owners.items() if len(who) > 1} | _STE_NATIVE | _CAE00_PREFIXED
    bare = [f"{p['key']}.{fld}: {name}" for p in personas for fld in _TOOL_FIELDS for name in p[fld]
            if name in shared and _native(name, p["apps"]) == name]
    assert not bare, ("다른 앱과 겹치는 도구를 맨 이름으로 적었다 — 게이트웨이는 `<앱 키에서 하이픈 뺀 것>_<이름>` 으로 내놓는다"
                      f"(예: heaxstep_forge_list_jobs). {bare}")
    # 그 세 자리 — 게이트웨이가 언제나 받는 별칭이다(ste 가 붙은 박스에서는 노출 이름이기도 하다 — /tools-map 으로 확인)
    by_key = {p["key"]: p for p in personas}
    assert "heaxstep_forge_list_jobs" in by_key["he-cad-stepforge"]["key_tools"]
    assert "smarttwinmcp_submit_job" in by_key["he-sim-smarttwin"]["writes"]
    assert "reportarchive_prepare_upload" in by_key["he-doc-reportarchive"]["writes"]


def test_맨_이름으로_적으면_동기화가_멈춘다():
    """이 방향은 느슨하게 하지 않는다 — 접두로 노출된 도구를 맨 이름으로 적으면 그 이름은 정말 없는 도구라 멈추는 것이 맞다.
    ste 가 붙은 게이트웨이의 표를 흉내 내 정본의 접두 이름은 통과하고 맨 이름으로 되돌린 사본은 걸리는지 본다."""
    sync = _sync()
    one = _one("he-doc-reportarchive")
    persona = one["personas"][0]
    names = {n for fld in _TOOL_FIELDS for n in persona[fld]}
    tmap = {"map": {**dict.fromkeys(names, "reportarchive"), "ste_prepare_upload": "ste"}, "areas": {}, "area_meta": [],
            "apps": [{"app": "reportarchive", "label": "리포트 아카이브"}, {"app": "ste", "label": "ste"}]}
    _rows, skipped, errors = sync.plan(one, tmap)
    assert not errors and not skipped, (errors, skipped)
    back = {**one, "personas": [{**persona, "writes": [n.replace("reportarchive_prepare_upload", "prepare_upload")
                                                       for n in persona["writes"]]}]}
    _rows, _skipped, errors = sync.plan(back, tmap)
    assert errors and "prepare_upload" in errors[0] and "writes" in errors[0]


def test_접두_이름은_겹치는_앱이_빠진_게이트웨이에서도_통과한다():
    """노출 이름은 **붙어 있는 다른 백엔드**에 따라 뒤집힌다 — 게이트웨이는 지금 붙은 백엔드끼리 이름이 겹칠 때만 접두를 붙인다.
    ste 가 없는 박스(또는 ste 가 한동안 안 닿은 dev)는 list_jobs·submit_job·prepare_upload 를 맨 이름으로 내놓고,
    smart-twin-mcp 가 없는 박스(cae00 기본)는 job_status 를 맨 이름으로 내놓는다. 정본의 접두 이름을 노출 이름과만 대조하면
    그 박스에서 동기화가 '이 앱에 없는 도구' 로 통째로 멈춘다(한 명이 걸리면 아무도 안 올라간다) — 어느 정본도 두 박스를
    같이 통과하지 못했다. 접두 이름은 게이트웨이가 **언제나** 받는 호출 전용 별칭이라 그 표에서도 맞는 이름이다."""
    sync = _sync()
    for key in ("he-doc-reportarchive", "he-cad-stepforge", "he-sim-smarttwin"):
        one = _one(key)
        persona = one["personas"][0]
        names = {n for fld in _TOOL_FIELDS for n in persona[fld]}
        assert any(_native(n, persona["apps"]) != n for n in names), f"{key}: 접두 이름이 없다 — 이 시험이 아무것도 안 본다"
        # 겹치는 상대가 하나도 안 붙은 게이트웨이 — 이 앱의 도구가 전부 원래 이름으로 나온다
        app = persona["apps"][0]
        tmap = {"map": dict.fromkeys({_native(n, persona["apps"]) for n in names}, app), "areas": {}, "area_meta": [],
                "apps": [{"app": a, "label": a} for a in persona["apps"]]}
        tmap["map"].update({f"{a}-ping": a for a in persona["apps"][1:]})      # 둘째 앱도 붙어는 있다(없으면 건너뛴다)
        rows, skipped, errors = sync.plan(one, tmap)
        assert not errors and not skipped, (key, errors, skipped)
        assert rows[0]["response_config"]["key_tools"] == persona["key_tools"], "올리는 값은 정본 그대로다 — 박스마다 바뀌면 AIDataHub 사본이 출렁인다"


# cae00 게이트웨이(10-15 실측) — simflow 가 같은 이름을 내놓아 reportarchive 의 upload_from_url·upload_file 은 접두 이름으로만 나오고,
# 웹 리서치 브로커는 공급자(WEB_PROVIDER)가 없어 search_web 을 등록하지 않았다(도구 7개).
_CAE00_SHARED = {"upload_from_url": "simflow", "upload_file": "simflow", "prepare_upload": "ste",
                 "list_reports": "heax-kooremapper_mcp"}


def _cae00_map(persona: dict, extra: set[str], drop: set[str]) -> dict:
    app = persona["apps"][0]
    names = ({_native(n, persona["apps"]) for fld in _TOOL_FIELDS for n in persona[fld]} | extra) - drop
    tmap = {"map": {}, "areas": {}, "area_meta": [], "apps": [{"app": app, "label": app}]}
    for n in names:
        if n in _CAE00_SHARED:   # 겹치면 게이트웨이가 양쪽 다 접두 이름으로 낸다
            tmap["map"][f"{app.replace('-', '')}_{n}"] = app
            other = _CAE00_SHARED[n]
            tmap["map"][f"{other.replace('-', '')}_{n}"] = other
        else:
            tmap["map"][n] = app
    return tmap


def test_정본은_cae00_게이트웨이에서도_멈추지_않는다():
    """오류가 하나라도 있으면 동기화는 아무도 안 올린다 — cae00 에서 정본 두 줄 때문에 ODB 허브 운영자를 만들 수 없었다(K8-1)."""
    sync = _sync()
    ra = _one("he-doc-reportarchive")
    _rows, skipped, errors = sync.plan(ra, _cae00_map(ra["personas"][0], {"upload_file"}, set()))
    assert not errors and not skipped, errors
    web = _one("he-research-web")
    _rows, skipped, errors = sync.plan(web, _cae00_map(web["personas"][0], {"list_egress_log"}, {"search_web"}))
    assert not errors and not skipped, errors


def test_HP19_cae00_에서_접두로만_있는_이름도_멈추지_않는다():
    """정본에 접두 별칭을 적으면 cae00(접두로만 노출) · dev(맨 이름 노출) 둘 다 통과하고, 올리는 값이 박스마다 같다(HP-19)."""
    sync = _sync()
    for key in ("he-sim-dynaforge", "he-data-aidatahub", "he-doc-reportarchive"):
        one = _one(key)
        p = one["personas"][0]
        app = p["apps"][0]
        names = {_native(n, p["apps"]) for fld in _TOOL_FIELDS for n in p[fld]}
        assert names & _CAE00_PREFIXED, key
        cae00 = {(f"{app.replace('-', '')}_{n}" if n in _CAE00_PREFIXED else n): app for n in names}
        dev = dict.fromkeys(names, app)
        rows = []
        for m in (cae00, dev):
            got, skipped, errors = sync.plan(one, {"map": m, "areas": {}, "area_meta": [], "apps": [{"app": app, "label": app}]})
            assert not errors and not skipped, (key, errors, skipped)
            rows.append(got[0]["response_config"]["key_tools"])
        assert rows[0] == rows[1] == p["key_tools"], key


def _cluster_tool(name: str) -> bool:
    """smart-twin-cluster(:5012, KooSlurmInstallAutomationRefactory dashboard/mcp_slurm)가 내는 도구 — slurm_* 와
    smarttwin_submit·smarttwin_scenario_options 다(dev 게이트웨이 감사 로그 backend=smart-twin-cluster). SmartTwinMCP(:5013)
    카탈로그에는 smarttwin_* 가 없다 — slurm_ 접두로만 나누면 cae00 에서 이 둘이 '이 앱에 없는 도구' 로 동기화를 멈춘다."""
    return name.startswith(("slurm_", "smarttwin_"))


def _smarttwin_maps() -> tuple[dict, dict]:
    """he-sim-smarttwin 이 적은 이름으로 만든 게이트웨이 둘 — smart-twin-mcp 만 붙은 박스(cae00)와 둘 다 붙은 박스(dev)."""
    p = _one("he-sim-smarttwin")["personas"][0]
    names = {n for src in [p, *(p.get("optional") or [])] for fld in _TOOL_FIELDS for n in src.get(fld) or []}
    mcp = {_native(n, ["smart-twin-mcp"]): "smart-twin-mcp" for n in names if not _cluster_tool(n)}
    cluster = {n: "smart-twin-cluster" for n in names if _cluster_tool(n)}
    base = {"areas": {}, "area_meta": [], "apps": [{"app": "smart-twin-mcp", "label": "시뮬레이션 실행(SmartTwin)"},
                                                   {"app": "smart-twin-cluster", "label": "시뮬레이션 클러스터"}]}
    return {**base, "map": mcp}, {**base, "map": {**mcp, **cluster}}


def test_선택_앱이_빠진_박스에서도_운영자를_만든다():
    """cae00 에는 smart-twin-cluster 가 없다 — 앱 둘을 다 필수로 적으면 SmartTwinMCP 가 붙어도 이 운영자는 늘 건너뛰어졌다(K8-2)."""
    sync = _sync()
    one = _one("he-sim-smarttwin")
    mcp_only, both = _smarttwin_maps()
    rows, skipped, errors = sync.plan(one, mcp_only)
    assert not errors and not skipped, (errors, skipped)
    notes: list[str] = []
    rows, skipped, errors = sync.plan(one, mcp_only, notes)
    assert not errors and not skipped and len(rows) == 1
    assert notes == ["he-sim-smarttwin: smart-twin-cluster 없이 만든다(선택 앱)"], "빼고 만든 것을 건너뜀으로 세거나 말없이 넘기면 안 된다"
    r = rows[0]
    assert r["response_config"]["mcp_apps"] == ["smart-twin-mcp"], "없는 앱을 묶으면 챗이 '연결 안 됨' 경고를 낸다"
    # 없는 앱의 도구를 프롬프트가 대면 모델이 그 도구를 부른다
    for name in ("slurm_", "smarttwin_submit", "smarttwin_scenario_options"):
        assert name not in r["system_prompt"], name
    assert not any(_cluster_tool(t) for t in r["response_config"]["key_tools"])


def test_선택_앱이_붙은_박스에서는_지금과_같게_만든다():
    sync = _sync()
    one = _one("he-sim-smarttwin")
    p = one["personas"][0]
    assert p["apps"] == ["smart-twin-mcp"] and [o["app"] for o in p.get("optional") or [] if not o.get("needs_tool")] == ["smart-twin-cluster"], (
        "클러스터는 선택 앱이다 — 필수 apps 에 두면 붙지 않은 박스에서 운영자 전체가 건너뛰어진다")
    _mcp_only, both = _smarttwin_maps()
    notes: list[str] = []
    rows, skipped, errors = sync.plan(one, both, notes)
    assert not errors and not skipped and notes == [], (errors, skipped, notes)
    assert one == _one("he-sim-smarttwin"), "plan() 이 정본을 제자리에서 고쳤다 — 두 번 부르면 선택 앱 칸이 두 번 붙는다"
    rc = rows[0]["response_config"]
    assert rc["mcp_apps"] == ["smart-twin-mcp", "smart-twin-cluster"]
    # 둘 다 붙은 박스(dev)는 옮기기 전과 같은 도구를 입구로 묶는다(선택 앱 몫이 뒤로 가 순서만 바뀐다)
    assert sorted(rc["key_tools"]) == sorted(["smarttwin_scenario_options", "smarttwin_submit", "list_recent_jobs",
                                              "smarttwinmcp_job_status", "get_job_details", "job_diagnose",
                                              "slurm_list_jobs", "slurm_job_results", "slurm_job_log"])
    assert "slurm_job_control" in rows[0]["system_prompt"], "선택 앱의 confirm 도 상태를 바꾸는 도구 줄에 실린다"
    # 선택 앱 몫의 이름도 붙은 박스에서는 대조한다 — 오타를 그대로 올리면 모델이 없는 도구를 부른다
    bad = json.loads(json.dumps(one))
    bad["personas"][0]["optional"][0]["key_tools"].append("slurm_job_logg")
    _rows, _skipped, errors = sync.plan(bad, both)
    assert errors and "slurm_job_logg" in errors[0]


def test_미리보기가_선택_앱을_빼고_만든_운영자를_알린다(monkeypatch, capsys):
    sync = _sync()
    mcp_only, _both = _smarttwin_maps()

    def fake_http(method, url, body=None):
        if url.endswith("/tools-map"):
            return 200, mcp_only
        if url.endswith("/api/agents"):
            return 200, []
        return 404, "not found"      # 아직 없는 운영자 — 미리보기는 + 줄만 찍고 쓰지 않는다

    monkeypatch.setattr(sync, "_http", fake_http)
    monkeypatch.setattr(sync.sys, "argv", ["sync-he-personas.py"])
    assert sync.main() == 0
    out = capsys.readouterr().out
    assert "· 일부 he-sim-smarttwin: smart-twin-cluster 없이 만든다(선택 앱)" in out
    assert "+ he-sim-smarttwin 새로 만든다" in out and "건너뜀 he-sim-smarttwin" not in out


def test_본문의_올리기_도구도_부를_수_있는_이름으로_적는다():
    """맨 이름 upload_from_url·upload_file 은 simflow 가 붙은 박스에서 없는 도구다 — 본문이 그 이름을 대면 모델이 그대로 부른다."""
    p = _one("he-doc-reportarchive")["personas"][0]
    text = " ".join([p["mission"], *p["can"], *p["workflow"], *p["concepts"], *p["pitfalls"]])
    bare = re.findall(r"(?<![a-z_])upload_(?:from_url|file)\b", text)
    assert not bare, bare


# ── 심의 운영자 — 엔진이 바꾼 계약을 안내문이 따라간다 ─────────────────────────────────────────────
# 이 페르소나의 안내문은 모델이 심의 도구를 모는 법이다. 엔진(HWAXAgentServer)이 대기열을 넣고(상한에 걸리면 거절이 아니라
# status=queued) 남의 심의를 접지 못하게 한 뒤에도 안내문은 옛 계약을 말했다 — 그대로면 모델이 줄 선 심의를 실패로 읽고 같은
# 심의를 다시 시작하고(두 번 줄을 선다), 막히면 남의 심의를 접으라고 사용자에게 권한다(거절된다).
_DELIB_TOOLS = ("deliberate_jobs", "deliberate_start", "deliberate_status", "deliberate_result", "deliberate_transcript",
                "deliberate_continue", "deliberate_list", "deliberate_cancel",
                # 11-17 엔진 DL-01 · DL-02 · DL-04(docs/request-1117) — 묶음 시작 · 상태 · 멈춤, 참조 근거 미리 보기, 원천 대조
                "deliberate_batch_start", "deliberate_batch_status", "deliberate_batch_stop", "deliberate_resolve_evidence",
                "deliberate_verify",
                # 11-28 엔진 WD-09(docs/request-1125) — 엔진 보고서 꼴로 부른 사람 이름의 RA 보고서 저장(웹 챗은 확인 카드)
                "deliberate_save_report")
_DELIB_MAP = {"map": dict.fromkeys(_DELIB_TOOLS, "hwax-deliberation"), "areas": {}, "area_meta": [],
              "apps": [{"app": "hwax-deliberation", "label": "HWAX 심의"}]}
_ENGINE_MCP = _ROOT.parent / "HWAXAgentServer" / "mcp_server.py"
_ENGINE = _ROOT.parent / "HWAXAgentServer" / "deliberation.py"


def _delib_prompt() -> str:
    rows, skipped, errors = _sync().plan(_one("he-expert-deliberation"), _DELIB_MAP)
    assert not errors and not skipped, (errors, skipped)       # 길이 상한(PROMPT_MAX)을 넘겨도 여기서 걸린다
    return rows[0]["system_prompt"]


def test_심의_운영자는_줄_선_심의를_다시_시작하지_않는다():
    prompt = _delib_prompt()
    assert "queued" in prompt and "queue.position" in prompt, "줄을 섰다는 응답(status=queued)과 순번을 읽는 법이 없다"
    assert "다시 시작하지" in prompt, "줄 선 심의를 실패로 읽으면 같은 심의를 또 시작한다"
    if _ENGINE_MCP.exists():
        src = _ENGINE_MCP.read_text(encoding="utf-8")
        assert "queued" in src and "queue.position" in src, "엔진의 대기열 계약이 바뀌었다 — 이 안내문을 다시 맞춘다"


def test_발표자료_운영자는_도구를_직접_몰지_않고_발표자료로_단추를_안내한다():
    """보고서로 발표자료를 만들려는 요청은 늘 '발표자료로' 단추로 — 모델은 그 단추가 그 사람 화면에 보이는지 알 수 없다(2차 검토, WD-D71 —
    WD-D46 의 '보일 때만' 을 거둔다). 견본도 비싼 디자인 회의(report_ingest → meeting → scenario_build — 렌더에서 멈춘다)로 이끌지 않는다."""
    spec = _one("he-doc-webdesign")["personas"][0]
    (line,) = [w for w in spec["workflow"] if "발표자료로" in w]
    assert "직접 몰지 않는다" in line and "보일 때" not in line, "단추가 보이는지에 기대지 않는 늘 같은 규칙"
    assert all(t in line for t in ("report_ingest", "render_submit", "render_status"))
    assert "90초 발표 영상" not in " ".join(spec["samples"]), "견본이 회의 · 렌더 도구로 이끌지 않는다"
    assert "발표자료로" in spec["can"][0] and "발표자료로" in spec["mission"]


def test_심의_운영자는_남의_심의를_접으라고_권하지_않는다():
    """엔진은 신원이 다른 사람의 심의를 접지 못하게 한다. '막히면 필요 없는 것을 접으라' 는 옛 안내는 남의 심의를 가리킨다."""
    spec = _one("he-expert-deliberation")["personas"][0]
    said = " ".join(spec["pitfalls"] + spec["workflow"])
    assert "필요 없는 것을 사용자 확인 뒤 deliberate_cancel" not in said
    assert "내 심의" in said and "deliberate_cancel" in spec["confirm"]


def test_심의_운영자는_근거_상한을_숫자로_박아_두지_않는다():
    """안내문에 적어 둔 '최대 12' 는 엔진 값(지금 120, env 로 바뀐다)과 달랐다 — 숫자를 고쳐 적으면 같은 일이 또 난다.
    지금 값은 deliberate_jobs 의 limits 가 알려 준다."""
    spec = _one("he-expert-deliberation")["personas"][0]
    line = next(c for c in spec["concepts"] if c.startswith("evidence"))
    assert not re.search(r"최대\s*\d+", line), line
    assert "deliberate_jobs" in line and "limits" in line
    if _ENGINE_MCP.exists():
        assert '"limits"' in _ENGINE_MCP.read_text(encoding="utf-8"), "deliberate_jobs 가 limits 를 더는 내지 않는다 — 안내문을 다시 맞춘다"


def test_심의_운영자는_좌석_상한을_숫자로_박아_두지_않는다():
    """같은 낡음이 바로 아랫줄에 남아 있었다 — '직접 지정은 최대 20석'. 엔진의 좌석 상한은 이제 env 손잡이다(DELIB_MAX_SEATS,
    docs/delib-engine-feedback D-3). 22석으로 올린 박스에서 이 안내문은 20 이라 말하고 도구는 22 라 답해, 운영자 페르소나가
    21·22석 패널을 줄이거나 거절하게 이끈다. '2석 미만' 은 코드에 박힌 하한이라 그대로 둔다."""
    spec = _one("he-expert-deliberation")["personas"][0]
    line = next(c for c in spec["concepts"] if c.startswith("personas"))
    assert not re.search(r"최대\s*\d+\s*석", line), line
    assert "deliberate_jobs" in line and "limits.seats" in line
    assert "2석 미만" in line
    if _ENGINE_MCP.exists():
        assert '"seats": _engine.MAX_REQ_SEATS' in _ENGINE_MCP.read_text(encoding="utf-8"), (
            "deliberate_jobs 가 limits.seats 를 더는 엔진 상수에서 내지 않는다 — 안내문을 다시 맞춘다")



def test_클러스터의_제출_도구를_조회_전용이라_하지_않는다():
    """smart-twin-cluster 의 smarttwin_submit·slurm_submit_job 은 잡을 실제로 제출한다 — '그 앱 도구는 조회 전용' 이라 쓰면 모델이
    확인 없이 부른다. 허브 규칙(잡 제출은 무엇을 어디에 돌릴지 사용자가 확인한 뒤)을 그 두 도구에 적는다."""
    p = _one("he-sim-smarttwin")["personas"][0]
    cluster = next(o for o in p.get("optional") or [] if o["app"] == "smart-twin-cluster")
    text = " ".join(s for src in (p, cluster) for f in ("can", "workflow", "concepts", "pitfalls") for s in src.get(f) or [])
    assert "smart-twin-cluster 도구는 조회 전용" not in text
    line = next((s for s in cluster["concepts"] if "smarttwin_submit" in s and "slurm_submit_job" in s), None)
    assert line is not None and "확인한 뒤에만" in line, line


def test_DocForge_운영자는_RA_를_선택_앱으로_묶고_변환은_업로드로_안내한다():
    """정밀 변환은 포털 업로드가 맡기고(호스트 경로) · 사람 명의로 RA 에 넣는다 — 운영자는 그 길을 안내하고 진행 · 변환 보고서를 풀어 준다.
    만든 보고서를 읽는 RA 도구는 선택 앱(RA 가 없는 박스에서도 운영자는 생긴다). DocForge 가 게이트웨이에 없으면(draft) 건너뛴다."""
    sync = _sync()
    one = _one("he-doc-docforge")
    df = {"docforge_capabilities", "docforge_list_inputs", "docforge_convert", "docforge_status", "docforge_package", "docforge_read", "docforge_cancel"}
    ra = {"get_report_outline", "get_report", "search_reports"}
    base = {"areas": {}, "area_meta": [], "apps": [{"app": "heax-doc_forge", "label": "DocForge"},
                                                   {"app": "reportarchive", "label": "Report Archive"}]}
    rows, skipped, errors = sync.plan(one, {**base, "map": {**dict.fromkeys(df, "heax-doc_forge"), **dict.fromkeys(ra, "reportarchive")}})
    assert not errors and not skipped, errors
    (r,) = rows
    assert r["response_config"]["mcp_apps"] == ["heax-doc_forge", "reportarchive"]
    prompt = r["system_prompt"]
    assert "「Report Archive — 정밀 변환」" in prompt and "'모델 판독'" in prompt and len(prompt) <= sync.PROMPT_MAX
    writes = prompt.split("## 상태를 바꾸는 도구", 1)[1]
    assert "docforge_convert" in writes and "docforge_cancel" in writes.split("되돌리기 어렵다", 1)[1], "취소는 확인받고 부른다"
    assert "docforge_list_inputs" in prompt, "입력 상자의 파일은 목록 도구로 고른다(DocForge 0.3.1 HH-14)"
    _rows, _skipped, old = sync.plan(one, {**base, "map": dict.fromkeys(df - {"docforge_list_inputs"}, "heax-doc_forge")})
    assert old == ["he-doc-docforge: key_tools 에 이 앱에 없는 도구 — docforge_list_inputs"], \
        "0.3.0 게이트웨이에서는 동기화가 멈춘다 — 그래서 0.3.1 이 Drive 에 오른 뒤에 고쳤다(docs/request-1030 C-8)"
    notes: list[str] = []
    rows, skipped, errors = sync.plan(one, {**base, "map": dict.fromkeys(df, "heax-doc_forge")}, notes)
    assert not errors and not skipped and notes == ["he-doc-docforge: reportarchive 없이 만든다(선택 앱)"]
    assert "get_report_outline" not in rows[0]["system_prompt"], "없는 앱의 도구를 대면 모델이 그 도구를 부른다"
    rows, skipped, _errors = sync.plan(one, {**base, "map": dict.fromkeys(ra, "reportarchive")})
    assert rows == [] and skipped, "DocForge 가 게이트웨이에 실리기 전(draft)에는 만들지 않는다"


# ── 같은 앱 안의 켜고 끄는 기능 — needs_tool(10-28, docs/request-1027 HP-35 미리보기에서 드러났다) ──────────────────
# MX 백서는 위키가 꺼진 박스에서 wiki_* 를 내지 않고(MXWhitePaper MW-01), 서버 경로를 읽는 도구(import_file · upload_image ·
# extract_pptx_images)는 http 모드에서 아예 싣지 않는다(MW-02). 정본 필수 칸에 그 이름이 있으면 그 박스에서 동기화가 통째로 멈췄다.
def _mxwp_map(with_wiki: bool) -> dict:
    p = _one("he-doc-mxwhitepaper")["personas"][0]
    base = {n for fld in _TOOL_FIELDS for n in p[fld]}
    wiki = {n for o in p.get("optional") or [] for fld in _TOOL_FIELDS for n in o.get(fld) or []}
    names = base | (wiki if with_wiki else set())
    return {"map": dict.fromkeys(names, "mx-white-paper"), "areas": {}, "area_meta": [],
            "apps": [{"app": "mx-white-paper", "label": "MX 백서"}]}


def test_MX_백서_운영자는_위키가_켜진_박스에서_위키부터_묻는다():
    sync = _sync()
    one = _one("he-doc-mxwhitepaper")
    p = one["personas"][0]
    assert [o.get("needs_tool") for o in p.get("optional") or []] == ["wiki_ask"], "위키 몫은 needs_tool 로 묶는다"
    notes: list[str] = []
    rows, skipped, errors = sync.plan(one, _mxwp_map(True), notes)
    assert not errors and not skipped and notes == [], (errors, skipped, notes)
    (r,) = rows
    assert r["response_config"]["mcp_apps"] == ["mx-white-paper"], "같은 앱을 두 번 묶었다 — 도구 수 · 라벨이 두 번 센다"
    assert r["common_tags"].count("MX 백서") == 1
    assert {"wiki_ask", "wiki_read"} <= set(r["response_config"]["key_tools"]) and "wiki_fileback" in r["system_prompt"]
    assert f"도구 {len(_mxwp_map(True)['map'])}개" in r["system_prompt"], "도구 수를 두 번 셌다"


def test_MX_백서_운영자는_위키가_꺼진_박스에서도_멈추지_않고_위키를_대지_않는다():
    sync = _sync()
    one = _one("he-doc-mxwhitepaper")
    notes: list[str] = []
    rows, skipped, errors = sync.plan(one, _mxwp_map(False), notes)
    assert not errors and not skipped, (errors, skipped)
    assert notes == ["he-doc-mxwhitepaper: mx-white-paper 의 wiki_ask 없이 만든다(선택 앱)"]
    (r,) = rows
    assert "wiki_" not in r["system_prompt"] and not any(t.startswith("wiki_") for t in r["response_config"]["key_tools"])
    p = one["personas"][0]
    text = " ".join([*p["can"], *p["workflow"], *p["pitfalls"], *p["writes"], *p["key_tools"]])
    for gone in ("import_file", "upload_image,", "extract_pptx_images"):
        assert gone not in text and "upload_image" not in p["writes"], f"http 모드에서 실리지 않는 도구를 댄다 — {gone}"


# SP 0.4.72(11-03) 정본 허브의 바꾸는 도구 중 10-30 일곱 밖의 것 — 운영자 두 목록에 나눴다(사용자 결정 11-03 '규칙대로 전부', docs/sp-latest SL-2).
# confirm — 되돌릴 길이 없거나 · 사람이 판단하거나 · 일괄이거나 · 정의(스키마)를 바꾸거나 · 모두에게 미치는 설정. writes — 하나씩 잇기 · 고치기 · 저장 · 잡 시작.
_SP0472_CONFIRM = frozenset({
    "lineage_repin", "relation_proposal_decide", "relation_remove", "review_decide", "review_undo", "aliases_review",
    "alias_candidate_apply", "object_restore", "attachment_remove", "job_cancel", "jobs_purge", "bulk_edit", "bulk_edit_undo",
    "bundle_undo", "objects_import", "relations_import", "ontology_import", "ontology_delete", "ontology_retype",
    "ontology_rename_option", "ontology_promote", "ontology_restore", "platform_profile_update", "datasource_save", "config_delete",
    "metric_define", "slide_template_save"})
_SP0472_WRITES = frozenset({
    "relation_add", "relation_propose", "relation_update", "object_years", "object_watch", "view_save", "metric_home",
    "metric_alert_save", "metric_recompute", "insight_manage", "filestore_gc", "export_start", "attachment_upload_prepare",
    "slide_create", "slide_update"})
# 0.4.128(12-23)까지 더해진 쓰기 아홉(12-26 요청 — docs/request-1226 R26-5). 정의 · 객체를 통째로 옮기거나 이 설치의 모두에게 걸리는 것은 confirm 이다.
_SP04128_CONFIRM = frozenset({"ontology_rename", "ontology_move", "call_example_save", "data_rule_save", "object_action_run",
                              "document_write"})     # 12-28 — 운영 박스가 확인으로 둔 것을 정본으로(docs/request-1226 R26-12)
_SP04128_WRITES = frozenset({"ontology_propose", "metric_analysis_save", "auto_submit"})
_SP_CONFIRM, _SP_WRITES = _SP0472_CONFIRM | _SP04128_CONFIRM, _SP0472_WRITES | _SP04128_WRITES


def _onto_map(hubs: tuple[str, ...], *, sp0472: bool = True) -> dict:
    """cae00 꼴 — 허브 셋이 같은 도구 이름을 내놓아 게이트웨이가 모두 접두로 낸다(HWAXAgentServer _ONTO_CORE 의 노출 이름).
    sp0472 가 거짓이면 정본 허브가 10-30 판이다(쓰기는 일곱뿐 — 0.4.72 의 나머지 쓰기가 없다)."""
    core = {"rootdesigndatahub": ("object_resolve", "objects_resolve_many", "objects_list", "objects_summary", "object_get",
                                  "object_fields", "graph_neighbors", "search",
                                  # 쓰기 · 잡(10-30 cae00 /tools-map — docs/request-1030 HP-53)
                                  "object_create", "object_update", "objects_delete", "object_merge", "datasource_sync",
                                  "bundle_import", "job_apply",
                                  *(sorted(_SP_CONFIRM | _SP_WRITES) if sp0472 else ())),
            "failuretrace": ("object_resolve", "objects_list", "objects_summary", "graph_neighbors"),
            "caegroupdatahub": ("object_resolve", "objects_list", "objects_summary")}
    return {"map": {f"{h}_{t}": h for h in hubs for t in core[h]}, "areas": {}, "area_meta": [],
            "apps": [{"app": h, "label": h} for h in hubs]}


def test_HP20_코어_온톨로지_운영자는_정본_허브를_몰고_붙은_허브만_잇는다():
    """운영자 key_tools 가 먼저 묶이는 길을 코어 질문에 쓴다(docs/request-1027 HP-20). 이름은 허브끼리 겹쳐 접두로만 있다(HP-19 와 같은 까닭)."""
    sync = _sync()
    one = _one("he-data-coreontology")
    notes: list[str] = []
    (r,), skipped, errors = sync.plan(one, _onto_map(("rootdesigndatahub", "failuretrace", "caegroupdatahub")), notes)
    assert not errors and not skipped and not notes, (errors, skipped, notes)
    assert r["response_config"]["mcp_apps"] == ["rootdesigndatahub", "failuretrace", "caegroupdatahub"]
    assert r["response_config"]["key_tools"][:5] == ["rootdesigndatahub_object_resolve", "rootdesigndatahub_objects_list",
                                                    "rootdesigndatahub_objects_summary", "rootdesigndatahub_graph_neighbors",
                                                    "rootdesigndatahub_object_get"]
    assert len(r["response_config"]["key_tools"]) <= 12, "에이전트 서버가 12개까지만 싣는다(_persona_meta)"
    prompt = r["system_prompt"]
    assert len(prompt) <= sync.PROMPT_MAX and "candidates" in prompt and "조회하지 못했다" in prompt
    (r,), skipped, errors = sync.plan(one, _onto_map(("rootdesigndatahub",)), notes)
    assert not errors and r["response_config"]["mcp_apps"] == ["rootdesigndatahub"], "다른 허브가 없는 박스에서도 만든다"
    assert any("failuretrace" in n and "caegroupdatahub" in n for n in notes), notes
    _rows, skipped, errors = sync.plan(one, _onto_map(("failuretrace",)))
    assert not errors and skipped, "정본 허브가 없으면 건너뛴다(dev)"


# ── HP-53(docs/request-1030) — 운영자 정의의 writes · confirm 을 채운다 ─────────────────────────────────────────────
# 10-30 cae00 /tools-map 과 대조한 목록 밖 도구다. 잡 · 쓰기는 writes(요청했을 때만 부른다), 지우기 · 권한 · 되돌리기 어려운 것은
# confirm(무엇이 바뀌는지 말하고 확인 뒤). 지금은 프롬프트의 두 줄이 되고, 에이전트서버의 확인 관문(HA-29)이 들어가면 그 관문도 이 두
# 목록을 읽는다 — 빠지면 안내도 관문도 그 도구를 비켜 간다(DW-03 은 확인 없이 잡을 걸었다).
_ARP_MAKE = {"make_battery_press_report", "make_injection_compare_report", "make_injection_graph", "make_injection_single_report",
             "make_injection_video", "make_integrated_report", "make_report"}     # 12-27 — 운영 박스가 준 이름
_HP53 = {
    "he-cad-odbhub": ({"run_checklist", "run_analysis", "run_compare", "run_curvature", "create_modified_odb",
                       "import_modified_odb"}, set()),
    "he-data-arp": ({"ai_score_submit"} | _ARP_MAKE, {"arp_simflow_import", "arp_tarantula_import"}),     # 12-26 — 올리기 넷이 없어졌다
    "he-data-coreontology": ({"rootdesigndatahub_object_create", "rootdesigndatahub_object_update"},
                             {"rootdesigndatahub_objects_delete", "rootdesigndatahub_object_merge",
                              "rootdesigndatahub_datasource_sync", "rootdesigndatahub_bundle_import",
                              "rootdesigndatahub_job_apply"}),
    "he-expert-risk": ({"risk_start_job", "risk_create_project", "risk_create_diff"}, {"risk_job_action"}),
    # save_recipe 는 10-31 StepForge 세션의 분류(되돌리기 어려운 여덟)로 confirm 에 옮겼다 — 아래 HA-29 StepForge 시험
    "he-cad-stepforge": ({"run_recipe", "set_revision"}, {"set_admin", "save_recipe"}),
    "he-sim-dynaforge": ({"recipe_propose", "heaxkooremapper_mcp_recipe_run"}, {"recipe_register"}),
}


def test_HP53_잡_쓰기_도구가_writes_confirm_에_있다():
    by_key = {p["key"]: p for p in _load()["personas"]}
    for key, (writes, confirm) in _HP53.items():
        p = by_key[key]
        assert writes <= set(p["writes"]), (key, sorted(writes - set(p["writes"])))
        assert confirm <= set(p["confirm"]), (key, sorted(confirm - set(p["confirm"])))
    # recipe_run 은 smart-twin-mcp 와 이름이 겹친다(dev /tools-map 이 양쪽 다 접두로 낸다) — 맨 이름은 그 박스에서 없는 도구다
    assert "recipe_run" not in by_key["he-sim-dynaforge"]["writes"]
    # 코어 허브 도구는 허브 셋이 같은 이름을 낸다 — 정본 허브 접두로 적는다(key_tools 와 같은 까닭)
    assert not [n for fld in _TOOL_FIELDS for n in by_key["he-data-coreontology"][fld] if not n.startswith("rootdesigndatahub_")]
    # ODB 운영자는 둔다(10-31 OB-26 사용자 결정) — 입구 도구는 cae00 에서만 보이는 이름이라 필수 칸은 비우고 선택 칸(needs_tool)에 둔다(아래 OB-26 시험)
    assert by_key["he-cad-odbhub"]["key_tools"] == [] and by_key["he-cad-odbhub"].get("todo")


def test_HP53_ARP_운영자는_낙하_높이를_cm_로_읽는다():
    """ARP 의 낙하 높이 칸에는 단위가 없어 챗이 152 를 mm 로 읽었다(DW-06 · OT-08). ARP 가 단위를 싣기(AR-9) 전까지 함정 줄로 메운다."""
    one = _one("he-data-arp")
    p = one["personas"][0]
    line = next((s for s in p["pitfalls"] if s.startswith("낙하 높이 칸은 단위가 없다 — 시험 조건은 cm")), None)
    assert line is not None, p["pitfalls"]
    rows, skipped, errors = _sync().plan(one, FAKE_MAP)
    assert not errors and not skipped, (errors, skipped)
    assert rows[0]["response_config"]["key_tools"] == ["arp_search_data", "arp_compare_items"], "조회 도구가 있는 박스에서는 입구 도구로 잇는다"
    prompt = rows[0]["system_prompt"]
    assert line in prompt
    assert "arp_upload" not in prompt and not any("arp_upload" in x for x in [*p["can"], *p["writes"], *p["confirm"]]), \
        "없어진 올리기 도구 — 이름 하나가 남으면 그 운영자가 올라가지 않는다(12-26, docs/request-1226)"
    state = prompt.split("## 상태를 바꾸는 도구", 1)[1]
    assert "ai_score_submit" in state.split("되돌리기 어렵다", 1)[0], "점수 내기는 요청했을 때만"
    assert "arp_simflow_import" in state.split("되돌리기 어렵다", 1)[1], "가져오기는 공유 저장소로 들어간다 — 확인 뒤"


def test_HP53_ARP_조회_도구_이름이_다른_박스에서도_동기화가_멈추지_않는다():
    """조회 둘(search_data · compare_items)은 10-29 QA 가 적은 이름이라 cae00 /tools-map 으로 맞춰 보지 못했다. 필수 칸(key_tools)에 두면
    이름 하나만 틀려도 그 박스 동기화가 운영자 전부를 멈춘다(context-notes C-8 과 같은 까닭) — 그 도구가 있을 때만 잇고 없으면 '· 일부' 로."""
    sync = _sync()
    one = _one("he-data-arp")
    up = {"ai_score_submit", "arp_simflow_import", "arp_tarantula_import"} | _ARP_MAKE
    both = ["arp_search_data", "arp_compare_items"]
    for reads, want in (({"search_data", "compare_items"}, both),
                        ({"arp_search_data", "arp_compare_items"}, both),   # 앱이 접두를 붙여 낸다
                        ({"arp_search", "arp_compare"}, [])):               # 이름이 다르다
        notes: list[str] = []
        tm = {"map": dict.fromkeys(up | reads, "arp"), "areas": {}, "area_meta": [], "apps": [{"app": "arp", "label": "ARP"}]}
        rows, skipped, errors = sync.plan(one, tm, notes)
        assert not errors and not skipped and len(rows) == 1, (reads, errors, skipped)
        assert rows[0]["response_config"]["key_tools"] == want, reads
        assert rows[0]["response_config"]["mcp_apps"] == ["arp"], "같은 앱을 두 번 싣지 않는다(도구 수 · 라벨이 두 번 센다)"
        assert notes == ([] if want else ["he-data-arp: arp 의 search_data, arp 의 compare_items 없이 만든다(선택 앱)"]), notes


def test_HP53_채운_이름은_cae00_꼴_게이트웨이에서_멈추지_않는다():
    """dev 에는 odb-hub · arp · 코어 허브가 없다. 오류가 하나라도 있으면 cae00 동기화는 아무도 안 올린다 — 정본 이름이 cae00 꼴 표에서
    통과하는지 본다. 접두로 적은 운영자(ARP · 코어)는 원래 이름으로 낸 표와 접두로 낸 표(겹치는 상대가 붙은 박스) 둘 다 통과해야 한다."""
    sync = _sync()
    for key in ("he-cad-odbhub", "he-data-arp", "he-data-coreontology"):
        one = _one(key)
        p = one["personas"][0]
        app = p["apps"][0]
        pre = app.replace("-", "") + "_"
        names = {n for fld in _TOOL_FIELDS for n in p[fld]}
        maps = [{_native(n, p["apps"]): app for n in names}]
        if all(n.startswith(pre) for n in names):
            maps.append({pre + _native(n, p["apps"]): app for n in names})
        for m in maps:
            rows, skipped, errors = sync.plan(one, {"map": m, "areas": {}, "area_meta": [], "apps": [{"app": app, "label": app}]})
            assert not errors and not skipped and len(rows) == 1, (key, errors, skipped)
            assert len(rows[0]["system_prompt"]) <= sync.PROMPT_MAX


# ── OB-26(10-31 사용자 결정 — ODB 허브 운영자를 둔다) ────────────────────────────────────────────────────────────────────────
# 입구 도구 이름은 cae00 에서만 볼 수 있다(dev 게이트웨이에 odb-hub 가 없다). 필수 칸(key_tools)의 이름 하나가 그 박스 게이트웨이에 없으면 동기화가
# 운영자 전부를 멈추므로(K8-1 · C-8 과 같은 까닭) 선택 칸(needs_tool)에 하나씩 둔다 — 있을 때만 잇고 없으면 '· 일부' 로 알린다. 이름은 접두 별칭
# (odbhub_<이름>)이다. needs_tool 은 맨 이름 노출과 접두 노출을 둘 다 받으므로, 맨 이름을 적으면 접두로만 나온 박스(다른 앱과 겹치는 박스 —
# list_jobs 는 cae00 에서 이미 odbhub_list_jobs 다, 10-29 QA OT-11)에서 '이 앱에 없는 도구' 로 멈춘다.
def _odb_map(reads: tuple[str, ...], *, prefixed: bool = False) -> dict:
    p = _one("he-cad-odbhub")["personas"][0]
    names = set(p["writes"]) | {f"odbhub_{n}" if prefixed else n for n in reads}
    return {"map": dict.fromkeys(names, "odb-hub"), "areas": {}, "area_meta": [],
            "apps": [{"app": "odb-hub", "label": "ECAD Automation Hub"}]}


def test_OB26_ODB_운영자는_입구_도구를_게이트웨이에_있을_때만_잇는다():
    sync = _sync()
    one = _one("he-cad-odbhub")
    opt = one["personas"][0].get("optional") or []
    needs = tuple(o.get("needs_tool") for o in opt)
    assert {o["app"] for o in opt} == {"odb-hub"} and all(needs), "같은 앱 안의 도구 — needs_tool 로 하나씩 묶는다(이름 하나가 틀려도 나머지는 잇는다)"
    assert "get_task" in needs, "DW-02(10-30) — run_checklist 를 건 뒤 get_task 로 끝을 본다"
    assert [o["key_tools"] for o in opt] == [[f"odbhub_{n}"] for n in needs], "입구 도구는 접두 별칭으로 적는다"
    assert not any(o.get(f) for o in opt for f in ("writes", "confirm")), "쓰기 · 확인 목록은 필수 칸 그대로다(HP-53)"
    every = [f"odbhub_{n}" for n in needs]
    for reads, prefixed, want in ((needs, False, every),                   # cae00 꼴 — 맨 이름으로 나온다
                                  (needs, True, every),                    # 다른 앱과 겹쳐 접두로만 나온다
                                  (("get_task",), False, ["odbhub_get_task"]),
                                  ((), False, [])):                        # 이름이 다 다르다 — 그래도 운영자는 만든다
        notes: list[str] = []
        rows, skipped, errors = sync.plan(one, _odb_map(reads, prefixed=prefixed), notes)
        assert not errors and not skipped and len(rows) == 1, (reads, prefixed, errors, skipped)
        rc = rows[0]["response_config"]
        assert rc["key_tools"] == want and rc["mcp_apps"] == ["odb-hub"], (reads, prefixed, rc)
        gone = [f"odb-hub 의 {n}" for n in needs if n not in reads]
        assert notes == ([f"he-cad-odbhub: {', '.join(gone)} 없이 만든다(선택 앱)"] if gone else []), notes
    # 맨 이름으로 적은 사본은 접두로만 나온 박스에서 멈춘다 — 그래서 별칭이다
    bare = json.loads(json.dumps(one))
    for o in bare["personas"][0]["optional"]:
        o["key_tools"] = [o["needs_tool"]]
    _rows, _skipped, errors = sync.plan(bare, _odb_map(needs, prefixed=True))
    assert errors and "key_tools" in errors[0], errors


def _write_map(persona_key: str, extra_write: set[str], read_ok: set[str], exposed: dict[str, str] | None = None) -> dict:
    """그 운영자가 적은 이름(원래 이름으로 낸 꼴) + 더한 도구 — write 칸에는 정본의 writes · confirm 과 extra_write 를 싣는다."""
    p = _one(persona_key)["personas"][0]
    app = p["apps"][0]
    names = {_native(n, p["apps"]) for fld in _TOOL_FIELDS for n in p[fld]} | extra_write | read_ok
    m = {**dict.fromkeys(names, app), **(exposed or {})}
    listed = {_native(n, p["apps"]) for n in [*p["writes"], *p["confirm"]]} | extra_write | read_ok
    return {"map": m, "areas": {}, "area_meta": [], "apps": [{"app": app, "label": app}],
            "write": sorted(n for n in m if _native(n, p["apps"]) in listed), "routine_read": sorted(read_ok)}


def test_HP53_미리보기는_목록_밖_쓰기_도구를_알리고_막지_않는다():
    sync = _sync()
    one = _one("he-calc-thermalshock")
    warns: list[str] = []
    # recompute_cache — 쓰기 꼴인데 두 목록 어디에도 없다 · get_record_view — 이름은 쓰기 꼴(record)이지만 읽기로 확인된 것
    rows, skipped, errors = sync.plan(one, _write_map("he-calc-thermalshock", {"recompute_cache"}, {"get_record_view"}), None, warns)
    assert rows and not errors and not skipped, "알리기만 한다 — 오류로 세면 동기화가 통째로 멈춘다"
    assert warns == ["목록 밖 쓰기 he-calc-thermalshock: 1개 — recompute_cache(writes · confirm 어디에도 없다 — 맞는 쪽에 넣는다)"], warns
    # 다 적혀 있으면 조용하다 · warns 를 안 주면(옛 호출) 지금과 같다
    warns = []
    sync.plan(one, _write_map("he-calc-thermalshock", set(), set()), None, warns)
    assert warns == []
    assert sync.plan(one, _write_map("he-calc-thermalshock", {"recompute_cache"}, set()))[2] == []


def test_HP53_목록_밖_쓰기는_접두_별칭으로_적은_이름도_적힌_것으로_센다():
    """정본은 겹치는 도구를 접두 별칭(heaxkooremapper_mcp_recipe_run)으로 적는다 — 겹치는 상대가 없는 박스는 맨 이름(recipe_run)으로 낸다.
    노출 이름과만 견주면 적어 둔 도구를 '목록 밖' 이라 거짓으로 알린다."""
    sync = _sync()
    one = _one("he-sim-dynaforge")
    warns: list[str] = []
    rows, _s, errors = sync.plan(one, _write_map("he-sim-dynaforge", set(), set()), None, warns)
    assert rows and not errors and warns == [], warns
    # 겹치는 박스(smart-twin-mcp 가 붙은 dev) — 양쪽 다 접두로 낸다
    tm = _write_map("he-sim-dynaforge", set(), set())
    tm["map"].pop("recipe_run")
    tm["map"]["heaxkooremapper_mcp_recipe_run"] = "heax-kooremapper_mcp"
    tm["write"] = sorted({*tm["write"], "heaxkooremapper_mcp_recipe_run"} - {"recipe_run"})
    warns = []
    rows, _s, errors = sync.plan(one, tm, None, warns)
    assert rows and not errors and warns == [], warns


def test_HP53_write_칸이_없는_옛_게이트웨이면_건너뛰었다고_한_줄_남긴다():
    sync = _sync()
    tm = _write_map("he-calc-thermalshock", {"recompute_cache"}, set())
    del tm["write"]
    warns: list[str] = []
    rows, _s, errors = sync.plan(_one("he-calc-thermalshock"), tm, None, warns)
    assert rows and not errors
    assert warns == ["목록 밖 쓰기 점검 건너뜀 — 이 게이트웨이 /tools-map 에 write 칸이 없다(옛 판)"], warns


def test_HP53_목록_밖_쓰기는_붙은_선택_앱의_도구까지_본다():
    """선택 앱(smart-twin-cluster)이 붙은 박스에서는 그 앱 도구도 이 운영자가 부른다 — 기본 앱만 보면 클러스터 쪽 쓰기를 놓친다."""
    _mcp_only, both = _smarttwin_maps()
    tm = {**both, "map": {**both["map"], "slurm_drain_node": "smart-twin-cluster"}, "write": ["slurm_drain_node"], "routine_read": []}
    warns: list[str] = []
    rows, skipped, errors = _sync().plan(_one("he-sim-smarttwin"), tm, None, warns)
    assert rows and not errors and not skipped, (errors, skipped)
    assert warns == ["목록 밖 쓰기 he-sim-smarttwin: 1개 — slurm_drain_node(writes · confirm 어디에도 없다 — 맞는 쪽에 넣는다)"], warns


def test_HP53_목록_밖_쓰기가_많으면_앞_여덟만_적고_나머지는_수로_말한다():
    sync = _sync()
    extra = {f"recompute_cache_{i:02d}" for i in range(11)}
    warns: list[str] = []
    sync.plan(_one("he-calc-thermalshock"), _write_map("he-calc-thermalshock", extra, set()), None, warns)
    n = sync.LOOSE_SHOW
    assert n < len(extra)
    shown = ", ".join(sorted(extra)[:n])
    assert warns == [f"목록 밖 쓰기 he-calc-thermalshock: 11개 — {shown} 외 {11 - n}개(writes · confirm 어디에도 없다 — 맞는 쪽에 넣는다)"], warns


# ── SP 0.4.72 정본 허브의 쓰기(11-03 사용자 결정 — 규칙대로 전부, docs/sp-latest SL-2 · SL-3) ─────────────────────────────────────
# 10-30 은 쓰기 일곱만 적고 나머지(relation_* · bulk_edit …)는 cae00 미리보기를 보고 사람이 정하기로 남겼다(docs/request-1030 C-15 ④). 0.4.72 의
# 바꾸는 도구 마흔둘을 도구마다 needs_tool 로 붙인다 — 필수 칸에 두면 허브가 옛 판인 박스에서 '이 앱에 없는 도구' 로 동기화가 통째로 멈춘다.
# 확인 관문(에이전트서버 _confirm_lists)은 needs_tool 과 상관없이 선택 칸의 목록을 늘 읽는다.
def _state_lists(prompt: str) -> tuple[list[str], list[str]]:
    """운영자 프롬프트의 '## 상태를 바꾸는 도구' 두 줄 → (요청했을 때만, 되돌리기 어렵다)의 이름 목록."""
    sec = prompt.split("## 상태를 바꾸는 도구\n", 1)[1].split("\n\n", 1)[0].splitlines()
    pick = lambda head: next((ln.rsplit(" — ", 1)[1].rstrip(".").split(", ") for ln in sec if ln.startswith(head)), [])  # noqa: E731
    return pick("- 사용자가 그 작업을 요청했을 때만"), pick("- 되돌리기 어렵다")


def test_SP0472_허브_쓰기는_도구마다_있을_때만_붙는_칸이다():
    p = _one("he-data-coreontology")["personas"][0]
    mine = [o for o in p["optional"] if o["app"] == "rootdesigndatahub"]
    by_tool = {o["needs_tool"]: o for o in mine}
    assert len(by_tool) == len(mine) == 51, "도구 하나에 칸 하나 — 칸에 여럿을 묶으면 needs_tool 은 있는데 다른 이름이 없는 판에서 멈춘다"
    assert set(by_tool) == _SP_CONFIRM | _SP_WRITES and not _SP_CONFIRM & _SP_WRITES
    for t, o in by_tool.items():
        fld = "confirm" if t in _SP_CONFIRM else "writes"
        assert {k: v for k, v in o.items() if k not in ("app", "needs_tool")} == {fld: [f"rootdesigndatahub_{t}"]}, t
    names = {n for src in [p, *p["optional"]] for fld in _TOOL_FIELDS for n in src.get(fld) or []}
    assert not [n for n in names if n.endswith("extension_call")], "확장 부르기는 읽기(GET)에도 쓴다 — 넣으면 확장 조회마다 카드가 선다"
    gate = _sync()._gate_names(p)
    assert (_SP_CONFIRM | _SP_WRITES) <= set(gate), "관문은 접두를 뗀 꼴로도 건다 — 형제 허브(failuretrace_ …)의 같은 도구까지"


def test_SP0472_허브가_옛_판이면_빼고_만들고_새_판이면_두_줄에_나눠_싣는다():
    sync = _sync()
    one = _one("he-data-coreontology")
    hubs = ("rootdesigndatahub", "failuretrace", "caegroupdatahub")
    gone = [f"rootdesigndatahub 의 {o['needs_tool']}" for o in one["personas"][0]["optional"] if o["app"] == "rootdesigndatahub"]
    notes: list[str] = []
    (r,), skipped, errors = sync.plan(one, _onto_map(hubs, sp0472=False), notes)
    assert not errors and not skipped, "10-30 판 허브 — 없는 도구는 빼고 만든다(동기화가 멈추지 않는다)"
    n = sync.LOOSE_SHOW
    assert notes == [f"he-data-coreontology: {', '.join(gone[:n])} 외 {len(gone) - n}개 없이 만든다(선택 앱)"], notes
    ask, sure = _state_lists(r["system_prompt"])
    assert ask == ["rootdesigndatahub_object_create", "rootdesigndatahub_object_update"] and len(sure) == 5, (ask, sure)
    notes = []
    (r,), skipped, errors = sync.plan(one, _onto_map(hubs), notes)
    assert not errors and not skipped and not notes, (errors, skipped, notes)
    ask, sure = _state_lists(r["system_prompt"])
    assert set(ask) == {f"rootdesigndatahub_{t}" for t in _SP_WRITES | {"object_create", "object_update"}}, ask
    assert "rootdesigndatahub_lineage_repin" in sure and set(sure) >= {f"rootdesigndatahub_{t}" for t in _SP_CONFIRM}, sure
    assert len(r["system_prompt"]) <= sync.PROMPT_MAX
    # 판 사이(제안은 있고 다시 고정은 없다) — 있는 것만 붙는다
    tm = _onto_map(hubs, sp0472=False)
    tm["map"]["rootdesigndatahub_relation_propose"] = "rootdesigndatahub"
    (r,), _s, errors = sync.plan(one, tm)
    ask, sure = _state_lists(r["system_prompt"])
    assert not errors and "rootdesigndatahub_relation_propose" in ask and "rootdesigndatahub_lineage_repin" not in sure


def test_SP0472_목록_밖_쓰기는_관문과_같은_셈으로_형제_허브를_거짓_알리지_않는다():
    """관문은 정본 허브 접두로 적은 이름의 꼬리로 형제 허브의 같은 도구(failuretrace_bundle_import)도 건다. 미리보기가 노출 이름 · 접두 별칭만
    견주면 그것을 '목록 밖' 으로 알렸다(0.4.72 허브 셋이면 99개 중 70개가 거짓 — update-all §7 의 ✗ 줄이 늘 섰다)."""
    sync = _sync()
    one = _one("he-data-coreontology")
    hubs = ("rootdesigndatahub", "failuretrace", "caegroupdatahub")
    sp = sorted({"object_create", "object_update", "objects_delete", "object_merge", "bundle_import", "job_apply"}
                | _SP_CONFIRM | _SP_WRITES)
    tm = _onto_map(hubs)
    tm["map"].update({f"{h}_{t}": h for h in hubs for t in sp})
    tm.update(write=sorted(f"{h}_{t}" for h in hubs for t in sp), routine_read=[])
    warns: list[str] = []
    rows, _s, errors = sync.plan(one, tm, None, warns)
    assert rows and not errors and warns == [], warns
    # 어느 목록의 꼬리도 아닌 쓰기는 형제 허브 것이어도 알린다
    tm["map"]["failuretrace_recompute_cache"] = "failuretrace"
    tm["write"] = [*tm["write"], "failuretrace_recompute_cache"]
    warns = []
    sync.plan(one, tm, None, warns)
    assert warns == ["목록 밖 쓰기 he-data-coreontology: 1개 — failuretrace_recompute_cache(writes · confirm 어디에도 없다 — 맞는 쪽에 넣는다)"], warns


# ── 미리보기 · 반영 본체(main) — 게이트웨이와 AIDataHub 를 흉내 낸다 ─────────────────────────────────────────────
class _FakeHub:
    """게이트웨이 /tools-map + AIDataHub /api/agents. save_status 가 5xx 이면 AD-21 꼴 — 저장(saves)은 하고 응답만 500 이다.
    row_status 를 주면 한 명씩 읽기(GET /api/agents/<key>)가 그 코드로 실패한다."""

    def __init__(self, tmap: dict, rows: dict | None = None, save_status: int = 200, saves: bool = True, list_status: int = 200,
                 row_status: int | None = None):
        self.tmap, self.rows = tmap, {k: dict(v) for k, v in (rows or {}).items()}
        self.save_status, self.saves, self.list_status, self.row_status = save_status, saves, list_status, row_status
        self.calls: list[tuple[str, str]] = []

    def __call__(self, method, url, body=None):
        path = url.split("/api/", 1)[1] if "/api/" in url else url.rsplit("/", 1)[1]
        self.calls.append((method, path))
        if path == "tools-map":
            return 200, self.tmap
        if path == "agents":
            if method == "POST":
                if self.saves:
                    self.rows[body["agent_type"]] = dict(body)
                return self.save_status, ("Internal Server Error" if self.save_status >= 300 else dict(body))
            return (self.list_status, list(self.rows.values())) if self.list_status == 200 else (self.list_status, "boom")
        key = path.split("/", 1)[1]
        if method == "PATCH":
            if self.saves:
                self.rows[key] = {**self.rows[key], **body}
            return self.save_status, ("Internal Server Error" if self.save_status >= 300 else self.rows[key])
        if self.row_status is not None:
            return self.row_status, "boom"
        return (200, dict(self.rows[key])) if key in self.rows else (404, "not found")


def _run_main(monkeypatch, capsys, hub: _FakeHub, *args: str) -> tuple[int, str, str]:
    sync = _sync()
    monkeypatch.setattr(sync, "_http", hub)
    monkeypatch.setattr(sync.sys, "argv", ["sync-he-personas.py", *args])
    rc = sync.main()
    cap = capsys.readouterr()
    return rc, cap.out, cap.err


def _op_row(key: str, apps: list[str]) -> dict:
    return {"agent_type": key, "name": key, "response_config": {"persona_kind": "mcp_operator", "mcp_apps": apps}}


def test_HP51_미리보기가_앱이_이_게이트웨이에_없는_운영자를_알린다(monkeypatch, capsys):
    """이 박스 AIDataHub 의 운영자(dev 덤프로 들어온 것)가 모는 앱이 이 게이트웨이에 없으면 조직도에서는 고를 수 있는데 챗을 보낸 뒤에야 주의가
    떴다(DW-12). 정본이 아니라 올라가 있는 행의 mcp_apps 를 본다 — 에이전트서버가 그 주의를 낼 때 보는 값이다."""
    mcp_only, _both = _smarttwin_maps()
    rows = {"he-sim-smarttwin": _op_row("he-sim-smarttwin", ["smart-twin-mcp", "smart-twin-cluster"]),   # dev 판 — 선택 앱까지
            "he-doc-reportarchive": _op_row("he-doc-reportarchive", ["reportarchive"]),
            "he-calc-old": _op_row("he-calc-old", ["smart-twin-mcp"]),                                     # 앱이 다 있다
            "he-calc-legacy": _op_row("he-calc-legacy", ["ghost-app"]),                                    # 정본에 없는 운영자
            "pcb-warpage": {"agent_type": "pcb-warpage", "name": "x", "response_config": {}}}               # 운영자가 아니다
    rc, out, err = _run_main(monkeypatch, capsys, _FakeHub(mcp_only, rows))
    assert rc == 0, err
    assert "  ! 운영자 앱이 이 게이트웨이에 없다 — he-doc-reportarchive: reportarchive · 챗에서 고르면 그 앱 도구 없이 답한다" in out, out
    assert ("  ! 운영자 앱이 이 게이트웨이에 없다 — he-sim-smarttwin: smart-twin-cluster · smart-twin-mcp 도구로만 답한다") in out, out
    # 사람이 만들었거나 정본에서 빠진 운영자도 조직도에서 고를 수 있다 — 정본 키만 보면 놓친다
    assert "  ! 운영자 앱이 이 게이트웨이에 없다 — he-calc-legacy: ghost-app · 챗에서 고르면 그 앱 도구 없이 답한다" in out, out
    gone = [ln for ln in out.splitlines() if ln.startswith("  ! ")]
    assert len(gone) == 3, gone
    assert "  ~ he-sim-smarttwin 고친다" in out, "어긋남(+ · ~)은 그대로 따로 찍는다 — --apply 하면 없는 선택 앱이 빠진다"


def test_HP51_AIDataHub_목록을_못_읽으면_건너뛰었다고_말한다(monkeypatch, capsys):
    mcp_only, _both = _smarttwin_maps()
    rc, out, _err = _run_main(monkeypatch, capsys, _FakeHub(mcp_only, list_status=500))
    assert rc == 0
    assert "  · AIDataHub 전문가 목록을 못 읽었다(500) — 정본에 없는 he-* · 운영자 앱 점검을 건너뛴다" in out, out


def _name_error_map() -> dict:
    """smart-twin-mcp 만 붙은 박스에서 he-sim-smarttwin 의 key_tools 하나(list_recent_jobs)가 없다 — 정본 이름 오류(계획 오류)."""
    mcp_only, _both = _smarttwin_maps()
    return {**mcp_only, "map": {k: v for k, v in mcp_only["map"].items() if k != "list_recent_jobs"}}


def test_HP51_정본_이름_오류가_있어도_운영자_앱_줄은_찍는다(monkeypatch, capsys):
    """이름 하나가 이 게이트웨이에 없으면 그 운영자를 올리지 않는다(rc 3). '!' 는 계획과 상관이 없다 — 같이 사라지면 update-all 에는 '미리보기를 못
    했다' 만 남고, 그 박스에서 운영자 앱이 없다는 것을 알 길이 다시 없어진다(종전 동작)."""
    rows = {"he-doc-reportarchive": _op_row("he-doc-reportarchive", ["reportarchive"])}
    rc, out, err = _run_main(monkeypatch, capsys, _FakeHub(_name_error_map(), rows))
    assert rc == 3 and "✗ he-sim-smarttwin: key_tools 에 이 앱에 없는 도구 — list_recent_jobs" in err, (out, err)
    assert "  ! 운영자 앱이 이 게이트웨이에 없다 — he-doc-reportarchive: reportarchive · 챗에서 고르면 그 앱 도구 없이 답한다" in out, out
    # --show 는 프롬프트 하나를 찍는 손 명령이다 — 알림을 섞지 않는다
    rc, out, _err = _run_main(monkeypatch, capsys, _FakeHub(_name_error_map(), rows), "--show", "he-sim-smarttwin")
    assert rc == 2 and "  ! " not in out, out


def test_R26_이름이_틀린_운영자만_빼고_나머지는_올린다(monkeypatch, capsys):
    """운영 박스에서 ARP 가 올리기 도구 넷을 없앤 뒤 StepForge · DynaForge · ODB 운영자의 갱신까지 모두 막혔다(12-26, docs/request-1226)."""
    p = _one("he-calc-thermalshock")["personas"][0]
    app = p["apps"][0]
    tm = _name_error_map()
    tm = {**tm, "map": {**tm["map"], **{_native(n, p["apps"]): app for fld in _TOOL_FIELDS for n in p[fld]}}}
    hub = _FakeHub(tm, {})
    rc, out, err = _run_main(monkeypatch, capsys, hub, "--apply")
    assert rc == 3 and [c for c in hub.calls if c[0] in ("POST", "PATCH")] == [("POST", "agents")], (out, err, hub.calls)
    assert "  + he-calc-thermalshock 새로 만든다" in out and "he-sim-smarttwin 새로" not in out, out
    assert "반영 — 새로 1 · 고침 0 · 그대로 0" in out and "정의가 틀려 뺌 1" in out, out
    assert "✗ he-sim-smarttwin: key_tools 에 이 앱에 없는 도구 — list_recent_jobs" in err and "✗ 위 운영자는 올리지 않는다" in err, err


def test_R26_열충격_새_쓰기는_도구가_있을_때만_붙는다():
    sync, one = _sync(), _one("he-calc-thermalshock")
    p = one["personas"][0]
    new = {"auto_submit": "writes", "set_human_inputs": "confirm"}      # 사람 값은 앱 설명이 「사람의 확인을 받고 부른다」 고 적었다
    assert {o["needs_tool"]: next(f for f in ("writes", "confirm") if o.get(f)) for o in p["optional"]} == new
    tm, warns = _write_map("he-calc-thermalshock", set(new), set()), []
    (r,), skipped, errors = sync.plan(one, tm, None, warns)
    ask, sure = _state_lists(r["system_prompt"])
    assert not errors and not skipped and warns == [] and "heaxthermal_shock_mcp_auto_submit" in ask and "set_human_inputs" in sure, (errors, warns)
    for t in new:
        tm["map"].pop(t)
    (r,), skipped, errors = sync.plan(one, tm)
    assert not errors and not skipped and "auto_submit" not in r["system_prompt"], "옛 판 앱이어도 운영자는 만든다"


def test_R26_RA_새_쓰기는_두_운영자가_같은_쪽에_둔다():
    """DocForge 운영자는 RA 가 붙은 박스에서 RA 도구도 든다 — 한쪽에만 적으면 그 박스에서 다른 쪽이 「목록 밖 쓰기」 로 선다(12-26 — 각 9개)."""
    def side(key):
        p = _one(key)["personas"][0]
        return {_native(n, ["reportarchive"]): f for src in [p, *(p.get("optional") or [])] for f in ("writes", "confirm") for n in src.get(f) or []}
    ra, doc = side("he-doc-reportarchive"), side("he-doc-docforge")
    new = {**dict.fromkeys(("save_knowledge_skill", "start_knowledge_trial", "request_knowledge_skill_approval", "create_knowledge_link",
                            "run_knowledge_link"), "writes"),
           **dict.fromkeys(("update_knowledge_link", "save_knowledge_mapping", "request_knowledge_link_approval", "pause_knowledge_link",
                            "apply_alert_action", "assign_departments", "set_memberships", "edit_org_chart"), "confirm")}
    assert all(ra.get(t) == doc.get(t) == f for t, f in new.items()), {t: (ra.get(t), doc.get(t)) for t in new}
    assert {t: f for t, f in doc.items() if t in ra} == ra, "RA 운영자의 쓰기는 DocForge 운영자도 같은 쪽에 든다"


def test_HP51_행_조회가_실패해_멈춰도_운영자_앱_줄은_찍는다(monkeypatch, capsys):
    mcp_only, _both = _smarttwin_maps()
    rows = {"he-doc-reportarchive": _op_row("he-doc-reportarchive", ["reportarchive"])}
    rc, out, err = _run_main(monkeypatch, capsys, _FakeHub(mcp_only, rows, row_status=500))
    assert rc == 1 and "✗ he-sim-smarttwin 조회 실패 500" in err, (out, err)
    assert "  ! 운영자 앱이 이 게이트웨이에 없다 — he-doc-reportarchive: reportarchive" in out, out
    assert "미리보기(--apply 로 반영)" not in out, "멈춘 실행은 요약 줄을 찍지 않는다(종전과 같다)"


def test_HP51_HP53_check_는_알림_줄만_찍고_행마다_묻지_않는다(monkeypatch, capsys):
    """update-all §6 이 실행마다 부른다. 정본 이름 오류가 있어도 알림 줄은 다 찍고 0 으로 끝난다(점검은 했다 — 이름 오류 · 어긋남은 미리보기
    몫이다). 행마다 조회하지 않고 + · ~ 도 찍지 않는다."""
    tm = _name_error_map()
    tm = {**tm, "map": {**tm["map"], "purge_results": "smart-twin-mcp"}, "write": ["purge_results"], "routine_read": []}
    hub = _FakeHub(tm, {"he-doc-reportarchive": _op_row("he-doc-reportarchive", ["reportarchive"])})
    rc, out, err = _run_main(monkeypatch, capsys, hub, "--check")
    assert rc == 0 and err == "", (out, err)
    assert "  ! 운영자 앱이 이 게이트웨이에 없다 — he-doc-reportarchive: reportarchive" in out, out
    assert "  · 목록 밖 쓰기 he-sim-smarttwin: 1개 — purge_results(writes · confirm 어디에도 없다 — 맞는 쪽에 넣는다)" in out, out
    assert not [c for c in hub.calls if c[1].startswith("agents/")], hub.calls
    assert not [ln for ln in out.splitlines() if ln.startswith(("  + ", "  ~ "))], out


# ── AD-21(AIDataHub) — 저장은 됐는데 500 이면 다시 읽어 확인하고 이어 간다 ──────────────────────────────────────────
def test_AD21_만들기가_500_이어도_저장됐으면_이어_간다(monkeypatch, capsys):
    mcp_only, _both = _smarttwin_maps()
    hub = _FakeHub(mcp_only, save_status=500)
    rc, out, err = _run_main(monkeypatch, capsys, hub, "--apply")
    assert rc == 0, err
    assert "  ⚠ he-sim-smarttwin 생성 응답이 500 였지만 다시 읽으니 저장됐다 — 이어 간다(AIDataHub AD-21)" in out, out
    assert "반영 — 새로 1" in out
    assert hub.calls.count(("GET", "agents/he-sim-smarttwin")) == 2, "저장 뒤 다시 읽어 봐야 안다"


def test_AD21_고치기가_500_이어도_저장됐으면_이어_간다(monkeypatch, capsys):
    mcp_only, _both = _smarttwin_maps()
    old = {**_op_row("he-sim-smarttwin", ["smart-twin-mcp"]), "description": "옛 설명", "common_tags": [], "sample_queries": [],
           "system_prompt": "옛 역할"}
    rc, out, err = _run_main(monkeypatch, capsys, _FakeHub(mcp_only, {"he-sim-smarttwin": old}, save_status=500), "--apply")
    assert rc == 0, err
    assert "  ⚠ he-sim-smarttwin 수정 응답이 500 였지만 다시 읽으니 저장됐다 — 이어 간다(AIDataHub AD-21)" in out, out
    assert "반영 — 새로 0 · 고침 1" in out


def test_AD21_저장되지_않았으면_멈춘다(monkeypatch, capsys):
    mcp_only, _both = _smarttwin_maps()
    rc, out, err = _run_main(monkeypatch, capsys, _FakeHub(mcp_only, save_status=500, saves=False), "--apply")
    assert rc == 1 and "✗ he-sim-smarttwin 생성 실패 500" in err, (out, err)
    old = {**_op_row("he-sim-smarttwin", ["smart-twin-mcp"]), "description": "옛 설명"}
    rc, out, err = _run_main(monkeypatch, capsys, _FakeHub(mcp_only, {"he-sim-smarttwin": old}, save_status=500, saves=False), "--apply")
    assert rc == 1 and "✗ he-sim-smarttwin 수정 실패 500" in err, (out, err)
    assert "다시 읽으니 저장됐다" not in out


def test_AD21_거절은_다시_읽지_않고_멈춘다(monkeypatch, capsys):
    """4xx 는 저장 전에 거절한 것이다 — 다시 읽어 '저장됐다' 로 넘기면 안 된다."""
    mcp_only, _both = _smarttwin_maps()
    hub = _FakeHub(mcp_only, save_status=422)
    rc, _out, err = _run_main(monkeypatch, capsys, hub, "--apply")
    assert rc == 1 and "✗ he-sim-smarttwin 생성 실패 422" in err, err
    assert hub.calls.count(("GET", "agents/he-sim-smarttwin")) == 1


def test_AD21_다시_읽은_행이_보낸_칸과_모두_같고_200_일_때만_저장된_것으로_본다(monkeypatch):
    """칸 하나만 같아도 '저장됐다' 로 넘기면 반쯤 쓴 행 · 옛 행을 맞다고 하고 다음 운영자로 간다."""
    sync = _sync()
    want = {"name": "새 이름", "system_prompt": "새 역할", "response_config": {"persona_kind": "mcp_operator", "mcp_apps": ["a"]}}
    calls: list[str] = []

    def reads(st, cur):
        def fake(method, url, body=None):
            calls.append(method)
            return st, cur
        monkeypatch.setattr(sync, "_http", fake)

    reads(200, {**want, "id": 7})
    assert sync._saved_anyway(500, "he-x", want) is True
    reads(200, {**want, "system_prompt": "옛 역할"})
    assert sync._saved_anyway(500, "he-x", want) is False, "한 칸이라도 다르면 저장되지 않은 것이다"
    reads(202, dict(want))
    assert sync._saved_anyway(503, "he-x", want) is False, "다시 읽기도 200 이어야 한다"
    reads(404, "not found")
    assert sync._saved_anyway(500, "he-x", want) is False
    calls.clear()
    reads(200, dict(want))
    assert sync._saved_anyway(422, "he-x", want) is False and calls == [], "4xx 는 거절이다 — 다시 읽지 않는다"


# ── update-all §6 — HE팀 운영자 점검(HP-51 · HP-53)을 실행마다 ─────────────────────────────────────────────────────
# §3 의 미리보기(HP-35)는 새 덤프를 병합한 실행에만 돌고 갱신 전 게이트웨이를 본다 — 덤프가 그대로인 실행(대부분)은 '!' 를 못 봤고,
# '목록 밖 쓰기' 는 어느 실행에도 올라오지 않았다. 블록은 원문을 떼어 ok · bad 를 셸 함수로 갈아 돌린다(스크립트는 대역).
_UA = (_ROOT / "infra" / "scripts" / "update-all.sh").read_text(encoding="utf-8")
_GONE = "  ! 운영자 앱이 이 게이트웨이에 없다 — he-sim-smarttwin: smart-twin-mcp · 챗에서 고르면 그 앱 도구 없이 답한다\n"
_LOOSE = ("  · 목록 밖 쓰기 he-sim-dynaforge: 2개 — remove_task_alias, unlink_report_revision"
          "(writes · confirm 어디에도 없다 — 맞는 쪽에 넣는다)\n")


def _s6_block() -> str:
    i = _UA.index("# ── HE팀 운영자 점검 — 실행마다")
    return _UA[i:_UA.index("\nfi\n", i) + 4]


def _s6(tmp_path, out: str, rc: int = 0, tm_ok: int = 1) -> str:
    repo = tmp_path / "repo"
    (repo / "infra" / "scripts").mkdir(parents=True)
    (repo / "infra" / "scripts" / "sync-he-personas.py").write_text(
        "import sys, pathlib\n"
        f"pathlib.Path({str(tmp_path / 'called')!r}).write_text(' '.join(sys.argv[1:]))\n"
        f"sys.stdout.write({out!r})\nsys.exit({rc})\n", encoding="utf-8")
    (tmp_path / "ledger").write_text("")
    script = "\n".join(["set -uo pipefail",                       # update-all 과 같은 셸 설정
                        f'. "{_ROOT}/infra/scripts/lib/skip-ledger.sh"',   # update-all 이 소싱하는 ○ 장부(끝 요약)
                        'ok() { echo "OK:$*"; }', 'bad() { echo "BAD:$*"; }',
                        f"SELF_REPO='{repo}'", f"TM_OK={tm_ok}", _s6_block(), "echo END"])
    p = subprocess.run(["bash", "-c", script], capture_output=True, text=True, timeout=60,
                       env={"PATH": os.environ["PATH"], "HOME": str(tmp_path), "HWAX_SKIP_LEDGER": str(tmp_path / "ledger")})
    assert p.returncode == 0 and p.stdout.endswith("END\n"), p.stdout + p.stderr
    return p.stdout[:-len("END\n")]


def test_update_all_6_은_운영자_점검을_check_로_부르고_경고로_올린다(tmp_path):
    out = _s6(tmp_path, "  · 건너뜀 he-data-arp: 이 게이트웨이에 앱이 없다(arp)\n" + _GONE + _LOOSE)
    assert (tmp_path / "called").read_text() == "--check", "쓰지 않는 알림 모드다(--apply 아님 · 행마다 조회 없음)"
    assert "BAD:HE팀 운영자 1명의 앱이 이 게이트웨이에 없다 — 조직도에서 고르면 그 앱 도구 없이 답한다" in out, out
    assert "    ! 운영자 앱이 이 게이트웨이에 없다 — he-sim-smarttwin: smart-twin-mcp" in out, out
    assert "BAD:HE팀 운영자 1명의 앱에 writes · confirm 어디에도 없는 쓰기 도구가 있다" in out, out
    assert "    · 목록 밖 쓰기 he-sim-dynaforge: 2개 — remove_task_alias" in out, out
    assert "OK:" not in out and "건너뜀 he-data-arp" not in out, out


def test_update_all_6_은_다_맞으면_초록_한_줄이다(tmp_path):
    out = _s6(tmp_path, "  · 건너뜀 he-data-arp: 이 게이트웨이에 앱이 없다(arp)\n  ? 정본에 없는 he-* 에이전트 1명 — he-old (지우지 않았다)\n")
    assert out == "OK:HE팀 운영자 — 모는 앱이 다 이 게이트웨이에 있고 목록 밖 쓰기 도구 · 읽기를 막는 목록이 없다\n", out


_PART = ("  · 일부 he-expert-risk: hwax-risk 의 risk_report_ra_material, hwax-risk 의 risk_report_ra_record 없이 만든다(선택 앱)\n"
         "  · 일부 he-doc-mxwp: mx-white-paper 의 wiki_search 없이 만든다(선택 앱)\n")


def test_update_all_6_은_선택_앱_없이_만든_운영자_줄을_옮기고_끝_요약에_한_줄로_남긴다(tmp_path):
    """cae00 11-24 넘김 1 — 받은 편지함이 「리스크 운영자 줄이 '· 일부 he-expert-risk: … 없이 만든다(선택 앱)' 로 넘어간다」 고 안내했는데 update-all 은
    그 줄을 옮기지 않아 로그에 없었다. 조직도에서 고를 수 있는 운영자가 그 칸 없이 도는 것이라 사람이 알아야 한다 — 막지는 않는다(초록 줄 그대로)."""
    out = _s6(tmp_path, "  · 건너뜀 he-data-arp: 이 게이트웨이에 앱이 없다(arp)\n" + _PART + "  ? 정본에 없는 he-* 에이전트 1명 — he-old (지우지 않았다)\n")
    assert out == ("OK:HE팀 운영자 — 모는 앱이 다 이 게이트웨이에 있고 목록 밖 쓰기 도구 · 읽기를 막는 목록이 없다\n" + _PART), out
    led = (tmp_path / "ledger").read_text()
    assert led.count("\n") == 1 and led.startswith("HE팀 운영자 선택 칸\t2명을 이 박스에 없는 선택 앱 · 도구 없이 만든다(he-expert-risk · he-doc-mxwp — §6 의 '· 일부' 줄)\t"), led
    assert "sync-he-personas.py --apply" in led, "켜는 법을 함께 남긴다(○ 장부 규칙)"


def test_update_all_6_은_선택_앱_줄이_없으면_장부에_적지_않는다(tmp_path):
    _s6(tmp_path, "  · 건너뜀 he-data-arp: 이 게이트웨이에 앱이 없다(arp)\n")
    assert (tmp_path / "ledger").read_text() == ""


def test_update_all_6_은_점검을_건너뛰었으면_초록이라_하지_않고_그_줄을_보인다(tmp_path):
    skipped = ("  · 목록 밖 쓰기 점검 건너뜀 — 이 게이트웨이 /tools-map 에 write 칸이 없다(옛 판)\n"
               "  · AIDataHub 전문가 목록을 못 읽었다(500) — 정본에 없는 he-* · 운영자 앱 점검을 건너뛴다\n")
    assert _s6(tmp_path, skipped) == skipped


def test_update_all_6_은_스크립트가_실패하면_못_했다고_말한다(tmp_path):
    out = _s6(tmp_path, "✗ 게이트웨이 /tools-map 을 못 읽었다(0) — http://127.0.0.1:9110\n", rc=2)
    assert out == "BAD:HE팀 운영자 점검을 하지 못했다(rc 2) — python3 infra/scripts/sync-he-personas.py --check 를 손으로 돌려 본다\n", out


def test_update_all_6_은_게이트웨이_지도를_못_읽었으면_부르지_않는다(tmp_path):
    assert _s6(tmp_path, _GONE, tm_ok=0) == "" and not (tmp_path / "called").exists()


def test_update_all_운영자_점검은_재기동_뒤_6_에서_올리고_3_은_어긋남만_본다():
    b = _s6_block()
    assert _UA.index('hr "5) 게이트웨이 config 정합') < _UA.index(b) < _UA.index('hr "6b) 등록 정합'), "재기동 · 재프로비저닝을 마친 게이트웨이로 본다"
    assert _UA.index("# ── 새 앱 점검 — 처음 본 앱을") < _UA.index(b) < _UA.index("SMOKE_PY="), "갱신한 지도를 읽은(TM_OK) 뒤 · 스모크 앞"
    s3 = _UA[_UA.index('hr "3) AIDataHub 데이터'):_UA.index('hr "2c) ste 코드 최신화')]
    assert 'sync-he-personas.py" 2>&1' in s3, "§3 은 merge 뒤 미리보기(HP-35)를 그대로 돈다"
    assert "'^  ! '" not in s3 and "목록 밖 쓰기" not in s3 and "읽기를 쓰기로" not in s3 and "· 일부" not in s3, \
        "§3 은 갱신 전 게이트웨이다 — 알림은 §6 한 곳에서만 올린다(두 번 찍지 않는다)"


# ── C-15(docs/request-1030 design-integration) — 확인 관문(HA-29)과 운영자 정의의 맞물림 ─────────────────────────────────────────
def test_C15_confirm_줄은_확인하는_길을_시스템_규칙에_맡긴다():
    """관문이 켜진 박스는 서버가 카드로 묻는다 — 운영자 글이 '먼저 말하고 확인을 받은 뒤' 를 박으면 사람에게 두 번 묻는다."""
    one = _one("he-expert-risk")
    rows, skipped, errors = _sync().plan(one, _write_map("he-expert-risk", set(), set()))
    assert rows and not errors and not skipped, (errors, skipped)
    state = rows[0]["system_prompt"].split("## 상태를 바꾸는 도구", 1)[1]
    assert "확인하는 길은 시스템 규칙을 따른다" in state and "risk_job_action" in state
    assert "먼저 말하고 확인을 받은 뒤 부른다" not in state
    # 이 글은 관문을 끈 박스 · MCP 직결(게이트웨이 use_experts 가 role_doc 으로 그대로 넘긴다)에도 간다 — 카드가 없는 곳의 갈래를 적고,
    # '확인을 받은 뒤에만 실행된다' 처럼 서버가 막아 준다고 약속하지 않는다(10-30 반대 검토)
    line = next(ln for ln in state.splitlines() if ln.startswith("- 되돌리기 어렵다"))
    assert "서버가 확인 카드를 띄운다는 규칙이 있으면 글로 따로 묻지 말고" in line, line
    assert "그런 규칙이 없으면 무엇이 바뀌는지 먼저 말해 사람의 확인을 받고 부른다" in line, line
    assert "실행된다" not in line, line


def test_C15_미리보기는_읽기로_확인된_도구를_쓰기_목록에_적으면_알린다():
    sync = _sync()
    one = _one("he-calc-thermalshock")
    p = one["personas"][0]
    listed = [*p["writes"], *p["confirm"]]
    assert listed, "시험 운영자는 쓰기 목록이 있어야 한다"
    victim = listed[0]
    tm = _write_map("he-calc-thermalshock", set(), set())
    tm["routine_read"] = sorted({*tm["routine_read"], _native(victim, p["apps"])})
    warns: list[str] = []
    rows, _s, errors = sync.plan(one, tm, None, warns)
    assert rows and not errors, "알리기만 한다"
    assert any(w.startswith("읽기를 쓰기로 he-calc-thermalshock: 1개 — ") and victim in w for w in warns), warns


def test_C15_거꾸로_점검은_관문처럼_다른_앱의_같은_꼬리_읽기_도구도_본다():
    """확인 관문은 모든 운영자의 목록을 모든 도구에 이름 그대로이거나 '_<이름>' 으로 끝나는 꼴로 건다(에이전트서버 _confirm_class — 접두 별칭은
    접두를 뗀 꼴도). 운영자 자기 앱의 도구만 보면 다른 앱의 같은 꼬리 읽기 도구가 카드에 걸리는 것을 놓친다(10-30 반대 검토)."""
    sync = _sync()
    one = _one("he-cad-stepforge")
    p = one["personas"][0]
    assert "set_admin" in p["confirm"] and "heaxstep_forge_cancel_job" in p["confirm"]
    tm = _write_map("he-cad-stepforge", set(), set())
    # ste_list_nodes — 같은 꼬리가 없는 읽기 도구는 걸리지 않는다
    tm["map"].update({"other_set_admin": "heax-other", "ste_cancel_job": "ste", "ste_list_nodes": "ste"})
    tm["apps"] = [*tm["apps"], {"app": "heax-other", "label": "다른 앱"}, {"app": "ste", "label": "ste"}]
    tm["routine_read"] = ["other_set_admin", "ste_cancel_job", "ste_list_nodes"]
    warns: list[str] = []
    rows, _s, errors = sync.plan(one, tm, None, warns)
    assert rows and not errors, errors
    assert warns == ["읽기를 쓰기로 he-cad-stepforge: 2개 — other_set_admin ← set_admin, ste_cancel_job ← heaxstep_forge_cancel_job"
                     "(게이트웨이가 읽기로 확인했다 — 확인 관문이 조회마다 카드를 세운다, 맞는지 본다)"], warns


_PART_APPS = {"he-cad-packageforge": "packageforge", "he-cad-interconnectforge": "interconnectforge", "he-cad-thermalforge": "thermalforge",
              "he-cad-magneticsforge": "magneticsforge", "he-cad-pcbforge": "pcbforge", "he-cad-batteryforge": "batteryforge",
              "he-sim-dropforge": "dropforge"}


def test_R267_부품_앱_일곱은_앱마다_운영자_하나이고_이름이_앱_이름으로_시작한다():
    """native_prefix 는 '적은 이름이 별칭이 아니라 원래 이름' 이라는 말이다 — 접두가 없는 이름이 섞이면 관문이 그 이름을 접두 없이 건다."""
    ps = {p["key"]: p for p in _load()["personas"]}
    for key, app in _PART_APPS.items():
        p = ps[key]
        assert p["apps"] == [app] and p["native_prefix"] is True, key
        named = [*p["key_tools"], *p["writes"], *p["confirm"], *(p.get("unlisted_writes") or {"tools": []})["tools"]]
        assert named and all(n.startswith(app + "_") for n in named), key
    assert {k for k, p in ps.items() if p.get("native_prefix")} == set(_PART_APPS), "다른 앱에 달면 접두 별칭으로 적은 이름의 맨 이름이 관문에서 빠진다"
    # 저장을 확정하는 도구는 늘 확인을 받는다
    for key in ("he-cad-packageforge", "he-cad-interconnectforge", "he-cad-thermalforge", "he-cad-magneticsforge", "he-cad-pcbforge"):
        assert f"{_PART_APPS[key]}_commit" in ps[key]["confirm"], key
    assert "dropforge_delete" in ps["he-sim-dropforge"]["confirm"]


def test_R267_부품_앱의_이름은_접두를_떼지_않아_남의_읽기_도구에_걸리지_않는다():
    """thermalforge_report 를 별칭으로 보고 접두를 떼면 꼬리 report 가 inspect_report 에 걸려, 형상 점검 결과를 볼 때마다 확인 카드가 섰다(12-26)."""
    sync = _sync()
    one = _one("he-cad-thermalforge")
    p = one["personas"][0]
    named = [n for fld in _TOOL_FIELDS for n in p[fld]]
    tm = {"map": {**dict.fromkeys(named, "thermalforge"), "inspect_report": "heax-step_forge", "carryover_report": "heax-step_forge"},
          "areas": {}, "area_meta": [], "apps": [{"app": "thermalforge", "label": "ThermalForge"}],
          "write": [*p["writes"], *p["confirm"], "thermalforge_preview"], "routine_read": ["inspect_report", "carryover_report"]}
    warns: list[str] = []
    rows, _s, errors = sync.plan(one, tm, None, warns)
    assert rows and not errors and [w for w in warns if not w.startswith("○ ")] == [], (errors, warns)
    assert "report" not in sync._gate_names(p) and "thermalforge_report" in sync._gate_names(p)
    # 표지가 없으면 종전 셈이다 — 이 시험이 표지를 보고 있음을 보인다
    p.pop("native_prefix")
    warns = []
    sync.plan(one, tm, None, warns)
    assert any(w.startswith("읽기를 쓰기로 he-cad-thermalforge: 2개") for w in warns), warns


def test_R267_새_도구를_선택_칸에_적은_부품_앱도_접두를_떼지_않는다():
    """InterconnectForge 의 시험값 적기를 선택 칸에 넣자(12-27, FR-37) 선택 칸의 앱 이름으로 접두가 떼여, batteryforge_form · how_to_measure 같은
    남의 읽기 도구에 확인 카드가 섰다."""
    sync = _sync()
    ps = {p["key"]: p for p in _load()["personas"]}
    assert any(o["app"] == "interconnectforge" for o in ps["he-cad-interconnectforge"]["optional"])
    for key, app in _PART_APPS.items():
        names = sync._gate_names(ps[key])
        assert names and all(n.startswith(app + "_") for n in names), (key, [n for n in names if not n.startswith(app + "_")])
    # 다른 앱의 선택 칸은 종전대로 뗀 꼴도 넣는다
    p = {"apps": ["thermalforge"], "native_prefix": True, "writes": [], "confirm": [],
         "optional": [{"app": "heax-step_forge", "writes": ["heaxstep_forge_cancel_job"]}]}
    assert set(sync._gate_names(p)) == {"heaxstep_forge_cancel_job", "cancel_job"}


def test_C15_거꾸로_점검은_앱이_없는_운영자의_목록도_본다():
    """관문은 정본 파일을 통째로 읽는다 — 이 게이트웨이에 앱이 없어 동기화가 건너뛰는 운영자(he-cad-odbhub)의 목록도 이 박스의 도구에 걸린다."""
    sync = _sync()
    one = _one("he-cad-odbhub")
    assert "run_checklist" in one["personas"][0]["writes"]
    tm = {"map": {"x_run_checklist": "heax-x"}, "areas": {}, "area_meta": [], "apps": [{"app": "heax-x", "label": "x"}],
          "write": [], "routine_read": ["x_run_checklist"]}
    warns: list[str] = []
    rows, skipped, _e = sync.plan(one, tm, None, warns)
    assert not rows and skipped, "앱이 없으니 동기화는 건너뛴다"
    assert any(w.startswith("읽기를 쓰기로 he-cad-odbhub: 1개 — x_run_checklist ← run_checklist") for w in warns), warns


def test_update_all_6_은_읽기를_막는_목록을_경고로_올린다(tmp_path):
    """거꾸로 점검 줄만 있는 박스에서 §6 이 '목록 밖 쓰기 도구가 없다' 초록을 찍었다 — §3 도 그 줄을 내지 않아 cae00 에서는 아무도 못 봤다."""
    line = ("  · 읽기를 쓰기로 he-expert-risk: 1개 — risk_get_registry(게이트웨이가 읽기로 확인했다 — 확인 관문이 조회마다 카드를 세운다,"
            " 맞는지 본다)\n")
    out = _s6(tmp_path, line)
    assert "OK:" not in out, out
    assert "BAD:HE팀 운영자 1명의 writes · confirm 이 게이트웨이가 읽기로 확인한 도구를 막는다" in out, out
    assert "    · 읽기를 쓰기로 he-expert-risk: 1개 — risk_get_registry" in out, out


# ── 10-30 반대 검토 — 운영자 목록이 관문에 빠뜨린 쓰기 ──────────────────────────────────────────────────────────────────────────
_RISK_MCP = _ROOT.parent / "HWAXRisk" / "backend" / "app" / "mcp_server.py"


def test_리스크_앱이_쓰기라고_적은_도구는_운영자_목록에_있다():
    """리스크 앱의 MCP 설명이 '쓰기: … 사용자에게 확인한 뒤 부른다' 로 적은 도구는 he-expert-risk 의 writes · confirm 어딘가에 있어야 한다 —
    없으면 확인 관문(HA-29)이 부류 없음으로 보아 사람이 시키지 않아도 카드 없이 나간다. 게이트웨이 쓰기 표지가 없는 것(캡처 · 대상 열기 ·
    다시 저장)은 '목록 밖 쓰기' 미리보기에도 안 걸린다(risk_job_action 과 같은 처지 — design-ha29 10절 10)."""
    if not _RISK_MCP.exists():
        pytest.skip(f"형제 리포 없음: {_RISK_MCP}")
    import ast
    tree = ast.parse(_RISK_MCP.read_text(encoding="utf-8"))
    writes = sorted(n.name for n in tree.body if isinstance(n, (ast.AsyncFunctionDef, ast.FunctionDef)) and n.name.startswith("risk_")
                    and "쓰기:" in (ast.get_docstring(n) or "").split("—", 1)[-1][:40])
    assert len(writes) >= 10, writes
    p = _one("he-expert-risk")["personas"][0]
    missing = [t for t in writes if t not in {*p["writes"], *p["confirm"]}]
    assert not missing, f"he-expert-risk 의 writes · confirm 에 없다 — {missing}"
    # 되돌리기 어려운 것은 confirm(늘 카드) — 소스는 지울 수 없고, 게이트 사유 · same-as 는 사람 판정이고, 다시 저장은 포기(discard)할 수 있다
    assert {"risk_add_source", "risk_ack_gate", "risk_decide_sameas", "risk_repersist_panel", "risk_job_action"} <= set(p["confirm"])


# ── 11-23 cae00 라운드 — 리스크 앱 RA 초안 창구(박스 스위치 HWAXRISK_RA_REPORT_DRAFT, 기본 꺼짐)의 두 도구 ─────────────────────────────
# 필수 confirm 에 두었더니(11-22) 창구를 켜지 않은 박스에서 미리보기가 '이 앱에 없는 도구' 로 끝 코드 2 — update-all §3 이 그 실행의 동기화를 건너뛰었다.
# 도구마다 있을 때만 붙는 선택 칸(needs_tool — SP 0.4.72 허브 쓰기 · ODB 입구와 같은 장치)으로 옮겼다. 확인 관문은 선택 칸을 needs_tool 과
# 상관없이 늘 읽으므로 관문의 셈은 그대로다.
_RA_DRAFT = ("risk_report_ra_material", "risk_report_ra_record")
_AGENT_APP = _ROOT.parent / "HWAXAgentServer" / "app.py"


def _risk_map(with_draft: bool) -> dict:
    tm = _write_map("he-expert-risk", set(_RA_DRAFT) if with_draft else set(), set())
    assert all((t in tm["map"]) == with_draft for t in _RA_DRAFT)
    return tm


def test_L23_RA_초안_도구가_없는_박스에서도_리스크_운영자를_만든다():
    sync = _sync()
    one = _one("he-expert-risk")
    p = one["personas"][0]
    assert not set(_RA_DRAFT) & {*p["writes"], *p["confirm"]}, "필수 칸에 두면 창구를 끈 박스에서 동기화가 멈춘다"
    assert [(o["app"], o.get("needs_tool"), o.get("confirm")) for o in p["optional"]] == \
        [("heax-hwax_risk", t, [t]) for t in _RA_DRAFT], "도구 하나에 칸 하나 — 같은 앱 안에서 켜고 끄는 기능이다"
    notes: list[str] = []
    warns: list[str] = []
    (r,), skipped, errors = sync.plan(one, _risk_map(False), notes, warns)
    assert not errors and not skipped, (errors, skipped)
    assert notes == [f"he-expert-risk: {', '.join(f'heax-hwax_risk 의 {t}' for t in _RA_DRAFT)} 없이 만든다(선택 앱)"], notes
    assert warns == [], warns
    _ask, sure = _state_lists(r["system_prompt"])
    assert not set(_RA_DRAFT) & set(sure) and "risk_numbers_put" in sure, sure
    assert r["response_config"]["mcp_apps"] == ["heax-hwax_risk"], "같은 앱이라 두 번 세지 않는다"


def test_L23_RA_초안_도구가_있는_박스는_종전_정의와_같은_운영자다():
    """창구를 켠 박스 — 11-22 정의(필수 confirm 끝에 두 도구)로 만든 것과 프롬프트 · 설정이 바이트까지 같다."""
    sync = _sync()
    one = _one("he-expert-risk")
    old = json.loads(json.dumps(one))
    op = old["personas"][0]
    op["confirm"] = [*op["confirm"], *_RA_DRAFT]
    del op["optional"]
    tm = _risk_map(True)
    notes: list[str] = []
    warns: list[str] = []
    (new,), skipped, errors = sync.plan(one, tm, notes, warns)
    (was,), _s, old_errors = sync.plan(old, tm)
    assert not errors and not skipped and not old_errors and notes == [] and warns == [], (errors, skipped, notes, warns)
    assert new == was
    _ask, sure = _state_lists(new["system_prompt"])
    assert sure[-2:] == list(_RA_DRAFT), sure
    # 한쪽만 켠 판 — 있는 것만 붙는다
    tm["map"].pop("risk_report_ra_record")
    (r,), _s, errors = sync.plan(one, tm)
    _ask, sure = _state_lists(r["system_prompt"])
    assert not errors and "risk_report_ra_material" in sure and "risk_report_ra_record" not in sure, sure


def test_L23_RA_초안_도구는_관문_셈에_늘_든다():
    """미리보기가 빼고 만들어도 확인 관문(에이전트서버 _confirm_lists)은 선택 칸의 confirm 을 needs_tool 과 상관없이 늘 읽는다 — 창구를 켜는 순간
    카드가 선다. 포털의 거울(_gate_names)과 에이전트서버 소스가 그 셈인지 함께 본다."""
    p = _one("he-expert-risk")["personas"][0]
    gate = _sync()._gate_names(p)
    assert all(gate.get(t) == t for t in _RA_DRAFT), sorted(gate)
    if not _AGENT_APP.exists():
        pytest.skip(f"형제 리포 없음: {_AGENT_APP}")
    import ast
    tree = ast.parse(_AGENT_APP.read_text(encoding="utf-8"))
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_confirm_lists")
    src = ast.get_source_segment(_AGENT_APP.read_text(encoding="utf-8"), fn) or ""
    assert 'p.get("optional")' in src and "o.get(fld)" in src, "관문이 선택 칸의 목록을 읽는다"
    assert "needs_tool" not in src, "관문이 needs_tool 로 거르면 창구를 켠 박스에서 두 도구가 카드 없이 나간다 — 이 옮김을 다시 본다"


def test_StepForge_의_되돌릴_수_없는_치수_지우기는_confirm_에_있다():
    """forget_dimension 은 StepForge 가 '⚠ 되돌릴 수 없다' 로 적은 지우기다 — 목록 밖이면 확인 관문이 사람이 시키지 않아도 보낸다."""
    p = _one("he-cad-stepforge")["personas"][0]
    assert "forget_dimension" in p["confirm"] and "forget_dimension" not in p["writes"]


# ── HA-29(10-31) — StepForge 의 수정 도구 마흔하나를 StepForge 세션이 가른 대로 ────────────────────────────────────────────────────
# StepForge 는 readOnlyHint 를 달지 않고 카탈로그 범주(@register(mcp, MODIFY))로 수정 도구를 가른다. 확인 관문(HA-29)은 이름만 보므로 그 마흔하나가
# 모두 writes · confirm 에 있어야 한다 — 빠진 것은 사람이 시키지 않아도 카드 없이 나간다. 게이트웨이 쓰기 표지는 이름 낱말이라 export_step · shape_op ·
# align_image_to_geometry 처럼 '목록 밖 쓰기' 미리보기에도 안 걸리는 것이 있다. 되돌리기 어려운 여덟만 confirm(늘 카드)이고 나머지는 writes(이번 말로
# 시켰을 때만)다. 그래서 늘 카드였던 rename_part · remove_part · confirm_interfaces 는 시키면 나가고, upload_step · import_archive · save_recipe 는 늘 카드다.
_SF_MCP = _ROOT.parent / "StepForge" / "app" / "mcp_server.py"
_SF_CONFIRM = frozenset({"delete_project", "forget_dimension", "upload_step", "import_archive", "cancel_job", "set_admin",
                         "save_failure_mode", "save_recipe", "retire_deck", "save_proposal_rule"})


def test_HA29_StepForge_는_되돌리기_어려운_열만_confirm_이다():
    p = _one("he-cad-stepforge")["personas"][0]
    confirm = {_native(n, p["apps"]) for n in p["confirm"]}
    writes = {_native(n, p["apps"]) for n in p["writes"]}
    assert confirm == _SF_CONFIRM, sorted(confirm ^ _SF_CONFIRM)
    # 11-11 link_plm_tasks(SRC-03 — PLM 과제 잇기, dry_run 기본이고 MCP 로도 적용한다)를 writes 에 더해 35(HP-53)
    # 11-18 StepForge D-706 의 MODIFY 둘(save_role_pairs · job_subscribe — 웹훅 등록)을 더해 37(docs/request-1117)
    # 11-23 MODIFY 둘(export_part_step — 파트 하나의 STEP 산출물 · save_part_stack — 층 장부 판, 덧붙이기만)을 더해 39(cae00 11-23 라운드 '목록 밖 쓰기')
    # 12-14 StepForge D-720 MODIFY 넷 — 덱 등록 · 레시피 저장 · 판정 기억(register_deck · save_modeling_recipe · resolve_carryover_review)은 writes 에 더해 42,
    # 덱 거두기(retire_deck — 되돌릴 수 없다)는 confirm 아홉째(docs/cad-revision-loop RL-D23)
    # 12-21 StepForge D-723 MODIFY 둘 — 설계 공간 저장(save_design_space — 판 덧붙이기 · 미리 보기 기본)은 writes 에 더해 43, 수정안 규칙 저장
    # (save_proposal_rule — 되돌릴 수 없고 모두의 수정안이 읽는다)은 confirm 열째. hotspot_proposals 는 잡을 걸지만 읽기다(사용자 결정 12-18 — RL-D29)
    assert not writes & confirm and len(writes) == len(p["writes"]) == 43, sorted(writes)
    assert "save_design_space" in writes and "save_proposal_rule" in confirm and "hotspot_proposals" not in writes | confirm
    assert {"register_deck", "save_modeling_recipe", "resolve_carryover_review"} <= writes and "retire_deck" in confirm
    assert {"rename_part", "remove_part", "confirm_interfaces", "mesh_size_advice", "shape_op", "record_dimension", "save_fill_rule"} <= writes
    # 다른 앱과 겹치는 둘은 접두 별칭이다(dev /tools-map — ste · DynaForge 의 cancel_job, MaterialTwin 의 register_material)
    assert "heaxstep_forge_cancel_job" in p["confirm"] and "heaxstep_forge_register_material" in p["writes"]


# 포털 신원 길에서만 적용하는 StepForge 쓰기 셋 — 게이트웨이로는 늘 미리보기라 운영자 목록 밖에 둔다(넣으면 미리보기마다 확인 카드 — docs/request-1030
# C-30, 사용자 결정 11-08). 이 셋이 MCP 로도 적용을 받게 바뀌면 목록에 넣는다. 챗의 적용은 rest_call(사람 단언 · 쓰기 메서드는 늘 카드)이라
# MCP 셋은 여전히 미리보기다(docs/core-link CK-3, 사용자 결정 11-09).
_SF_PORTAL_ONLY = {"onto_define", "onto_put", "onto_link"}


def test_HA29_StepForge_가_MODIFY_로_등록한_도구는_모두_writes_confirm_에_있다():
    """StepForge 소스의 MODIFY 도구와 두 목록이 같은지 — 앱이 수정 도구를 더하면 목록에 넣고, 읽기로 바꾸면 목록에서 뺀다(읽기를 막으면 조회마다
    카드가 선다). 빠져도 되는 것은 포털 신원 길에서만 적용하는 셋뿐이다(_SF_PORTAL_ONLY — C-30). 형제 리포가 없는 박스(cae00)에서는 건너뛴다."""
    if not _SF_MCP.exists():
        pytest.skip(f"형제 리포 없음: {_SF_MCP}")
    import ast
    tree = ast.parse(_SF_MCP.read_text(encoding="utf-8"))
    modify = {n.name for n in tree.body if isinstance(n, (ast.AsyncFunctionDef, ast.FunctionDef))
              for d in n.decorator_list
              if isinstance(d, ast.Call) and getattr(d.func, "id", None) == "register" and len(d.args) > 1
              and ast.unparse(d.args[1]) == "MODIFY"}
    assert len(modify) >= 41, sorted(modify)
    p = _one("he-cad-stepforge")["personas"][0]
    listed = {_native(n, p["apps"]) for n in [*p["writes"], *p["confirm"]]}
    # 새 판의 쓰기는 선택 칸(needs_tool)에 둔다 — 이 박스의 형제 리포가 그 판보다 낡았을 수 있어 없다고 붉어지지는 않는다(12-23 link_simplified_cad)
    later = {n for o in p["optional"] for f in ("writes", "confirm") for n in o.get(f) or []}
    assert later == {"link_simplified_cad"} and not later & listed
    assert modify - listed - later == _SF_PORTAL_ONLY, f"he-cad-stepforge 의 writes · confirm 에 없다 — {sorted(modify - listed - later - _SF_PORTAL_ONLY)} · " \
        f"C-30 셋 가운데 MODIFY 에서 빠진 것 — {sorted(_SF_PORTAL_ONLY - modify)}"
    assert not listed - modify, f"StepForge 가 수정 도구로 등록하지 않았다 — {sorted(listed - modify)}"
    assert set(p["unlisted_writes"]["tools"]) == _SF_PORTAL_ONLY, "C-30 셋은 정의의 unlisted_writes 에 까닭과 함께 적혀 있다(11-23 사용자 결정)"


def test_HA29_StepForge_인자로_덮어쓰는_도구는_함정_줄이_말한다():
    """관문은 이름만 본다 — overwrite=true · redefine=true · 같은 name 처럼 인자 하나로 덮어쓰는 호출도 그 도구의 부류(write)대로 사람이 시키면
    지나간다. 그래서 함정 줄이 그 인자는 사람이 바꾸라고 할 때만 쓰라고 말한다. 본문의 이름은 부를 수 있는 꼴이다(register_material 은 겹친다)."""
    one = _one("he-cad-stepforge")
    p = one["personas"][0]
    line = next((s for s in p["pitfalls"] if s.startswith("인자 하나로 덮어쓰는 도구가 있다")), None)
    assert line is not None, p["pitfalls"]
    for word in ("heaxstep_forge_register_material", "register_materials_csv", "overwrite=true", "record_dimension(redefine=true)",
                 "align_image_to_geometry", 'region="none"', "region_mask_transfer", "사람이 바꾸라고 하지 않았으면"):
        assert word in line, word
    assert not re.search(r"(?<![a-z_])register_material(?![a-z_])", line), "맨 이름 register_material 은 MaterialTwin 과 겹쳐 없는 도구다"
    # StepForge e8bf3d8 부터 store 기본이 false 다(권장값만 돌려준다) — 적는 것은 store=true 를 줄 때뿐이라 함정 줄이 그것을 말한다.
    advice = next((s for s in p["pitfalls"] if s.startswith("mesh_size_advice 는 store 기본이 false")), None)
    assert advice is not None and "store=true" in advice and "쓰기" in advice, p["pitfalls"]
    rows, skipped, errors = _sync().plan(one, _write_map("he-cad-stepforge", set(), set()))
    assert rows and not errors and not skipped, (errors, skipped)
    prompt = rows[0]["system_prompt"]
    assert line in prompt and advice in prompt and len(prompt) <= _sync().PROMPT_MAX


# ── 11-23 cae00 라운드 '목록 밖 쓰기' — StepForge 2 · DynaForge 캠페인 11(두 박스에 다 있는 앱이라 git 정본에서 고친다) ─────────────────────
# DynaForge 는 수정 도구 범주 표지가 없어 이름 낱말로만 걸린다 — 낱말에 안 걸리는 두 쓰기(build_report_bundle — 보고서 묶음의 새 판을 쌓는다 ·
# recipe_evaluate — 실행 평가를 남겨 레시피 등록 관문의 근거가 된다)도 소스 설명대로 함께 넣었다. 지우기 · 되돌리기 어려운 것이 없어 모두 writes 다.
_DF_L23 = frozenset({"create_campaign", "ingest_campaign_manifest", "set_campaign_health_thresholds", "set_campaign_required_extractions",
                     "set_campaign_part_groups", "set_campaign_criteria", "set_campaign_sites", "import_part_map", "set_campaign_pair_rule",
                     "set_campaign_frame_offset", "rename_session_part"})
_SF_L23 = frozenset({"export_part_step", "save_part_stack"})


def test_L23_DynaForge_캠페인_쓰기는_writes_에_있다():
    p = _one("he-sim-dynaforge")["personas"][0]
    assert _DF_L23 | {"build_report_bundle", "recipe_evaluate"} <= set(p["writes"]), sorted(_DF_L23 - set(p["writes"]))
    assert not set(p["writes"]) & set(p["confirm"])


# 12-14 큰 판(130 → 135)과 12-20 판(135 → 140)의 새 쓰기 다섯, 12-24 판(140 → 141)의 솔버 내보내기 하나, 12-27 판(146 → 148)의 누르기 설정 하나, 01-02 판의 세트 구성 덱 하나. 운영 노드의 DynaForge 는 사람이 올려 update-all 보다 늦을 수 있다 — 필수 칸에 두면 그동안
# '이 앱에 없는 도구' 로 운영자 모두의 동기화가 멈추므로, 도구마다 있을 때만 붙는 선택 칸(needs_tool)에 둔다(docs/cad-revision-loop RL-D29).
_DF_LATER = {"update_campaign": "writes", "delete_campaign": "confirm", "derive_session_from_carryover": "writes",
             "deck_variants": "writes", "promote_variant": "writes", "export_solver": "writes",
             "import_session_files": "writes", "set_campaign_settings": "writes", "auto_submit": "writes", "auto_cancel": "confirm",
             "create_pressmap_config": "writes", "build_set_deck": "writes"}


def test_DynaForge_운영_노드가_옛_판이어도_운영자를_만들고_새_판이면_새_쓰기가_붙는다():
    sync = _sync()
    one = _one("he-sim-dynaforge")
    p = one["personas"][0]
    assert not set(_DF_LATER) & {*p["writes"], *p["confirm"]}, "필수 칸에 두면 옛 판 노드에서 동기화가 통째로 멈춘다"
    reads = {o["needs_tool"] for o in p["optional"] if not (o.get("writes") or o.get("confirm"))}
    assert reads == {"compare_decks", "deck_overview", "report_headline", "campaign_overview"}, "읽기 도구의 선택 칸은 할 수 있는 일만 적는다"
    assert {o["needs_tool"]: next(f for f in ("writes", "confirm") if [_native(n, p["apps"]) for n in o.get(f) or []] == [o["needs_tool"]]) for o in p["optional"] if o["needs_tool"] not in reads} == _DF_LATER
    # 관문(에이전트서버 _confirm_lists)은 선택 칸을 늘 읽는다 — 지우기는 도구가 서는 순간 카드다
    assert set(_DF_LATER) <= set(sync._gate_names(p))
    tm = _write_map("he-sim-dynaforge", set(_DF_LATER), set())
    tm["map"].update(dict.fromkeys(reads, "heax-kooremapper_mcp"))
    warns: list[str] = []
    (new,), skipped, errors = sync.plan(one, tm, None, warns)
    ask, sure = _state_lists(new["system_prompt"])
    assert not errors and not skipped and not [w for w in warns if not w.startswith("○ ")], (errors, skipped, warns)
    ask, sure = [_native(n, p["apps"]) for n in ask], [_native(n, p["apps"]) for n in sure]
    assert {t for t, f in _DF_LATER.items() if f == "writes"} <= set(ask) and {"delete_campaign", "auto_cancel"} <= set(sure)
    assert "session_lineage" in new["system_prompt"] and not {"session_lineage", "variant_candidates"} & {*ask, *sure}, "계보 · 변수 후보는 읽기다"
    assert all(t in new["system_prompt"] for t in reads) and not reads & {*ask, *sure}, "덱 비교 · 요지는 읽기다"
    for t in (*_DF_LATER, *reads):
        tm["map"].pop(t)
    notes: list[str] = []
    sync.LOOSE_SHOW = 99                                    # 알림 줄이 앞 여덟에서 자르지 않게 — 여기서는 이름을 다 본다
    (old,), skipped, errors = sync.plan(one, tm, notes)
    assert not errors and not skipped and len(notes) == 1 and all(t in notes[0] for t in (*_DF_LATER, *reads)), (errors, skipped, notes)
    assert not [t for t in (*_DF_LATER, *reads, "session_lineage", "variant_candidates") if t in old["system_prompt"]], "없는 도구를 프롬프트가 말하지 않는다"


@pytest.mark.parametrize(("key", "added", "left"), [("he-sim-dynaforge", _DF_L23, set()), ("he-cad-stepforge", _SF_L23, _SF_PORTAL_ONLY)])
def test_L23_목록_밖_쓰기_판정이_새_쓰기를_목록_안으로_센다(key, added, left):
    """게이트웨이가 쓰기 꼴로 낸 도구(/tools-map write)가 두 목록 안이면 미리보기 · update-all §6 의 '목록 밖 쓰기' 줄에서 빠진다. StepForge 의 온톨로지
    쓰기 셋은 사용자 결정(C-30 — 게이트웨이로는 미리보기뿐이라 목록 밖에 둔다)대로 남는다."""
    sync = _sync()
    one = _one(key)
    tm = _write_map(key, set(left), set())
    assert added <= set(tm["write"]) and set(left) <= set(tm["write"])
    warns: list[str] = []
    rows, skipped, errors = sync.plan(one, tm, None, warns)
    assert rows and not errors and not skipped, (errors, skipped)
    assert [w for w in warns if not w.startswith("○ ")] == [], warns
    assert len(warns) == (1 if left else 0) and (not left or warns[0].startswith(f"○ 목록 밖에 둔 쓰기 {key}: {len(left)}개 — {', '.join(sorted(left))}(")), warns
    # 고치기 전 정의(새 이름이 두 목록에 없다)면 그 이름들을 ⚠ 로 알린다 — 판정이 그 도구를 보고 있다
    old = json.loads(json.dumps(one))
    old["personas"][0]["writes"] = [n for n in old["personas"][0]["writes"] if n not in added]
    warns = []
    sync.plan(old, tm, None, warns)
    loose = [w for w in warns if not w.startswith("○ ")]
    assert len(loose) == 1 and loose[0].startswith(f"목록 밖 쓰기 {key}: {len(added)}개 — "), warns


# ── 11-23 사용자 결정 — 일부러 목록 밖에 둔 쓰기(unlisted_writes)는 ⚠ 대신 까닭 있는 ○ 줄 ─────────────────────────────────────────────
# C-30 셋이 실행마다 update-all §6 의 ⚠ 로 서 운영 박스가 다시 넘겨 왔다. 칸은 알림 줄에만 쓰인다 — 도구를 묶지 않고(apps) 확인 관문(writes ·
# confirm · optional) · 접근 검사(apps) · 프롬프트가 읽지 않는다.
def test_L23_목록_밖에_둔_쓰기는_까닭과_함께_알림이고_칸에_없는_새_쓰기는_그대로_경고다():
    sync = _sync()
    one = _one("he-cad-stepforge")
    why = one["personas"][0]["unlisted_writes"]["why"]
    assert "C-30" in why and "CK-3" in why, why
    warns: list[str] = []
    rows, skipped, errors = sync.plan(one, _write_map("he-cad-stepforge", _SF_PORTAL_ONLY | {"recompute_cache"}, set()), None, warns)
    assert rows and not errors and not skipped, (errors, skipped)
    assert warns == ["목록 밖 쓰기 he-cad-stepforge: 1개 — recompute_cache(writes · confirm 어디에도 없다 — 맞는 쪽에 넣는다)",
                     f"○ 목록 밖에 둔 쓰기 he-cad-stepforge: 3개 — onto_define, onto_link, onto_put(일부러 두 목록 밖에 둔다 — {why})"], warns
    # 접두로 나온 박스에서도 같은 셈이다(두 목록과 같은 꼬리 대조)
    tm = _write_map("he-cad-stepforge", set(), set(), exposed={"heaxstep_forge_onto_put": "heax-step_forge"})
    tm["write"] = [*tm["write"], "heaxstep_forge_onto_put"]
    warns = []
    sync.plan(one, tm, None, warns)
    assert warns == [f"○ 목록 밖에 둔 쓰기 he-cad-stepforge: 1개 — heaxstep_forge_onto_put(일부러 두 목록 밖에 둔다 — {why})"], warns


def test_L23_목록_밖에_둔_쓰기_칸은_올리는_행과_관문_셈을_바꾸지_않는다():
    sync = _sync()
    one = _one("he-cad-stepforge")
    bare = json.loads(json.dumps(one))
    del bare["personas"][0]["unlisted_writes"]
    tm = _write_map("he-cad-stepforge", set(_SF_PORTAL_ONLY), set())
    (r1,), _s, e1 = sync.plan(one, tm)
    (r2,), _s, e2 = sync.plan(bare, tm)
    assert not e1 and not e2 and r1 == r2, "AIDataHub 에 올리는 행(프롬프트 · 앱 · 핵심 도구)은 칸이 있으나 없으나 같다"
    assert sync._gate_names(one["personas"][0]) == sync._gate_names(bare["personas"][0]), "관문의 거울 셈은 이 칸을 읽지 않는다"
    assert not set(_SF_PORTAL_ONLY) & set(sync._gate_names(one["personas"][0])), "확인 목록에 들지 않는다"
    if _AGENT_APP.exists():
        import ast
        src = _AGENT_APP.read_text(encoding="utf-8")
        fn = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "_confirm_lists")
        assert "unlisted" not in (ast.get_source_segment(src, fn) or ""), "확인 관문이 이 칸을 읽으면 C-30 셋에 카드가 선다"
    guard = (_ROOT / "backend" / "app" / "access" / "agent_guard.py").read_text(encoding="utf-8")
    assert "unlisted" not in guard, "접근 검사는 apps 만 읽는다"


@pytest.mark.parametrize("bad", [[], {"tools": "onto_put", "why": "x"}, {"tools": ["onto_put", ""], "why": "x"}, {"tools": ["onto_put"]},
                                 {"tools": ["onto_put"], "why": "  "}])
def test_L23_목록_밖에_둔_쓰기_칸의_꼴이_틀리면_멈춘다(bad):
    one = _one("he-cad-stepforge")
    one["personas"][0]["unlisted_writes"] = bad
    _rows, _s, errors = _sync().plan(one, _write_map("he-cad-stepforge", set(), set()), None, [])
    assert errors and "unlisted_writes" in errors[0], errors


def test_L23_목록_밖에_둔_쓰기_칸도_덧씌우기로_덮고_뺀다():
    """박스 덧씌우기는 다른 칸과 같은 규칙이다 — 객체는 재귀로 합치고(목록은 통째로) null 은 칸을 뺀다."""
    ht = _ht()
    base = _one("he-cad-stepforge")
    why = base["personas"][0]["unlisted_writes"]["why"]
    merged, info = ht.apply_overlay(base, {"personas": {"he-cad-stepforge": {"unlisted_writes": {"tools": ["onto_put"]}}}})
    assert merged["personas"][0]["unlisted_writes"] == {"tools": ["onto_put"], "why": why} and info["changed"] == ["he-cad-stepforge"]
    warns: list[str] = []
    _sync().plan(merged, _write_map("he-cad-stepforge", set(_SF_PORTAL_ONLY), set()), None, warns)
    assert warns == ["목록 밖 쓰기 he-cad-stepforge: 2개 — onto_define, onto_link(writes · confirm 어디에도 없다 — 맞는 쪽에 넣는다)",
                     f"○ 목록 밖에 둔 쓰기 he-cad-stepforge: 1개 — onto_put(일부러 두 목록 밖에 둔다 — {why})"], warns
    gone, _info = ht.apply_overlay(base, {"personas": {"he-cad-stepforge": {"unlisted_writes": None}}})
    assert "unlisted_writes" not in gone["personas"][0]
    assert ht.fingerprint(merged) != ht.fingerprint(base) != ht.fingerprint(gone), "칸이 바뀌면 지문도 바뀐다(update-all §7 대조)"


def test_L23_미리보기와_update_all_6_은_목록_밖에_둔_쓰기를_경고로_올리지_않는다(monkeypatch, capsys, tmp_path):
    one = _one("he-cad-stepforge")
    hub = _FakeHub(_write_map("he-cad-stepforge", set(_SF_PORTAL_ONLY), set()))
    sync = _sync()
    monkeypatch.setattr(sync.he_team, "load", lambda *_a, **_k: (one, {"overlay": "none", "changed": [], "added": [], "fingerprint": "x", "path": "p"}))
    monkeypatch.setattr(sync, "_http", hub)
    monkeypatch.setattr(sync.sys, "argv", ["sync-he-personas.py", "--check"])
    assert sync.main() == 0
    out = capsys.readouterr().out
    line = next(ln for ln in out.splitlines() if "목록 밖에 둔 쓰기" in ln)
    assert line.startswith("  ○ 목록 밖에 둔 쓰기 he-cad-stepforge: 3개 — ") and "목록 밖 쓰기 he-" not in out, out
    s6 = _s6(tmp_path, line + "\n")
    assert s6 == ("OK:HE팀 운영자 — 모는 앱이 다 이 게이트웨이에 있고 목록 밖 쓰기 도구 · 읽기를 막는 목록이 없다\n" + line + "\n"), s6


# ── 박스 덧씌우기(docs/he-team-overlay — 사용자 결정 11-04 HO-1) ────────────────────────────────────────────────────────────
# git 의 he-team.json 은 기본값이고 cae00 이 he-team.local.json 으로 이 박스에만 있는 앱의 운영자를 더하고 덮고 뺀다. 운영자는 키로 묶은
# merge patch 다(HO-2 — 목록은 통째로 바뀐다), 깨지면 통째로 버리고 기본으로 돈다(HO-3).
_HT_PATH = _ROOT / "infra" / "personas" / "he_team.py"


def _ht():
    spec = importlib.util.spec_from_file_location("he_team_under_test", _HT_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_OV_BASE = {"groups": {"cad": "CAD"},
            "personas": [{"key": "he-cad-a", "apps": ["a"], "writes": ["x"], "can": ["c1"], "extra": {"k": 1, "j": 2}},
                         {"key": "he-cad-b", "apps": ["b"]}]}


def test_덧씌우기는_운영자_키로_묶은_merge_patch_다():
    ht = _ht()
    base = json.loads(json.dumps(_OV_BASE))
    ov = {"_doc": "왜 바꿨나", "groups": {"box": "박스"},
          "personas": {"he-cad-a": {"writes": ["x", "y"], "extra": {"j": None}}, "he-cad-b": None,
                       "he-cad-c": {"apps": ["c"]}, "he-cad-gone": None}}
    merged, diff = ht.apply_overlay(base, ov)
    assert [p["key"] for p in merged["personas"]] == ["he-cad-a", "he-cad-c"], "기본 차례 그대로 · 뺀 것은 빠지고 · 새 운영자는 뒤에"
    a = merged["personas"][0]
    assert a["writes"] == ["x", "y"] and a["can"] == ["c1"], "목록은 통째로 바뀌고 안 적은 칸은 그대로다"
    assert a["extra"] == {"k": 1}, "객체는 재귀로 합치고 null 은 그 칸을 지운다"
    assert merged["groups"] == {"cad": "CAD", "box": "박스"} and "_doc" not in merged
    assert diff == {"changed": ["he-cad-a"], "added": ["he-cad-c"], "removed": ["he-cad-b"], "missing": ["he-cad-gone"]}
    assert base == _OV_BASE, "기본 정의는 건드리지 않는다"


@pytest.mark.parametrize("ov, why", [
    ([], "객체여야"),
    ({"persona": {}}, "모르는 칸 persona"),
    ({"personas": [{"key": "he-cad-a"}]}, "운영자 키로 묶은 객체"),
    ({"personas": {"he-cad-a": ["x"]}}, "객체이거나 null"),
    ({"personas": {"he-cad-a": {"key": "he-cad-z"}}}, "키는 바꾸지 않는다"),
    ({"groups": ["cad"]}, "groups 는"),
])
def test_덧씌우기_꼴이_틀리면_ValueError_다(ov, why):
    with pytest.raises(ValueError, match=why):
        _ht().apply_overlay(json.loads(json.dumps(_OV_BASE)), ov)


def test_덧씌우기를_읽는다_없음_합침_깨짐(tmp_path):
    ht = _ht()
    bp, lp = tmp_path / "he-team.json", tmp_path / "he-team.local.json"
    bp.write_text(json.dumps(_OV_BASE), encoding="utf-8")
    spec, info = ht.load(bp, lp)
    assert spec == _OV_BASE and info["overlay"] == "none" and info["fingerprint"] == ht.fingerprint(_OV_BASE)
    assert ht.describe(info).startswith("  · 덧씌우기 없음 — 기본 정의(he-team.json)만 쓴다"), ht.describe(info)
    lp.write_text(json.dumps({"_doc": "x", "personas": {"he-cad-b": None, "he-cad-c": {"apps": ["c"]}}}), encoding="utf-8")
    spec, info = ht.load(bp, lp)
    assert [p["key"] for p in spec["personas"]] == ["he-cad-a", "he-cad-c"] and info["overlay"] == "ok"
    assert info["fingerprint"] == ht.fingerprint(spec) != ht.fingerprint(_OV_BASE)
    assert ht.describe(info) == f"  · 덧씌우기 he-team.local.json — 더함 1(he-cad-c) · 뺌 1(he-cad-b) · 지문 {info['fingerprint']}"
    for raw, why in (("{not json", "Expecting"), (json.dumps({"personas": []}), "운영자 키로 묶은 객체")):
        lp.write_text(raw, encoding="utf-8")
        spec, info = ht.load(bp, lp)
        assert spec == _OV_BASE and info["overlay"] == "error" and why in info["error"], info
        assert info["fingerprint"] == ht.fingerprint(_OV_BASE), "버렸으면 기본 정의의 지문이다"
        assert ht.describe(info).startswith("  ✗ 덧씌우기 he-team.local.json 을 버렸다 — "), ht.describe(info)
    assert ht.fingerprint({**_OV_BASE, "_doc": "설명"}) == ht.fingerprint(_OV_BASE), "맨 위 _doc 은 지문에 들지 않는다"
    s1 = ht.stamp(bp, lp)
    lp.write_text("{}", encoding="utf-8")
    assert ht.stamp(bp, lp) != s1 and ht.stamp(bp, tmp_path / "없음.json")[1] is None


def test_시험은_이_박스의_덧씌우기를_읽지_않는다():
    """conftest 가 HE_TEAM_LOCAL_PATH 를 없는 자리로 돌린다 — 박스 파일이 정본 시험 · 접근 검사 판정을 박스마다 다르게 만들지 않게."""
    ht = _ht()
    assert ht.LOCAL_PATH != ht.BASE_PATH.with_name("he-team.local.json") and not ht.LOCAL_PATH.exists()
    assert _sync().he_team.LOCAL_PATH == ht.LOCAL_PATH


def test_동기화는_덧씌우기를_합쳐_만들고_덧씌우기_줄을_먼저_찍는다(monkeypatch, capsys, tmp_path):
    mcp_only, _both = _smarttwin_maps()
    st = next(p for p in _load()["personas"] if p["key"] == "he-sim-smarttwin")
    lp = tmp_path / "he-team.local.json"
    lp.write_text(json.dumps({"personas": {"he-sim-smarttwin": {"name": "시뮬 운영자(박스)"},
                                           "he-sim-boxonly": {**st, "key": "he-sim-boxonly", "name": "박스 전용 운영자"}}},
                             ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(_sync().he_team, "LOCAL_PATH", lp)
    hub = _FakeHub(mcp_only)
    rc, out, err = _run_main(monkeypatch, capsys, hub, "--apply")
    assert rc == 0, err
    first = out.splitlines()[0]
    assert first.startswith("  · 덧씌우기 he-team.local.json — 고침 1(he-sim-smarttwin) · 더함 1(he-sim-boxonly) · 지문 "), out
    assert hub.rows["he-sim-smarttwin"]["name"] == "시뮬 운영자(박스)" and hub.rows["he-sim-boxonly"]["name"] == "박스 전용 운영자"
    for k in ("he-sim-smarttwin", "he-sim-boxonly"):
        assert hub.rows[k]["response_config"]["managed_by"].endswith("+ he-team.local.json(이 박스)"), "그 행을 보고 git 파일만 고치지 않게"
    # 깨진 덧씌우기 — 기본 정의로 만들고 ✗ 줄을 찍는다(--check 도 같다)
    lp.write_text("{", encoding="utf-8")
    rc, out, _err = _run_main(monkeypatch, capsys, _FakeHub(mcp_only), "--check")
    assert rc == 0 and out.splitlines()[0].startswith("  ✗ 덧씌우기 he-team.local.json 을 버렸다 — "), out


def test_update_all_6_은_덧씌우기_줄을_올리고_지문을_넘긴다(tmp_path):
    """깨져 버렸으면 ✗(BAD) · 그 밖은 줄 그대로 — 합친 정의의 지문은 §7 이 에이전트 서버 확인 관문의 지문과 견준다(HWAX_HE_FP)."""
    ok = "  · 덧씌우기 he-team.local.json — 더함 1(he-data-x) · 지문 0123456789ab\n"
    assert _s6(tmp_path / "ok", ok) == "OK:HE팀 운영자 — 모는 앱이 다 이 게이트웨이에 있고 목록 밖 쓰기 도구 · 읽기를 막는 목록이 없다\n" + ok
    none = "  · 덧씌우기 없음 — 기본 정의(he-team.json)만 쓴다(he-team.local.json 이 없다) · 지문 abcdefabcdef\n"
    assert _s6(tmp_path / "none", none).endswith(none)
    bad = "  ✗ 덧씌우기 he-team.local.json 을 버렸다 — Expecting value · 기본 정의로 돈다(확인 관문도 기본 목록만) · 지문 abcdefabcdef\n"
    out = _s6(tmp_path / "bad", bad)
    assert "BAD:HE팀 운영자 박스 덧씌우기를 버렸다 — 기본 정의로 돈다" in out and "    ✗ 덧씌우기 he-team.local.json 을 버렸다" in out, out
    # 지문은 §7 로 넘긴다 — 블록 뒤에서 읽어 본다
    repo = tmp_path / "repo2"
    (repo / "infra" / "scripts").mkdir(parents=True)
    (repo / "infra" / "scripts" / "sync-he-personas.py").write_text(f"import sys\nsys.stdout.write({ok!r})\n", encoding="utf-8")
    script = "\n".join(["set -uo pipefail", 'ok() { :; }', 'bad() { :; }', f"SELF_REPO='{repo}'", "TM_OK=1", _s6_block(),
                        'echo "FP:${HWAX_HE_FP:-}"'])
    p = subprocess.run(["bash", "-c", script], capture_output=True, text=True, timeout=60, env={"PATH": os.environ["PATH"]})
    assert p.stdout.strip().endswith("FP:0123456789ab"), p.stdout + p.stderr


# ── HP-64(docs/request-1111 (나)) — 병합 뒤 저절로 되돌리기 앞의 백업 · 확인(--backup) ──────────────────────────────────────────
# 병합이 운영자 행을 매 실행 dev 판으로 덮어 사람이 백업을 뜨고 --apply 했다. 백업이 두 번 빠졌다(11-05 안 뜸 · 11-09 다른 칸으로 걸러 0건).
# update-all §3 이 --apply 앞에 부른다 — 0 으로 끝날 때만 반영한다(0건 · 빠진 운영자 · 깨진 덧씌우기 = 1, 못 읽음 · 못 적음 = 2).
def _dev_rows(*drop: str) -> dict:
    """합친 정의의 운영자 전부를 병합이 dev 판으로 덮은 꼴 — system_prompt 가 dev 판이다. 이름은 정본 그대로다(he- 로 시작하지 않는다)."""
    return {p["key"]: {**_op_row(p["key"], p["apps"]), "name": p["name"], "system_prompt": "dev 판"}
            for p in _load()["personas"] if p["key"] not in drop}


def _backups(d: Path) -> list[Path]:
    return sorted(d.glob("he-personas-*.json"))


def test_HP64_백업은_he_행을_agent_type_으로_통째로_적고_운영자가_다_들면_0(monkeypatch, capsys, tmp_path):
    mcp_only, _both = _smarttwin_maps()
    # 거르는 칸은 agent_type 하나다(11-09 에 다른 칸으로 걸러 0건) — 이름 · 운영자 꼴(persona_kind)로 거르면 아래 미끼에 걸린다
    rows = {**_dev_rows(), "he-calc-legacy": _op_row("he-calc-legacy", ["ghost-app"]),
            "he-manual": {"agent_type": "he-manual", "name": "사람이 만든 것"},                     # 운영자 꼴이 아니어도 he- 면 넣는다
            "pcb-warpage": {"agent_type": "pcb-warpage", "name": "he-decoy"},                       # 이름이 he- 여도 agent_type 이 아니면 뺀다
            "the-he-x": {"agent_type": "the-he-x", "name": "y"},
            "ext-op": {"agent_type": "ext-op", "name": "외부 운영자",
                       "response_config": {"persona_kind": "mcp_operator", "mcp_apps": ["x"]}}}     # 운영자 꼴이어도 he- 가 아니면 뺀다
    hub = _FakeHub(mcp_only, rows)
    rc, out, err = _run_main(monkeypatch, capsys, hub, "--backup", str(tmp_path / "bk"))
    assert rc == 0 and err == "", (out, err)
    (f,) = _backups(tmp_path / "bk")
    saved = json.loads(f.read_text(encoding="utf-8"))
    keys = [p["key"] for p in _load()["personas"]]
    assert [r["agent_type"] for r in saved] == sorted([*keys, "he-calc-legacy", "he-manual"]), \
        "he- 로 시작하는 agent_type 만 — 다른 칸으로 거르면 0건이었다(11-09)"
    assert all(r == rows[r["agent_type"]] for r in saved), "행을 통째로 적는다 — 되돌릴 때 칸이 빠지지 않게"
    assert out == (f"  · 백업 {f} — he-* {len(keys) + 2}건(agent_type 기준) · 운영자 {len(keys)}명 모두 들었다"
                   " · 정본에 없는 he-* 2(he-calc-legacy, he-manual — 넣되 세지 않는다)\n"), out
    assert hub.calls == [("GET", "agents")], "목록 하나만 읽는다 — 게이트웨이를 묻지 않고 쓰지도 않는다"


def test_HP64_0건이면_1_이고_빈_백업을_남긴다(monkeypatch, capsys, tmp_path):
    mcp_only, _both = _smarttwin_maps()
    rc, out, _err = _run_main(monkeypatch, capsys, _FakeHub(mcp_only, {"pcb-warpage": {"agent_type": "pcb-warpage"}}), "--backup", str(tmp_path))
    (f,) = _backups(tmp_path)
    assert rc == 1 and json.loads(f.read_text(encoding="utf-8")) == [], out
    assert out == f"  ✗ 백업 {f} — he-* 0건(agent_type 기준) · 0건이면 저절로 반영하지 않는다(목록이 비었거나 거르는 칸이 틀렸다)\n", out


def test_HP64_운영자가_빠지면_1_이고_빠진_운영자를_말한다_수가_우연히_같아도(monkeypatch, capsys, tmp_path):
    mcp_only, _both = _smarttwin_maps()
    n = len(_load()["personas"])
    rc, out, _err = _run_main(monkeypatch, capsys, _FakeHub(mcp_only, _dev_rows("he-data-arp")), "--backup", str(tmp_path / "a"))
    assert rc == 1 and f"he-* {n - 1}건(agent_type 기준) · 운영자 {n}명 가운데 {n - 1}명만 들었다(행이 없는 운영자 he-data-arp)" in out, out
    assert out.startswith("  ✗ 백업 ") and "수가 맞지 않아 저절로 반영하지 않는다" in out and len(_backups(tmp_path / "a")) == 1, \
        "백업은 남긴다 — 사람이 본다"
    # 빠진 운영자 하나 + 정본에 없는 he-* 하나 — 수만 견주면 맞아 보인다
    rows = {**_dev_rows("he-data-arp"), "he-data-arpold": _op_row("he-data-arpold", ["arp"])}
    rc, out, _err = _run_main(monkeypatch, capsys, _FakeHub(mcp_only, rows), "--backup", str(tmp_path / "b"))
    assert rc == 1 and f"he-* {n}건" in out and "행이 없는 운영자 he-data-arp)" in out and "정본에 없는 he-* 1(he-data-arpold" in out, out


def test_HP64_AIDataHub_를_못_읽으면_모름이라_2_이고_백업이_없다(monkeypatch, capsys, tmp_path):
    mcp_only, _both = _smarttwin_maps()
    bk = tmp_path / "bk"
    rc, out, _err = _run_main(monkeypatch, capsys, _FakeHub(mcp_only, _dev_rows(), list_status=500), "--backup", str(bk))
    assert rc == 2 and out == "  ✗ 백업 못 함 — AIDataHub 전문가 목록을 못 읽었다(500) · 모름이라 저절로 반영하지 않는다\n", out

    def down(method, url, body=None):
        raise urllib.error.URLError("connection refused")

    rc, out, _err = _run_main(monkeypatch, capsys, down, "--backup", str(bk))
    assert rc == 2 and "못 읽었다(URLError)" in out, "닿지 않음을 '없음(0건)' 으로 읽지 않는다"
    rc, out, _err = _run_main(monkeypatch, capsys, lambda m, u, b=None: (200, {"detail": "x"}), "--backup", str(bk))
    assert rc == 2 and "못 읽었다(200)" in out, out
    assert not bk.exists()


def test_HP64_백업을_못_적으면_2(monkeypatch, capsys, tmp_path):
    mcp_only, _both = _smarttwin_maps()
    (tmp_path / "file").write_text("x", encoding="utf-8")
    rc, out, _err = _run_main(monkeypatch, capsys, _FakeHub(mcp_only, _dev_rows()), "--backup", str(tmp_path / "file" / "bk"))
    assert rc == 2 and out.startswith(f"  ✗ 백업 못 함 — {tmp_path / 'file' / 'bk'} 에 적지 못했다(") and "저절로 반영하지 않는다" in out, out


def test_HP64_운영자_수는_덧씌우기를_합친_정의로_세고_깨진_덧씌우기면_1(monkeypatch, capsys, tmp_path):
    mcp_only, _both = _smarttwin_maps()
    n = len(_load()["personas"])
    st = next(p for p in _load()["personas"] if p["key"] == "he-sim-smarttwin")
    lp = tmp_path / "he-team.local.json"
    lp.write_text(json.dumps({"personas": {"he-sim-boxonly": {**st, "key": "he-sim-boxonly"}, "he-cad-odbhub": None}}), encoding="utf-8")
    monkeypatch.setattr(_sync().he_team, "LOCAL_PATH", lp)
    rows = _dev_rows()                              # 이 박스에서 뺀 he-cad-odbhub 는 남아 있고 더한 he-sim-boxonly 는 아직 없다
    rc, out, _err = _run_main(monkeypatch, capsys, _FakeHub(mcp_only, rows), "--backup", str(tmp_path / "a"))
    assert rc == 1 and "행이 없는 운영자 he-sim-boxonly)" in out and "정본에 없는 he-* 1(he-cad-odbhub" in out, out
    rows["he-sim-boxonly"] = _op_row("he-sim-boxonly", ["smart-twin-mcp"])
    rc, out, _err = _run_main(monkeypatch, capsys, _FakeHub(mcp_only, rows), "--backup", str(tmp_path / "b"))
    assert rc == 0 and f"운영자 {n}명 모두 들었다 · 정본에 없는 he-* 1(he-cad-odbhub — 넣되 세지 않는다)" in out, out
    lp.write_text("{", encoding="utf-8")            # 깨지면 기본 정의로 돈다 — 그 정의로 저절로 쓰면 이 박스의 덧씌우기 몫이 지워진다
    rc, out, _err = _run_main(monkeypatch, capsys, _FakeHub(mcp_only, rows), "--backup", str(tmp_path / "c"))
    assert rc == 1 and "덧씌우기 he-team.local.json 을 버린 정의다(" in out and "고칠 때까지 저절로 반영하지 않는다" in out, out
    assert len(_backups(tmp_path / "c")) == 1


def test_HP64_백업이_맞으면_apply_뒤_미리보기가_0이고_백업은_덮이기_전_판이다(monkeypatch, capsys, tmp_path):
    mcp_only, _both = _smarttwin_maps()
    hub = _FakeHub(mcp_only, _dev_rows())
    rc, out, _err = _run_main(monkeypatch, capsys, hub)
    assert rc == 0 and "  ~ he-sim-smarttwin 고친다:" in out, out
    rc, out, _err = _run_main(monkeypatch, capsys, hub, "--backup", str(tmp_path))
    assert rc == 0, out
    rc, out, err = _run_main(monkeypatch, capsys, hub, "--apply")
    assert rc == 0 and "반영 — 새로 0 · 고침 1" in out, (out, err)
    rc, out, _err = _run_main(monkeypatch, capsys, hub)
    assert rc == 0 and not [ln for ln in out.splitlines() if ln.startswith(("  + ", "  ~ "))] and "고침 0" in out, out
    (f,) = _backups(tmp_path)
    before = {r["agent_type"]: r for r in json.loads(f.read_text(encoding="utf-8"))}
    assert before["he-sim-smarttwin"]["system_prompt"] == "dev 판" != hub.rows["he-sim-smarttwin"]["system_prompt"], "되돌릴 판이다"


def test_HP64_backup_은_다른_모드와_같이_부르지_않는다(monkeypatch, capsys, tmp_path):
    mcp_only, _both = _smarttwin_maps()
    for extra in (["--apply"], ["--check"], ["--show", "he-sim-smarttwin"]):
        with pytest.raises(SystemExit) as ex:
            _run_main(monkeypatch, capsys, _FakeHub(mcp_only, _dev_rows()), "--backup", str(tmp_path), *extra)
        assert ex.value.code == 2, extra
    with pytest.raises(SystemExit):
        _run_main(monkeypatch, capsys, _FakeHub(mcp_only, _dev_rows()), "--backup", " ")
    assert not _backups(tmp_path), "같이 부르면 백업도 반영도 하지 않는다 — '백업하고 반영' 으로 읽히면 반영이 조용히 빠진다"


def test_한_호출로_게시하는_RA_도구는_confirm_에만_있다():
    """Report Archive `create_report_from_format`(v0.180.0)은 양식에 수신 게시판이 묶여 있으면 같은 호출에서 바로 게시한다 — 확인 토큰이 없다.
    `writes` 에 두면 사람이 '양식으로 올려줘' 라고만 해도 카드 없이 나가 게시까지 된다(에이전트서버 확인 관문 — writes 는 시킨 말이면 통과,
    confirm 은 늘 카드). 그래서 어느 운영자에서든 confirm 에만 있어야 한다(docs/leftovers-1121 L21-4 B1)."""
    hits = []
    for p in _load()["personas"]:
        for src in [p, *(p.get("optional") or [])]:
            for fld in ("writes", "confirm"):
                hits += [(p["key"], fld) for n in src.get(fld) or [] if n.endswith("create_report_from_format")]
    assert hits, "이 도구를 든 운영자가 없다 — 이름이 바뀌었나(RA mcp_server/server.py)"
    assert all(fld == "confirm" for _, fld in hits), f"writes 에 남은 곳: {[k for k, fld in hits if fld != 'confirm']}"
