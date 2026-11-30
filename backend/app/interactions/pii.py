# 개인정보 가림 — 게이트웨이 나가는 응답 가림(HWAXMcpGateway gateway.py `_pii_mask_text` · HG-20 ~ HG-22)의 규칙을 그대로 옮긴 사본(가공층 M5 · 내보내기가 쓴다)
"""상호작용 가공층(docs/interaction-data PLAN 4-3 ①)은 원장의 글을 이 규칙으로 한 번 더 가린 뒤에만 요지 · 분류 · 임베딩 · 집계 · 내보내기에 쓴다.

왜 사본인가 — 포털 컨테이너는 게이트웨이 리포를 보지 못하고(바인드는 이 리포 하나다), 게이트웨이 모듈은 MCP SDK 를 끌고 와 포털 venv 에서 읽히지
않는다. 그래서 규칙 글자를 그대로 옮기고, 시험(tests/test_interactions_pii.py)이 형제 리포의 게이트웨이 소스에서 같은 구획을 떼어 돌려 같은 입력에
같은 글이 나오는지 맞댄다 — 게이트웨이가 규칙을 고치면 그 시험이 붉어 이 사본을 함께 고치게 한다(어긋날 곳을 숨기지 않는다).

아래 `_PII_KEYS` 부터 `_pii_mask_obj` 까지가 게이트웨이 구획 그대로다(가린 수를 세는 `_PII_STAT` 만 뺐다). 쓰는 쪽은 mask_text · mask_obj 다.
비밀(토큰 · 키)은 이 규칙이 아니라 원장에 넣을 때 redact.py 가 이미 지웠다."""
from __future__ import annotations

import ipaddress
import json
import re

_PII_KEYS = {
    "이름": ("author", "author_name", "writer", "writer_name", "username", "user_name", "nickname", "screen_name", "detector",
           "detector_name", "detected_by", "inspector", "inspector_name", "reporter", "reporter_name", "worker_name",
           "작성자", "검출자", "작업자", "보고자",
           # 담당자 칸(HG-22)
           "owner", "owner_name", "part_owner", "part_owner_name", "submitter", "submitter_name", "submitted_by", "assignee",
           "assignee_name", "assigned_to"),
    "계정": ("author_id", "account_id", "account_name", "handle", "user_handle", "user", "user_id", "owner_id", "submitter_id",
           "assignee_id"),
    "메일": ("email", "e_mail", "email_address"),
    "일련번호": ("serial", "serial_no", "serial_number", "sn"),
    "IMEI": ("imei", "imei1", "imei2", "meid"),          # 칸 이름의 낱말에 imei · meid 가 들어도 같다(device_imei · deviceIMEI)
}
_KEY_SEP_RX = re.compile(r"[\s_-]")
_PII_KEY_KIND = {_KEY_SEP_RX.sub("", k).lower(): kind for kind, ks in _PII_KEYS.items() for k in ks}
_PII_PERSON_SUB = {"name": "이름", "displayname": "이름", "fullname": "이름", "realname": "이름", "login": "계정"}
_PII_NUM_KINDS = ("일련번호", "IMEI")          # 따옴표 없는 수(8자리 이상)도 가리는 종류
_KEY_WORD_RX = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+")      # 칸 이름의 낱말 — deviceIMEI → device · IMEI, timeInterval → time · Interval
# 칸 이름 후보 — 표의 이름(밑줄 자리에 밑줄 · 하이픈 · 빈칸이 오거나 없고, 대소문자 무시, 복수 s)과 imei · meid 를 품은 칸. 가릴지는
# _pii_key_kind 가 가른다. 모든 칸을 훑는 꼴보다 서너 배 빠르다(StepForge 출력 1,800만 자에서 2.4초 → 0.66초).
_PII_KEY_RX = re.compile(r'"((?:' + "|".join(sorted({re.escape(k).replace("_", r"[_\-\s]?") for ks in _PII_KEYS.values() for k in ks},
                                                     key=len, reverse=True))
                         + r')s?|[^"\\]*(?:imei|meid)[^"\\]*)"\s*:\s*', re.I)
_JSON_TOK_RX = re.compile(r'\s*(?:("(?:[^"\\]|\\.)*")|(-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)|(true|false|null)|([\[\]{}:,]))')
_JSON_STR_RX = re.compile(r'"[^"\\]*(?:\\.[^"\\]*)*"')
_JSON_KEY_BEFORE_RX = re.compile(r'"(?:[^"\\]|\\.)*"\s*:\s*\Z')       # 바로 앞이 `"칸":` 이면 따옴표 없는 JSON 수다
# 앞 거르개에 덧붙이는 JSON 이스케이프 머리 — `\n` · `\t` … 와 `\uXXXX` 바로 뒤는 글 머리다.
_ESC_HEAD = r"|(?<=\\[nrtbf])|(?<=\\u[0-9a-fA-F]{4})"
# 꼴의 거르개는 ASCII 만 본다 — `\w` 는 한글도 넣어 `…481입니다` · `…@x.com으로` · 사설 주소 바로 뒤의 `에서` 처럼 조사가 붙은 것을 놓친다.
# 맨 앞의 한 글자 앞보기(`(?=\d)` …)는 속도만 — 그 글자로 시작하지 않는 자리에서 뒤보기 셋을 재지 않는다(1,800만 자에서 꼴마다 2 ~ 6할 준다).
# IMEI — 소수점에 붙은 숫자열은 아니다(앞 `4.` · 뒤 `.5`, 지수 'e' 는 글자라 걸린다). 문장 끝 마침표 · 말줄임표 뒤는 그대로 가린다.
_IMEI_RX = re.compile(r"(?=\d)(?:(?<![A-Za-z0-9_-])" + _ESC_HEAD + r")(?<!\d\.)(\d{2}[- ]?\d{6}[- ]?\d{6}[- ]?\d)(?![A-Za-z0-9_-]|\.\d)")
_EMAIL_RX = re.compile(r"(?=[A-Za-z0-9_.%+-])(?:(?<![A-Za-z0-9_.%+\\-])" + _ESC_HEAD + r")[A-Za-z0-9_.%+-]+@(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,}"
                       r"(?![A-Za-z0-9_-]|\.[A-Za-z0-9])")
_IPV4_RX = re.compile(r"(?=\d)(?:(?<![A-Za-z0-9_])" + _ESC_HEAD + r")(?<!\d\.)(\d{1,3}(?:\.\d{1,3}){3})(?![A-Za-z0-9_]|\.\d)")
# 사내 계정 꼴 — 이름.성(+숫자, gildong.hong · koo.park01). 끝 마디가 성씨 로마자일 때만 계정으로 본다 — 영문.영문 꼴만으로는 설정 경로
# (shell.thickness) · 코드(json.dumps) · 파일 이름과 가를 수 없었다(dev 말뭉치 4,500만 자에서 533건이 모두 오탐, 참 0). 성씨로 재면 리포
# 열셋의 코드 · 문서 · JSON 84억 자에서 5,676건이 걸렸고 계정이 아닌 것은 코드 old.lim 2건이었다(10-30). 코드 · 파일 끝과 겹치는 성(min ·
# ok · so · go · ko · do · jo · ra · in · won · sin · ma · mo · ha)과 rho · back · you 는 뺐다 — 그 성의 계정은 칸 이름으로만 걸린다.
_ACCOUNT_SURNAMES = (  # noqa: SIM905 — 게이트웨이 글자 그대로(시험이 값을 맞댄다)
    "kim gim lee yi rhee park pak bak choi choe jung jeong chung kang gang cho yoon yun youn jang chang lim rim im yim han oh seo "
    "suh shin kwon gwon hwang ahn an song jeon jun chun cheon hong yoo yu ryu koh moon mun yang son sohn bae baek paik heo hur noh roh "
    "nam sim shim kwak sung seong cha joo ju choo chu woo koo goo gu na jin ji eom chae bang kong gong hyun ham byun byeon yeom yeo "
    "seok sun seon seol gil yeon pyo myung ban wang geum keum yook yuk maeng tak kook guk eun pyeon yong kyung bong hwangbo namgung "
    "jegal sunwoo").split()
_ACCOUNT_RX = re.compile(r"(?=[a-z])(?:(?<![A-Za-z0-9_.\\/-])" + _ESC_HEAD + r")(?!(?:self|this|cls)\.)[a-z]{2,}\.(?:"
                         + "|".join(sorted(_ACCOUNT_SURNAMES, key=len, reverse=True))
                         + r")\d{0,4}(?![A-Za-z0-9_\\/-]|\.[A-Za-z0-9]|:[A-Za-z0-9]|\()")
# 10/8 · 172.16/12 · 192.168/16 — 점 찍은 주소 글자로 적지 않는다(추적 파일 사설 주소 가드 test_provision_urls 가 줄을 센다).
_PRIVATE_NETS = tuple(ipaddress.IPv4Network(n) for n in ((10 << 24, 8), ((172 << 24) | (16 << 16), 12), ((192 << 24) | (168 << 16), 16)))


def _luhn_ok(digits: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = int(ch)
        if i % 2:
            d = d * 2 - 9 if d > 4 else d * 2
        total += d
    return total % 10 == 0


def _pii_value_ok(kind: str, value: str) -> bool:
    """가릴 값인가 — 비었거나(이름이 없다) 일련번호 칸의 짧은 값(차례 번호)은 그대로 둔다."""
    v = value.strip()
    return bool(v) and (kind not in ("일련번호", "IMEI") or len(v) >= 6)


def _pii_key_kind(key: str) -> str | None:
    """칸 이름의 가림 종류(없으면 None). 대소문자 · 밑줄 · 하이픈 · 복수(owners)를 가리지 않는다. IMEI 는 낱말로 본다 — 글자로만 보면
    timeInterval · frameId 같은 계산 칸이 imei · meid 를 품는다."""
    k = _KEY_SEP_RX.sub("", key).lower()
    kind = _PII_KEY_KIND.get(k)
    if kind is None and len(k) > 3 and k.endswith("s"):          # sns 는 일련번호 sn 의 복수가 아니다(셋이라 빠진다)
        kind = _PII_KEY_KIND.get(k[:-1])
    if kind is None and ("imei" in k or "meid" in k) and any(
            w.lower() in ("imei", "meid", "imeis", "meids") for w in _KEY_WORD_RX.findall(key)):
        kind = "IMEI"
    return kind


def _pii_sub_kind(key: str, kind: str | None) -> str | None:
    """그릇 안 칸의 가림 종류 — 그 칸의 이름이 먼저고, 사람 칸(이름 · 계정)의 객체면 name · display_name 같은 이름 칸도 가린다."""
    return _pii_key_kind(key) or (_PII_PERSON_SUB.get(_KEY_SEP_RX.sub("", key).lower()) if kind in ("이름", "계정") else None)


def _pii_json_value(text: str, pos: int, kind: str | None, edits: list) -> int | None:
    """text[pos:] 의 JSON 값 하나를 읽고 끝 자리를 돌려준다(JSON 이 아니면 None). 가릴 토큰은 edits 에 (시작, 끝, 바꿀 글)로 모은다.
    kind 는 이 값을 쥔 칸의 가림 종류다 — 목록은 원소가 이어받고(owners: [...]), 객체는 안의 칸을 _pii_sub_kind 로 본다."""
    m = _JSON_TOK_RX.match(text, pos)
    if m is None:
        return None
    s, num, lit, p = m.groups()
    if s is not None or num is not None:
        if kind and (_pii_value_ok(kind, s[1:-1]) if s is not None else kind in _PII_NUM_KINDS and num.isdigit() and len(num) >= 8):
            g = 1 if s is not None else 2
            edits.append((m.start(g), m.end(g), f'"[가림:{kind}]"'))       # 수도 따옴표를 씌워 JSON 을 지킨다
        return m.end()
    if lit is not None:
        return m.end()
    if p not in ("[", "{"):
        return None
    close, pos = ("]" if p == "[" else "}"), m.end()
    m = _JSON_TOK_RX.match(text, pos)
    if m is not None and m.group(4) == close:          # 빈 그릇
        return m.end()
    while True:
        if p == "[":
            pos = _pii_json_value(text, pos, kind, edits)
        else:
            mk = _JSON_TOK_RX.match(text, pos)
            mc = _JSON_TOK_RX.match(text, mk.end()) if mk is not None and mk.group(1) is not None else None
            if mc is None or mc.group(4) != ":":
                return None
            pos = _pii_json_value(text, mc.end(), _pii_sub_kind(mk.group(1)[1:-1], kind), edits)
        m = None if pos is None else _JSON_TOK_RX.match(text, pos)
        if m is None or m.group(4) not in (",", close):
            return None
        if m.group(4) == close:
            return m.end()
        pos = m.end()


def _pii_mask_keys(text: str) -> tuple[str, int]:
    """칸 이름으로 가린다 — 값이 그릇이면 끝까지 읽어 목록 원소 · 사람 객체의 이름 칸을 함께 가리고, 그 안의 칸은 다시 보지 않는다.
    JSON 으로 못 읽는 값(따옴표 없는 글 · 잘린 그릇)은 건너뛴다 — 그릇이 깨졌으면 안의 칸을 하나씩 본다."""
    edits, done = [], 0
    for m in _PII_KEY_RX.finditer(text):
        if m.start() < done:
            continue
        kind = _pii_key_kind(m.group(1))
        if kind is None:
            continue
        mark = len(edits)
        try:
            end = _pii_json_value(text, m.end(), kind, edits)
        except RecursionError:
            end = None
        if end is None:
            del edits[mark:]
        elif text[m.end():m.end() + 1] in ("[", "{"):
            done = end
    if not edits:
        return text, 0
    parts, at = [], 0
    for s, e, rep in edits:
        parts += (text[at:s], rep)
        at = e
    parts.append(text[at:])
    return "".join(parts), len(edits)


def _pii_json_doc(s: str) -> bool:
    """s 가 JSON 문서(객체 · 목록)인가 — 그러면 따옴표 밖의 수는 모두 JSON 수다."""
    if not s.lstrip().startswith(("{", "[")):
        return False
    try:
        json.JSONDecoder(strict=False).decode(s)
    except ValueError:
        return False
    return True


# 가림 예외 주소 바로 앞 — 링크의 머리(http:// · https://, JSON 이 빗금을 \/ 로 적은 꼴까지)일 때만 그 주소를 그대로 둔다(HG-29).
_URL_HOST_BEFORE_RX = re.compile(r"https?:(?:\\?/){2}\Z", re.I)


def _pii_mask_text(text: str, keep: frozenset = frozenset()) -> tuple[str, int]:
    """keep — 선언 백엔드의 가림 예외 주소(사설 IPv4 글자, HWAXPortal docs/siren-delib HG-29). 그 주소가 링크의 호스트로 올 때만 가리지 않는다 —
    같은 주소가 글 속에 따로 오거나 다른 사설 주소는 그대로 가린다."""
    out, n = _pii_mask_keys(text)
    doc = None          # JSON 문서면 [문자열 토큰 훑개, 지금 토큰 자리] — IMEI 꼴 후보가 나올 때 한 번만 잰다

    def _bare_number(s: str, at: int) -> bool:
        """at 이 따옴표 없는 JSON 수인가 — 칸 이름 길이 IMEI 칸의 수는 이미 가렸으니, 남은 것은 계산 결과의 수다(HG-21).
        JSON 문서면 따옴표 밖인지로, 아니면(글 속 JSON 조각) 바로 앞이 `"칸":` 인지로 본다. 부르는 차례가 앞에서 뒤라 훑개는 한 번만 돈다."""
        nonlocal doc
        if doc is None:
            doc = [_JSON_STR_RX.finditer(s), (-1, -1)] if _pii_json_doc(s) else False
        if not doc:
            return _JSON_KEY_BEFORE_RX.search(s, max(0, at - 200), at) is not None
        span = doc[1]
        while span[1] <= at:
            nxt = next(doc[0], None)
            span = nxt.span() if nxt is not None else (len(s) + 1, len(s) + 1)
        doc[1] = span
        return not span[0] <= at < span[1]

    def _imei(m):
        nonlocal n
        digits = re.sub(r"\D", "", m.group(1))
        if len(digits) != 15 or not _luhn_ok(digits) or _bare_number(m.string, m.start()):
            return m.group(0)
        n += 1
        return "[가림:IMEI]"

    def _email(m):
        nonlocal n
        n += 1
        return "[가림:메일]"

    def _ip(m):
        nonlocal n
        try:
            ip = ipaddress.IPv4Address(m.group(1))
        except ValueError:                       # 255 를 넘는 칸 · 앞자리 0 — IPv4 가 아니다
            return m.group(0)
        if not any(ip in net for net in _PRIVATE_NETS):
            return m.group(0)
        if keep and str(ip) in keep and _URL_HOST_BEFORE_RX.search(m.string, max(0, m.start() - 12), m.start()):
            return m.group(0)
        n += 1
        return "[가림:IP]"

    def _account(m):
        nonlocal n
        n += 1
        return "[가림:계정]"
    out = _IMEI_RX.sub(_imei, out)
    out = _EMAIL_RX.sub(_email, out)
    out = _IPV4_RX.sub(_ip, out)
    out = _ACCOUNT_RX.sub(_account, out)
    return out, n


def _pii_mask_obj(v, n: list, kind: str | None = None, keep: frozenset = frozenset()):
    """structuredContent 의 가림 — 글 길(_pii_mask_text)과 같은 규칙이다. kind 는 이 값을 쥔 칸의 가림 종류다(목록 원소가 잇는다)."""
    if isinstance(v, dict):
        return {k: _pii_mask_obj(x, n, _pii_sub_kind(str(k), kind), keep) for k, x in v.items()}
    if isinstance(v, list):
        return [_pii_mask_obj(x, n, kind, keep) for x in v]
    if isinstance(v, str):
        if kind and _pii_value_ok(kind, v):
            n[0] += 1
            return f"[가림:{kind}]"
        t, k = _pii_mask_text(v, keep)
        n[0] += k
        return t
    if kind in _PII_NUM_KINDS and isinstance(v, int) and not isinstance(v, bool) and v >= 0 and len(str(v)) >= 8:
        n[0] += 1
        return f"[가림:{kind}]"
    return v


def mask_text(text: str | None) -> str | None:
    """글 하나를 가린다 — 게이트웨이와 같은 규칙(칸 이름 · IMEI · 메일 · 사설 IPv4 · 사내 계정 꼴). None · 빈 글은 그대로."""
    if not text:
        return text
    return _pii_mask_text(text)[0]


def mask_obj(value):
    """JSON 값 하나를 가린다(structuredContent 길 — 칸 이름 종류를 목록 원소 · 사람 객체가 잇는다)."""
    return _pii_mask_obj(value, [0])
