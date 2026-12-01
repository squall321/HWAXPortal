# 코어 어휘표 정본(backend/config/core_vocab.json)의 꼴 — 게이트웨이 · 에이전트 서버가 형제 리포에서 읽는다(docs/request-1029 B-1 · D-1)
"""왜 — 코어 낱말이 세 곳의 손 표(에이전트 프롬프트 · 게이트웨이 동의어 · 에이전트 분야 힌트)에 따로 있어 같은 낱말을 서로 다르게 틀렸다
(10-29 cae00 웹 챗 QA — R-1 · R-4). 표를 하나로 모았으니 그 꼴이 깨지면 두 소비자가 함께 옛 동작으로 떨어진다. 꼴을 여기서 막고, 소비자 쪽은
각자의 리포에서 이 파일을 실제로 읽어 본다.
"""
import json
import re
from pathlib import Path

import pytest

VOCAB = Path(__file__).resolve().parents[1] / "config" / "core_vocab.json"
ROLES = {"sibling", "staging", "noncore"}


def _load() -> dict:
    return json.loads(VOCAB.read_text(encoding="utf-8"))


def test_꼴과_필수_칸():
    d = _load()
    assert d["version"] == 1
    c = d["canonical"]
    assert c["app"] and c["label"].strip() and c["tagline"].strip()
    assert d["rule_words"] and all(isinstance(w, str) and w.strip() == w and w for w in d["rule_words"])
    assert len(d["rule_words"]) == len(set(d["rule_words"])), "발동 낱말이 겹친다"
    for e in d["search"]:
        assert e["words"] and e["tools"], e
        assert all(w.strip() == w and w for w in e["words"])
        assert all(t == t.lower() and " " not in t for t in e["tools"]), "도구 이름은 노출 꼴의 원래 이름(소문자 · 공백 없음)이다"
    seen: set = set()
    for e in d["search"]:
        dup = seen & set(e["words"])
        assert not dup, f"검색 낱말이 두 묶음에 있다 — {dup}"
        seen |= set(e["words"])
    for r in d["relations"]:
        assert r["phrase"].strip() and r["relation"] == r["relation"].strip() and " " not in r["relation"]
    vocab_words = set(d["rule_words"]) | {w for e in d["search"] for w in e["words"]}
    assert d["types"] and isinstance(d["types"], dict)
    for w, slug in d["types"].items():
        assert w in vocab_words, f"타입 대응의 낱말은 어휘표 낱말(rule_words · search)이다 — {w}"
        assert re.fullmatch(r"[a-z][a-z0-9_]{0,31}", slug), \
            f"타입 이름은 허브의 slug 꼴이다(StandardPlatform SLUG_RE — 에이전트 서버가 같은 꼴로 거르고, 아니면 이 표를 버린다) — {slug}"
    for key, a in d["apps"].items():
        assert a["role"] in ROLES, (key, a)
        assert a.get("label", "").strip(), key
        if "tagline" in a:
            # 형제 소개 줄(docs/request-1029 E-2 · E2-4) — 게이트웨이가 그 형제 도구 설명 앞에 붙인다. 형제에만 쓴다(비코어 · 시험 앱의 설명은 그쪽
            # 몫 — 게이트웨이도 읽지 않는다). 웹 챗 묶음에 늘 드는 형제 도구 넷의 설명이 이 길이만큼 는다 — 120자 이내.
            assert a["role"] == "sibling", f"소개 줄은 형제에만 — {key}"
            assert isinstance(a["tagline"], str) and 0 < len(a["tagline"].strip()) <= 120, (key, a["tagline"])
    assert d["canonical"]["app"] not in d["apps"], "정본은 apps 에 다시 적지 않는다"


def test_요청서가_짚은_낱말과_앱이_들어_있다():
    """10-29 QA 에서 코어를 건너뛴 다섯 질문(OT-06 ~ 10)의 낱말과, 코어 질문을 가로챈 셋(FMEA · ARP · ODB 허브)이 빠지면 고친 것이 사라진다."""
    d = _load()
    for w in ("고장모드", "시험항목", "가상검증", "관리 기준", "물성", "PLM 과제", "부품"):
        assert w in d["rule_words"], w
    words = {w for e in d["search"] for w in e["words"]}
    for w in ("고장모드", "시험항목", "가상검증", "관리기준", "관리 기준", "영률", "대책"):
        assert w in words, w
    assert "메커니즘" in d["rule_words"] and "메커니즘" not in words, "검색 낱말이 되면 '메커니즘 규명'(심의)을 허브가 가로챈다(R-5)"
    assert "실패모드" in words, "챗이 부른 질의 '규격 실패모드'(요청서 HG-01)"
    hub = next(e for e in d["search"] if "고장모드" in e["words"])
    assert {"object_resolve", "objects_summary", "graph_neighbors"} <= set(hub["tools"]), "타입 이름이 아니라 허브 읽기 도구 이름에 잇는다(R-4)"
    noncore = {k for k, a in d["apps"].items() if a["role"] == "noncore"}
    assert {"fmea", "arp", "odb-hub", "reportarchive", "matnexus", "componentcore"} <= noncore
    assert {r["relation"] for r in d["relations"]} == {"occurs_in_part", "detects", "predicts", "guards_against"}


def test_OB04_운영_앱_둘은_시험_사본으로_숨기지_않는다():
    """10-31 OB-04(사용자 결정 — 10-29 D-2 를 뒤집음) — dynaforge-prod · stepforge-prod 는 운영 앱이다. 역할 staging(시험 사본)이면 게이트웨이가
    목록 · 검색에서 숨긴다(R-6). 다른 역할로 적어도 뜻이 바뀐다 — sibling 이면 다른 허브 id 막이(HA-30)의 허브가 되고, noncore 면 챗 코어 규칙 ⑦ 에
    '코어 객체를 갖지 않는다' 로 실린다. 그래서 어휘표에 두지 않는다(보통 앱). 역할 staging 은 남는다 — 박스 덧씌우기가 시험 사본을 숨기는 길이다."""
    d = _load()
    assert not {"dynaforge-prod", "stepforge-prod"} & set(d["apps"]), d["apps"]


def test_HA32_요청서가_이름을_댄_타입_대응():
    """10-30 HA-32 — 챗이 없는 타입 이름을 지어냈다(DW-22 의 management_standard, 실제는 criterion). 요청서가 이름을 댄 대응 셋이 빠지면 고친 것이
    사라진다."""
    d = _load()
    assert {"고장모드": "failure_mode", "관리 기준": "criterion", "시험항목": "test_item"}.items() <= d["types"].items()
    assert "management_standard" not in d["types"].values()


def test_HP56_전작은_발동_낱말이고_맨_후속은_아니다():
    """10-30 HP-56 — '전작' 은 세 리포에서 코어(앞 모델)로만 쓰이고, 맨 '후속' 은 '후속 심의(이어하기)' · '후속 라운드' · '후속 조치' 같은 심의 ·
    일반 말이다. 발동 낱말은 모델에게 '이 낱말이 나오면 첫 걸음은 정본 resolve' 라 말하므로 맨 '후속' 은 심의를 가로챈다 — '후속 모델' 로 둔다."""
    d = _load()
    assert "전작" in d["rule_words"] and "후속 모델" in d["rule_words"]
    assert "후속" not in d["rule_words"], "맨 '후속' 은 '후속 심의' 를 가로챈다"


# ── personas — 페르소나 연결(docs/request-1029 design-e5 3.1 · E5-4 · 결정 D-E5-3 (가)) ────────────────────────────────
# 꼴과 대조는 형제 리포의 실제 파일로 본다(design-e5 3.1 '형제 리포 시험이 실제 파일로 대조한다'). 에이전트 서버가 읽는 쪽(persona_links.validate)은 틀린
# 줄을 그 줄만 버리므로, 정본 판에 버려지는 줄이 하나라도 있으면 그 연결은 조용히 빠진 채 돈다 — 여기서 막는다. 게이트웨이는 이 칸을 읽지 않는다.
import ast  # noqa: E402
import os  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
ORG = ROOT / "frontend" / "src" / "components" / "chat" / "orgTaxonomy.json"
GW = ROOT.parent / "HWAXMcpGateway"
# 에이전트 서버 리포를 다른 자리(아직 합치지 않은 작업 트리)에서 보려면 HWAX_AGENT_SERVER_ROOT 로 준다.
AGENT = Path(os.environ.get("HWAX_AGENT_SERVER_ROOT") or ROOT.parent / "HWAXAgentServer")
PERSONA_FIELDS = {"domains", "experts", "data_types", "no_tools"}
LINE_FIELDS = {"core_types", "areas", "apps"}


def _org_domains() -> set[str]:
    return set(json.loads(ORG.read_text(encoding="utf-8"))["domain_label"])


def _tool_areas() -> dict:
    p = GW / "tool_areas.json"
    if not p.exists():
        pytest.skip(f"형제 리포 HWAXMcpGateway 의 tool_areas.json 이 없다: {p}")
    return json.loads(p.read_text(encoding="utf-8"))


def test_personas_꼴():
    p = _load()["personas"]
    assert set(p) - {"_doc"} == PERSONA_FIELDS, f"받는 칸은 {sorted(PERSONA_FIELDS)} 와 설명 _doc 뿐이다(에이전트 서버가 모르는 칸은 버린다) — {sorted(p)}"
    assert isinstance(p["domains"], dict) and isinstance(p["experts"], dict)
    assert isinstance(p["data_types"], list) and isinstance(p["no_tools"], list)
    for d, line in p["domains"].items():
        assert re.fullmatch(r"[a-z][a-z0-9_]{0,31}", d) and isinstance(line, dict) and set(line) <= LINE_FIELDS, (d, line)
        assert all(isinstance(line.get(f, []), list) for f in LINE_FIELDS), (d, line)
    for k, line in p["experts"].items():
        assert re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,120}", k), k
        assert set(line) == {"apps"} and 1 <= len(line["apps"]) <= 3 and len(set(line["apps"])) == len(line["apps"]), (k, line)


def test_personas_도메인은_조직도에_타입은_types_에_운영자는_없다():
    d, p = _load(), _load()["personas"]
    org, types = _org_domains(), set(d["types"].values())
    for dom in [*p["domains"], *p["no_tools"]]:
        assert dom in org, f"조직도 라벨 정본(orgTaxonomy domain_label)에 없는 도메인 — {dom}"
        assert dom != "he", "운영자 도메인은 넣지 않는다 — 운영자의 앱은 infra/personas/he-team.json 이 맡는다"
    assert not set(p["domains"]) & set(p["no_tools"]), "한 도메인은 줄이 있거나 no_tools 거나 하나다"
    for dom, line in p["domains"].items():
        assert set(line.get("core_types", [])) <= types, f"{dom} 의 core_types 는 이 표 types 의 값만 — {line}"
    assert set(p["data_types"]) <= types, f"data_types 는 이 표 types 의 값만 — {p['data_types']}"
    assert not [k for k in p["experts"] if k.split("-", 1)[0] == "he"], "운영자는 experts 에 넣지 않는다"


def test_personas_영역_앱은_게이트웨이_표에():
    p, ta = _load()["personas"], _tool_areas()
    areas, apps = {a["key"] for a in ta["areas"]}, set(ta["apps"])
    for dom, line in p["domains"].items():
        assert set(line.get("areas", [])) <= areas, f"{dom} — 게이트웨이 tool_areas.json 에 없는 영역 {set(line['areas']) - areas}"
        assert set(line.get("apps", [])) <= apps, f"{dom} — 게이트웨이 tool_areas.json 에 없는 앱 {set(line['apps']) - apps}"
    for k, line in p["experts"].items():
        assert set(line["apps"]) <= apps, f"{k} — 게이트웨이 tool_areas.json 에 없는 앱 {set(line['apps']) - apps}"


def test_personas_첫_판은_앱_전문가_덮어쓰기만이다():
    """design-e5 3.1 — 도메인 줄은 A-dev 와 도메인 검토로 짓고 연결을 쓰는 사람은 실사용 H 를 보지 않는다(L7). 첫 판(10-31)은 자기 앱이 있는 지식
    전문가(적층 계산 · 열충격 예측 · 물성 · 낙하 해석 · 변환 · 백서 · 시장 — 열 명 안팎)의 덮어쓰기뿐이다. 도메인 줄을 더할 때 이 시험을 고친다 —
    그때 L7 을 지켰는지(A-test · H 를 보지 않고 썼는지)를 context-notes 에 적는다."""
    p = _load()["personas"]
    assert p["domains"] == {} and p["data_types"] == [] and p["no_tools"] == []
    assert 5 <= len(p["experts"]) <= 15, len(p["experts"])


_VALIDATE = (
    "import json, sys\n"
    "import persona_links as pl\n"
    "a = json.load(sys.stdin)\n"
    "v = pl.validate(a['raw'], types_map=a['types'], domains_known=frozenset(a['org']), areas_known=frozenset(a['areas']),\n"
    "                apps_known=frozenset(a['apps']))\n"
    "print(json.dumps({k: v[k] for k in ('present', 'domains', 'experts', 'data_types', 'no_tools', 'dropped', 'unchecked')},\n"
    "                 ensure_ascii=False))\n"
)


def test_personas_에이전트_서버_읽기가_한_줄도_버리지_않는다():
    """형제 리포 에이전트 서버의 읽는 쪽(persona_links.validate)에 정본 판을 그대로 넣는다 — 대조 표는 조직도 정본 · 이 표 types · 게이트웨이
    tool_areas.json. 박스에서는 그 박스 게이트웨이 도구 지도에 있는 앱만 통과한다(없는 앱을 적은 줄은 /health core_vocab.personas.dropped)."""
    if not (AGENT / "persona_links.py").exists():
        pytest.skip(f"형제 리포에 persona_links.py 가 없다: {AGENT}")
    d, ta = _load(), _tool_areas()
    arg = {"raw": d["personas"], "types": d["types"], "org": sorted(_org_domains()),
           "areas": sorted(a["key"] for a in ta["areas"]), "apps": sorted(ta["apps"])}
    r = subprocess.run([sys.executable, "-c", _VALIDATE], input=json.dumps(arg, ensure_ascii=False), cwd=AGENT,
                       env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}, capture_output=True, text=True, timeout=120)
    # 형제 리포가 있는데 읽는 쪽을 못 부르면 건너뛰지 않는다 — 건너뜀은 통과가 아니다.
    assert r.returncode == 0, f"persona_links.validate 를 이 venv 로 부르지 못했다 — {r.stderr.strip()[-600:]}"
    v = json.loads(r.stdout)
    assert v["present"] is True and v["dropped"] == [] and v["unchecked"] == [], v
    assert v["experts"] == d["personas"]["experts"] and v["domains"] == d["personas"]["domains"], "읽은 연결이 정본과 다르다"
    assert v["data_types"] == d["personas"]["data_types"] and v["no_tools"] == d["personas"]["no_tools"]


# 게이트웨이에서 어휘표를 읽는 자리 — 읽기(_core_vocab) · 꼴(_core_vocab_parse) · /health(_core_vocab_health).
_GW_VOCAB_FNS = ("_core_vocab", "_core_vocab_parse", "_core_vocab_health")


def _gateway_parse():
    """게이트웨이 gateway._core_vocab_parse 를 형제 리포 원문에서 떼어 온다(게이트웨이 의존을 포털 venv 에 들이지 않는다) — 그 함수가 부르는 게이트웨이
    모듈 함수(10-31 E2-5 의 _label_names 처럼)까지 함께 떼어 온다(하나만 떼면 NameError 로 붉었다 — 반대 검토 10-31 · C-48). 돌려주는 것은 함수와,
    어휘표를 읽는 자리 셋 · 함께 떼어 온 함수의 원문이다."""
    p = GW / "gateway.py"
    if not p.exists():
        pytest.skip(f"형제 리포 HWAXMcpGateway 가 없다: {p}")
    src = p.read_text(encoding="utf-8")
    top = {n.name: n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef)}
    fns = {k: top[k] for k in _GW_VOCAB_FNS if k in top}
    assert set(fns) == set(_GW_VOCAB_FNS), f"게이트웨이에 {sorted(set(_GW_VOCAB_FNS) - set(fns))} 가 없다 — 어휘표를 읽는 자리가 바뀌었으면 이 시험도 고쳐라"
    need, todo = [], ["_core_vocab_parse"]
    while todo:
        name = todo.pop()
        if name in need:
            continue
        need.append(name)
        todo += [x.id for x in ast.walk(top[name]) if isinstance(x, ast.Name) and x.id in top and x.id not in need]
    ns: dict = {"re": re}
    for name in reversed(need):
        exec(compile(ast.get_source_segment(src, top[name]), f"gateway:{name}", "exec"), ns)  # noqa: S102 — 형제 리포 원문
    bodies = {k: ast.get_source_segment(src, n) for k, n in fns.items()}
    bodies.update({k: ast.get_source_segment(src, top[k]) for k in need})
    return ns["_core_vocab_parse"], bodies


def test_personas_를_더해도_게이트웨이_검색이_읽는_것은_같다():
    """게이트웨이 도구 검색(search_tools)은 어휘표에서 _core_vocab_parse 가 낸 것(동의어 · 정본 · 소개 줄 · 시험 사본)만 쓴다. personas 를 빼고 넣은 두 판의
    읽은 값이 바이트까지 같으면 검색 순위도 같다(design-e5 2.7 지킴 6). 어휘표 지문은 표 전체라 바뀐다 — E-7 검색 기록을 견줄 때 그 사실을 안다.
    게이트웨이가 personas 를 읽기 시작하면 이 시험이 먼저 짚는다 — 그때 순위가 그대로인지 다시 잰다."""
    parse, fns = _gateway_parse()
    d = _load()
    bare = {k: v for k, v in d.items() if k != "personas"}
    assert repr(parse(d)) == repr(parse(bare)), "personas 가 게이트웨이 검색이 읽는 값을 바꿨다"
    readers = [k for k, body in fns.items() if "personas" in body]
    assert not readers, f"게이트웨이 {readers} 가 personas 칸을 읽는다 — 검색 순위가 그대로인지 다시 잰다"


# ── ontology — 온톨로지 먼저(docs/ontology-first PLAN §4 · OF-5 · OF-14 ①④) ─────────────────────────────────────────────────────────────
# 앱 키 → {tools(원래 이름 — 차례가 웹 챗 고정 몫의 차례), reserve, entry?} 와 심의 미리보기의 facts. 에이전트 서버(onto_links)와 게이트웨이
# (_onto_entries)가 같은 규칙으로 앱 줄마다 거른다 — 두 쪽이 같은 줄을 받아 같은 입구를 읽는지 여기서 견준다(형제 리포의 실제 코드).
ONTO_FIELDS = {"_doc", "apps", "facts", "lookup"}
ROW_FIELDS = {"tools", "reserve", "entry"}
FACTS_FIELDS = {"focus", "depth", "limit", "chars"}
LOOKUP_FIELDS = {"tool", "args", "types", "_doc"}   # 게이트웨이 _onto_lookup_rows 가 받는 칸 그대로(모르는 칸이 든 줄은 버린다)


def _lookup_rows(val) -> list:
    """앱 하나의 lookup 값 → 줄 목록. 줄 하나(사전) 또는 줄의 목록(OL-6 · HP-82 — 차례대로, 줄마다 types 로 거른다)."""
    return val if isinstance(val, list) else [val]


def _deep_slots(v) -> set:
    """args 틀이 쓰는 틀 이름 — 맨 위 글자 칸과 목록 · 사전 안쪽 글까지(게이트웨이 _onto_slots 와 같은 셈, OL-6)."""
    if isinstance(v, str):
        return set(re.findall(r"\{([a-z_]+)\}", v))
    if isinstance(v, (list, dict)):
        return set().union(*(_deep_slots(x) for x in (v.values() if isinstance(v, dict) else v)))
    return set()


def _agent_onto_core() -> tuple:
    """에이전트 서버 app.py 의 옛 고정 몫 _ONTO_CORE(추적 기본값이 옮긴 것) — AST 로 읽는다(무거운 import 없이)."""
    p = AGENT / "app.py"
    if not p.exists():
        pytest.skip(f"형제 리포 HWAXAgentServer 가 없다: {p}")
    for node in ast.parse(p.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "_ONTO_CORE" for t in node.targets):
            return tuple(ast.literal_eval(node.value))
    raise AssertionError("에이전트 app.py 에서 _ONTO_CORE 를 못 찾았다(이름이 바뀌었으면 이 시험도 고쳐라)")


def _family(d: dict) -> set:
    return {d["canonical"]["app"]} | {k for k, a in d["apps"].items() if a["role"] == "sibling"}


def test_ontology_꼴():
    d = _load()
    o = d["ontology"]
    assert set(o) == ONTO_FIELDS, sorted(o)
    assert o["apps"] and isinstance(o["apps"], dict)
    for key, row in o["apps"].items():
        assert re.fullmatch(r"[a-z0-9][a-z0-9_.-]{0,79}", key), key
        assert set(row) <= ROW_FIELDS and "tools" in row, (key, row)
        assert row["tools"] and all(isinstance(t, str) and re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,120}", t) for t in row["tools"]), key
        assert len(row["tools"]) == len(set(row["tools"])), f"{key} — tools 가 겹친다"
        assert isinstance(row.get("reserve", False), bool), key
        if "entry" in row:
            assert row["entry"] in row["tools"] and key not in _family(d), (key, row)
    f = o["facts"]
    assert set(f) == FACTS_FIELDS, f
    assert f["focus"] in set(d["types"].values()) and f["focus"] == "plm_task", "미리보기의 닻은 확인된 주제의 과제(plm_task)다"
    assert f["depth"] == 1 and 1 <= f["limit"] <= 200 and 1000 <= f["chars"] <= 20000, f


def test_ontology_추적_기본값은_옛_고정_몫을_같은_차례로_옮긴_것이고_입구가_없다():
    """사용자 결정 OF-14 ④ — 웹 챗 기본은 지금과 바이트까지 같다. 기본 표의 이름 규칙(허브 가족은 접두 · 나머지는 맨 이름)으로 지은 고정 몫이 에이전트
    서버의 옛 _ONTO_CORE 와 글자 · 차례까지 같고, entry 가 어디에도 없다(입구는 cae00 덧씌우기로 켜고 잰다)."""
    d = _load()
    fam = _family(d)
    names = [f"{k.replace('-', '')}_{t}" if k in fam else t for k, row in d["ontology"]["apps"].items() if row.get("reserve")
             for t in row["tools"]]
    assert tuple(names) == _agent_onto_core()
    assert not [k for k, row in d["ontology"]["apps"].items() if "entry" in row], "추적 기본값에는 입구가 없다(OF-14 ④)"


_ONTO_VALIDATE = (
    "import json, sys\n"
    "import onto_links as ol\n"
    "a = json.load(sys.stdin)\n"
    "out = []\n"
    "for raw in a['raws']:\n"
    "    v = ol.validate(raw, family=frozenset(a['family']))\n"
    "    out.append({'present': v['present'], 'apps': list(v['apps']), 'entries': sorted(map(list, v['entries'])), 'dropped': v['dropped']})\n"
    "print(json.dumps(out, ensure_ascii=False))\n"
)


def _agent_validate(raws: list, family: set) -> list:
    if not (AGENT / "onto_links.py").exists():
        pytest.skip(f"형제 리포에 onto_links.py 가 없다: {AGENT}")
    r = subprocess.run([sys.executable, "-c", _ONTO_VALIDATE], input=json.dumps({"raws": raws, "family": sorted(family)}, ensure_ascii=False),
                       cwd=AGENT, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}, capture_output=True, text=True, timeout=120)
    # 형제 리포가 있는데 읽는 쪽을 못 부르면 건너뛰지 않는다 — 건너뜀은 통과가 아니다.
    assert r.returncode == 0, f"onto_links.validate 를 이 venv 로 부르지 못했다 — {r.stderr.strip()[-600:]}"
    return json.loads(r.stdout)


def test_ontology_에이전트_서버_읽기가_정본_판의_한_줄도_버리지_않는다():
    d = _load()
    v = _agent_validate([d["ontology"]], _family(d))[0]
    assert v["present"] is True and v["dropped"] == [] and v["entries"] == [], v
    assert v["apps"] == list(d["ontology"]["apps"]), "어휘표 차례 그대로"


# 두 쪽에 같은 줄을 넣는다 — 맞는 줄 둘 · 허브 가족의 entry · 키 꼴 · tools 꼴 · entry 가 tools 밖 · reserve 꼴 · 모르는 칸 · 빈 tools · 줄이 객체가 아님
_ROWS = {"heax-step_forge": {"tools": ["find_plm_task", "onto_search"], "reserve": True, "entry": "onto_search"},
         "heax-kooremapper_mcp": {"tools": ["list_tasks", "task_revisions"], "entry": "list_tasks"},
         "rootdesigndatahub": {"tools": ["object_resolve"], "reserve": True, "entry": "object_resolve"},
         "Bad Key": {"tools": ["x"], "entry": "x"}, "signalforge": {"tools": "resolve_product_keyword", "entry": "resolve_product_keyword"},
         "mx-white-paper": {"tools": ["wiki_search"], "entry": "wiki_entity"}, "matnexus": {"tools": ["a"], "entry": "a", "reserve": "yes"},
         "fmea": {"tools": ["a"], "entry": "a", "weight": 3}, "odb-hub": {"tools": [], "entry": "a"}, "arp": "x"}


def test_ontology_게이트웨이와_에이전트_서버가_같은_줄에서_같은_입구를_읽는다():
    """웹 챗의 표지 · 규칙 ⑧(에이전트 서버)과 개인 Claude 의 검색 손잡이 onto_first(게이트웨이)가 같은 입구를 본다. 한쪽만 받는 줄이 있으면 덧씌우기로 켠
    입구가 한쪽에서만 선다 — 재는 동안 두 길이 갈린다."""
    d = _load()
    fam = _family(d)
    parse, _fns = _gateway_parse()
    raws = [{"apps": _ROWS}, {"apps": {}}, {"apps": []}, None]
    agent = _agent_validate(raws, fam)
    for raw, a in zip(raws, agent):
        gw_entries = sorted(map(list, parse({**d, "ontology": raw} if raw is not None else {k: v for k, v in d.items() if k != "ontology"})
                                ["onto_entries"]))
        assert gw_entries == a["entries"], (raw, gw_entries, a["entries"])
    assert agent[0]["entries"] == [["heax-kooremapper_mcp", "list_tasks"], ["heax-step_forge", "onto_search"]], agent[0]
    assert {x["app"] for x in agent[0]["dropped"]} == set(_ROWS) - {"heax-step_forge", "heax-kooremapper_mcp"}, agent[0]["dropped"]


def test_ontology_를_더해도_입구가_없으면_게이트웨이_검색이_읽는_것은_같다():
    """게이트웨이 검색은 ontology 에서 입구 쌍(onto_entries)만 읽는다 — 추적 기본값에는 입구가 없어 칸이 있든 없든 읽은 값이 바이트까지 같다(순위 그대로).
    lookup(onto_lookup)은 온톨로지 조회 도구와 search_tools 의 object 인자만 읽는다(PLAN §12 — 인자가 없으면 순위에 들지 않는다)."""
    parse, fns = _gateway_parse()
    d = _load()
    bare = {k: v for k, v in d.items() if k != "ontology"}
    drop = lambda v: {k: x for k, x in v.items() if k != "onto_lookup"}  # noqa: E731
    assert repr(drop(parse(d))) == repr(drop(parse(bare))) and parse(d)["onto_entries"] == frozenset()
    assert parse(bare)["onto_lookup"] == () and parse(d)["onto_facts"] == parse(bare)["onto_facts"] == (60, 4000)
    readers = [k for k, body in fns.items() if '"ontology"' in body and k not in ("_onto_entries", "_onto_lookup_rows", "_onto_facts")]
    assert not readers, f"게이트웨이 {readers} 가 ontology 칸을 _onto_entries · _onto_lookup_rows · _onto_facts 밖에서 읽는다"


def test_ontology_lookup_꼴():
    """요청 OL-3 · OF-32 — 앱 줄(apps)이 아니라 옆 칸이다. 키는 게이트웨이 백엔드 키, tool 은 원래 이름, args 의 틀은 네 칸만, types 는 고를 칸(OF-35).
    허브 가족 형제는 key 로 다시 풀고(UUID 가 허브마다 다르다) 정본 자신은 싣지 않는다(정본 id 는 ontology_lookup 이 이미 준다).
    앱 값은 줄 하나 또는 줄의 목록(OL-6 · HP-82) — 목록 안의 줄도 같은 꼴이고, 틀은 안쪽 글(conditions 의 value)까지 센다."""
    d = _load()
    lk = d["ontology"]["lookup"]
    assert lk and isinstance(lk, dict)
    for key, val in lk.items():
        assert re.fullmatch(r"[a-z0-9][a-z0-9_.-]{0,79}", key) and key != d["canonical"]["app"], key
        assert isinstance(val, dict) or (isinstance(val, list) and val), (key, val)
        for row in _lookup_rows(val):
            _lookup_row_shape(d, key, row)
    sib = {k for k, a in d["apps"].items() if a["role"] == "sibling"}
    assert sib <= set(lk), f"형제 허브 {sorted(sib - set(lk))} 가 lookup 에 없다 — 형제는 key 로 다시 푼다"
    assert lk["heax-step_forge"]["args"].get("resolve") is True, "StepForge 는 판정(resolve)을 받는다 — 목록 첫 줄을 고르지 않는다(OF-34)"


def _lookup_row_shape(d: dict, key: str, row) -> None:
    """lookup 줄 하나의 꼴 — 게이트웨이 _onto_lookup_rows 가 버리지 않을 꼴(틀린 줄은 게이트웨이가 조용히 버려 next 가 빈다 — 여기서 막는다)."""
    assert isinstance(row, dict) and set(row) <= LOOKUP_FIELDS and {"tool", "args"} <= set(row), (key, row)
    assert re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,120}", row["tool"]) and isinstance(row["args"], dict) and row["args"], key
    slots = _deep_slots(row["args"])
    assert slots and slots <= {"type_slug", "key", "name", "object_id"}, (key, slots)
    if "_doc" in row:
        assert isinstance(row["_doc"], str) and 0 < len(row["_doc"].strip()) <= 200, (key, row["_doc"])
    if "types" in row:
        # 정본 어휘표에 없는 slug(mechanism · plm_model_code …)도 된다 — type 인자로 그 slug 를 직접 준 조회에 맞는다(게이트웨이 _onto_pick ·
        # _onto_lookup_rows 와 같은 꼴, docs/request-1125 HPO-1). 어휘표 types 에 든 slug 는 적어도 하나 — 낱말 조회에도 맞게.
        assert row["types"] and all(re.fullmatch(r"[a-z0-9_]{1,80}", t) for t in row["types"]), (key, row["types"])
        assert set(row["types"]) & set(d["types"].values()), (key, row["types"])


def test_ontology_lookup_은_에이전트_서버가_읽지_않는다():
    """웹 챗은 lookup 을 보지 않는다(OF-14 ④ · OF-32) — 칸이 있든 없든 에이전트 서버 onto_links.validate 의 읽기가 같다(형제 리포의 실제 코드)."""
    d = _load()
    bare = {k: v for k, v in d["ontology"].items() if k != "lookup"}
    with_lookup, without = _agent_validate([d["ontology"], bare], _family(d))
    assert with_lookup == without and with_lookup["dropped"] == [], (with_lookup, without)


def test_ontology_lookup_을_게이트웨이가_같은_차례로_읽는다():
    parse, _fns = _gateway_parse()
    d = _load()
    rows = parse(d)["onto_lookup"]
    want = [(k, r["tool"], r["args"], tuple(r["types"]) if r.get("types") else None)
            for k, v in d["ontology"]["lookup"].items() for r in _lookup_rows(v)]
    # 목록 줄(OL-6)을 못 받는 앞 판 게이트웨이면 FailureTrace 줄이 통째로 빠져 여기서 붉다 — 이 표와 게이트웨이를 같은 판으로 받는다.
    assert [tuple(r) for r in rows] == want, "어휘표 차례 그대로 · 목록 줄도 차례대로 · 한 줄도 버리지 않는다"



def test_HPO1_HPO4_HP82_운영_박스_덧씌우기에서_옮긴_줄():
    """cae00 박스 덧씌우기(core_vocab.local.json)에만 있던 값을 저장소로 옮긴다(docs/request-1125 HPO-1 · HPO-4 · HP-82) — 들어오면 운영 쪽이 박스
    파일의 그 줄을 걷는다. 고장모드 key 의 다음 호출 7줄 · 과제코드 9줄(요청서의 확인 수)이 기본 표만으로 나온다."""
    d = _load()
    assert d["apps"]["mountsoldatahub"] == {"role": "sibling", "label": "실장솔루션 Datahub"}
    assert d["apps"]["ncdevdatahub"] == {"role": "sibling", "label": "NC개발팀 Datahub"}
    assert d["types"]["부품"] == "part"
    lk = d["ontology"]["lookup"]
    assert lk["odb-hub"] == {"tool": "find_job", "args": {"query": "{key}"}, "types": ["plm_project", "plm_task", "plm_model_code"]}
    assert lk["fmea"]["tool"] == "find_cases_by_hub_name_tool" and lk["fmea"]["args"] == {"names": "{key}"}
    assert lk["arp"] == {"tool": "list_analyses", "args": {"model": "{key}"}, "types": ["plm_project", "plm_task", "plm_model_code"]}
    takes = lambda slug: [k for k, v in lk.items() if any("types" not in r or slug in r["types"] for r in _lookup_rows(v))]  # noqa: E731
    assert len(takes("failure_mode")) == 7 and len(takes("plm_task")) == 9, (takes("failure_mode"), takes("plm_task"))


def test_HP82_FailureTrace_는_부품이면_결함_목록_줄까지():
    """docs/request-1125 HP-82 ② — 요청서가 적은 두 줄 그대로. 첫 줄은 종전 사전 줄과 같아(부품이 아닌 개체의 FailureTrace 다음 호출은 그대로) 둘째 줄만
    부품(part) 개체에 더 선다 — conditions 안 '{key}' 는 게이트웨이 OL-6 이 채운다."""
    ft = _load()["ontology"]["lookup"]["failuretrace"]
    assert ft == [
        {"tool": "object_resolve", "args": {"type_slug": "{type_slug}", "name": "{key}"}},
        {"tool": "objects_list", "types": ["part"],
         "args": {"type_slug": "pd_defect", "limit": 20, "conditions": [{"field": "ref.part.key", "op": "eq", "value": "{key}"}]},
         "_doc": "그 부품의 PLM 결함 — 수는 total, 묶음은 objects_summary"},
    ]


def test_HP82_게이트웨이가_부품이면_두_줄_아니면_첫_줄만_채운다():
    """형제 리포 게이트웨이의 실제 틀 채우기(_onto_slots · _onto_fill_deep)로 FailureTrace 줄을 채운다 — 부품 개체면 두 줄이고 conditions 안 value 가
    그 부품 key, 과제 개체면 첫 줄만(줄의 types 거르기는 _onto_next 의 규칙 — 여기서 같은 규칙으로 고른다). 게이트웨이가 OL-6 앞 판이면 함수가 없어 붉다."""
    p = GW / "gateway.py"
    if not p.exists():
        pytest.skip(f"형제 리포 HWAXMcpGateway 가 없다: {p}")
    src = p.read_text(encoding="utf-8")
    top = {n.name: n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef)}
    assert {"_onto_slots", "_onto_fill", "_onto_fill_deep"} <= set(top), "게이트웨이가 OL-6(목록 · 안쪽 칸 채우기) 앞 판이다"
    slot_re = next(n for n in ast.parse(src).body if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "_ONTO_SLOT" for t in n.targets))
    ns: dict = {"re": re}
    exec(compile(ast.get_source_segment(src, slot_re), "gateway:_ONTO_SLOT", "exec"), ns)  # noqa: S102 — 형제 리포 원문
    for name in ("_onto_fill", "_onto_slots", "_onto_fill_deep"):
        exec(compile(ast.get_source_segment(src, top[name]), f"gateway:{name}", "exec"), ns)  # noqa: S102
    ft = _lookup_rows(_load()["ontology"]["lookup"]["failuretrace"])

    def fill(obj):
        return [{"tool": r["tool"], "args": {k: ns["_onto_fill_deep"](v, obj) for k, v in r["args"].items()}}
                for r in ft if not r.get("types") or obj["type_slug"] in r["types"]]

    part = {"type_slug": "part", "key": "PRT-SHIELD_CAN", "name": "실드캔", "object_id": "u-1"}
    assert fill(part) == [
        {"tool": "object_resolve", "args": {"type_slug": "part", "name": "PRT-SHIELD_CAN"}},
        {"tool": "objects_list", "args": {"type_slug": "pd_defect", "limit": 20,
                                          "conditions": [{"field": "ref.part.key", "op": "eq", "value": "PRT-SHIELD_CAN"}]}},
    ]
    task = {"type_slug": "plm_task", "key": "TASK-A", "name": "과제", "object_id": "u-2"}
    assert fill(task) == [{"tool": "object_resolve", "args": {"type_slug": "plm_task", "name": "TASK-A"}}], "types [part] 줄은 부품에만"
    assert all(ns["_onto_slots"](r["args"]) == {"type_slug", "key"} or ns["_onto_slots"](r["args"]) == {"key"} for r in ft), \
        "안쪽 '{key}' 를 게이트웨이가 센다 — key 없는 개체면 그 줄을 부르지 않는다"
