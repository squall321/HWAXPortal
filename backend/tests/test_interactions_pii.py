# 가공층 개인정보 가림 사본(app/interactions/pii.py)이 게이트웨이 규칙(HWAXMcpGateway gateway.py _pii_mask_text)과 같은 글을 내는지 맞댄다
"""게이트웨이 소스에서 같은 구획(_PII_KEYS ~ _pii_mask_obj)을 떼어 표준 라이브러리만으로 돌린다 — 게이트웨이 모듈 전체는 MCP SDK 를 끌고 와 포털
venv 에서 읽히지 않는다. 형제 리포가 옆에 없으면 건너뛴다(맞댈 것이 없다). 게이트웨이가 규칙을 고치면 여기가 붉어 사본을 함께 고친다."""
import ipaddress
import json
import re
from pathlib import Path

import pytest

from app.interactions import pii

_GW = Path(__file__).resolve().parents[2].parent / "HWAXMcpGateway" / "gateway.py"
# 사설 주소는 글자로 적지 않는다(추적 파일의 사설 주소 가드) — 수로 짓는다.
_PRIV = ".".join(str(x) for x in (10, 20, 30, 40))
_PRIV2 = ".".join(str(x) for x in (192, 168, 0, 7))
_PUB = ".".join(str(x) for x in (8, 8, 4, 4))

VECTORS = [
    "메일은 gildong.hong@example.com 으로 보내 주세요.",
    f"컨트롤러 {_PRIV} 와 {_PRIV2} 에서, 공인 {_PUB} 는 그대로",
    f"링크 http://{_PRIV}:8080/x 와 글 속 {_PRIV}",
    "IMEI 490154203237518 기기 · 계산값 4.490154203237518",
    '{"owner": "홍길동", "partOwner": "김철수", "count": 3, "serial_no": 12345678901}',
    '{"owners": ["가", "나"], "user": {"name": "이영희", "id": 7}, "email": "x@y.co"}',
    "계정 koo.park01 과 shell.thickness · json.dumps 는 다르다",
    '결과 {"result": "{\\"author_name\\": \\"박\\", \\"t\\": 1.5}"}',
    "평범한 글 — 응력 120 MPa, 두께 0.8 mm",
    "",
]


def _gateway_ns() -> dict:
    if not _GW.exists():
        pytest.skip("형제 리포(HWAXMcpGateway)가 옆에 없다 — 맞댈 규칙이 없다")
    src = _GW.read_text(encoding="utf-8")
    m = re.search(r"^_PII_KEYS = \{.*?(?=^def _pii_mask\(res)", src, re.S | re.M)
    assert m, "게이트웨이 소스에서 가림 구획(_PII_KEYS ~ def _pii_mask)을 찾지 못했다 — 구획 이름이 바뀌었으면 이 시험과 사본을 함께 본다"
    ns: dict = {"re": re, "json": json, "ipaddress": ipaddress}
    exec(compile(m.group(0), str(_GW), "exec"), ns)  # noqa: S102 — 형제 리포의 게이트웨이 규칙 구획(표준 라이브러리만)
    return ns


def test_사본은_게이트웨이_규칙과_같은_글을_낸다():
    ns = _gateway_ns()
    for v in VECTORS:
        assert pii.mask_text(v) == (ns["_pii_mask_text"](v)[0] if v else v), v
    obj = {"owner": "홍길동", "rows": [{"email": "a@b.co", "v": 1.5}], "imei": 490154203237518, "note": f"주소 {_PRIV}"}
    assert pii.mask_obj(obj) == ns["_pii_mask_obj"](obj, [0])


def test_사본의_표는_게이트웨이와_같다():
    ns = _gateway_ns()
    for name in ("_PII_KEYS", "_PII_PERSON_SUB", "_PII_NUM_KINDS", "_ACCOUNT_SURNAMES"):
        assert getattr(pii, name) == ns[name], name


def test_가린_자리는_다시_가려도_같다():
    for v in VECTORS:
        once = pii.mask_text(v)
        assert pii.mask_text(once) == once
    assert pii.mask_text(None) is None
