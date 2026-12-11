# 이용 통계의 날마다 접는 표(usage_daily · usage_actor_daily) — 포털 원장 · 정문 로그 · 게이트웨이 · 에이전트 서버를 KST 날로 접어 둔다(docs/ops-dashboard M2)
"""M1 은 원장을 읽을 때 센다. 그런데 사라지는 원천이 있고(만료 PAT · 지운 대화 · 정문 로그 14일) 포털이 열 수 없는 원천이 있다(게이트웨이 감사 ·
에이전트 서버 잡 원장). 그래서 날마다 접어 감사 원장 파일(agent_audit.sqlite — 이미 등록된 자료 칸 · 이미 백업된다) 안의 표에 둔다(PLAN §2.4).

표.
  · usage_daily(day, source, metric, dims, value) — 날 × 원천 × 지표 × 칸(JSON, 열쇠 정렬)마다 수. 사람(이메일)은 싣지 않는다.
  · usage_actor_daily(day, email, source, n, affiliation) — 날 × 사람 × 갈래마다 수와 그때의 소속. 관리자만 읽는다 · 400일 뒤 지운다(OD-4).
  · usage_fold(day, source, folded_at, final, ex, note) — 접은 기록. day='*' 는 그 원천의 마지막 시도(note 가 실패 까닭)다.
  · usage_llm_daily(day, email, kind, model, calls, unknown, tokens_in, tokens_out, cache_read, affiliation, cache_write, cache_write_1h) — 에이전트 서버가 센 사람별 LLM 토큰(사용자
    결정 2026-11-22 · OD-53). 관리자만 읽는다 · 400일 뒤 지운다. 이메일 칸이 빈 줄은 사람이 없는 일(시스템)이다.

원천(source).
  · portal — 접속 · 감사 원장의 사람 줄(login · chat · tile)과 사라지는 수(날마다 새 대화 · 낸 PAT).
  · snapshot — 오늘의 '지금 상태'(살아 있는 PAT · 외부 연결 · 계정 · 개별 허가). 오늘 날에만 적는다 — 지난 날은 다시 셀 수 없다.
  · nginx — 정문 접근 로그의 서비스별 요청 · 사람(로그인 연결 ID 로 잇는다 — 귀속이지 증명이 아니다).
  · gateway — 게이트웨이 창구 POST /usage-rollup(MCP 도구 호출 · 인증 실패 · 사람별 호출 수 · RA 초안). 호출자가 빈 엔진 호출의 '누구의 일'(감사 전용
    머리 — 검증하지 않은 주장, OD-52)은 사람 줄의 갈래 mcp-for-<via> · ra-for 로 따로 잇는다.
  · agent — 에이전트 서버 창구 POST /usage-rollup(MCP 심의 잡 · 사람별 LLM 토큰).

언제.
  · 오늘은 돌 때마다 다시 접는다(아직 안 끝난 날 — final 0). 끝난 날은 사흘 동안 날마다 한 번 다시 접고(끝난 날 + 앞 이틀 — 늦게 끝난 잡 · 실행이
    든다) 사흘째에 닫는다(final 1). 닫힌 날은 다시 접지 않는다 — 그 뒤에 지워진 대화 · PAT · 정문 로그가 수를 줄이지 않는다.
  · 기록이 없는 날은 원천의 첫 날부터(400일 안에서) 채운다 — 기동 때 밀린 날이 그렇게 채워진다. 같은 날을 다시 접어도 같은 줄이다(지우고 넣는다).
  · 뺄 계정(USAGE_EXCLUDE_ACCOUNTS)은 접을 때 뺀다(usage_daily 는 사람을 싣지 않아 읽을 때 뺄 수 없다). 게이트웨이 · 에이전트 서버는 그쪽 원장이
    무기한이라 목록이 바뀌면 닫힌 날도 다시 접는다. 포털 · 정문 쪽은 닫힌 날을 다시 세지 않는다(사라진 줄을 잃는다). 사람 줄은 읽을 때 뺀다.

실패. 접기는 요청과 떨어진 백그라운드 작업이다 — 원천 하나가 실패해도(게이트웨이가 낡았다 · 닿지 않는다) 다른 원천은 접고, 포털 기동 · 요청을 막지
않는다. 실패 까닭은 usage_fold 의 day='*' 줄과 로그에 남고 화면이 보인다. sqlite 일은 이벤트 루프 밖(스레드)에서, 제 연결로 한다 — 감사 쓰기의 연결 ·
파이썬 잠금을 빌리지 않고, 쓰는 트랜잭션은 날 하나씩 짧게 연다.
"""
from __future__ import annotations

import asyncio
import bisect
import contextlib
import gzip
import json
import logging
import sqlite3
import time
import zlib
from collections import defaultdict
from contextlib import closing
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

import httpx

from app.auth.cookies import UID_MAX_AGE
from app.auth.routes.access_history import _LINE, NGINX_KEEP_DAYS, _log_files, _service_of
from app.config import Settings
from app.usage_stats import (
    _ACCESS,
    FOLD_NOCOVER,
    KST,
    LAT_LE_MS,
    LLM_NUMS,
    MAX_DAYS,
    RA_DRAFT_TOOL,
    _day,
    _not_in,
    _ro,
    excluded_accounts,
    fingerprint,
    kst_day,
)

logger = logging.getLogger(__name__)

SOURCES = ("portal", "snapshot", "nginx", "gateway", "agent")
SETTLE_DAYS = 3                 # 끝난 날은 사흘째에 닫는다(끝난 날 + 앞 이틀 — PLAN §2.4)
RETAIN_ACTOR_DAYS = MAX_DAYS    # 사람별 줄의 보존(OD-4 — 400일)
FIRST_DELAY_S = 30.0            # 기동 뒤 첫 접기까지 — 기동을 붙들지 않는다
REMOTE_ASKS = 12                # 한 번 도는 동안 그쪽에 묻는 횟수의 위쪽(되채우기 조각 · 게이트웨이가 원장을 덜 접어 다시 묻는 것) — 남으면 다음에 잇는다
SPAN_DAYS = 60                  # 한 물음의 기간 — 400일 되채우기를 한 답으로 받지 않는다
GATEWAY_TIMEOUT_S = 90.0        # 게이트웨이의 한 물음은 20초까지 접는다(usage_rollup.BUDGET_S) — 그보다 넉넉히
AGENT_TIMEOUT_S = 60.0
REPEAT_EVERY = 24               # 같은 실패가 이어질 때 다시 적는 간격(도는 횟수)
PATH = "/usage-rollup"
NOCOVER = FOLD_NOCOVER          # 정문 로그가 그날을 덮지 않는다(회전으로 사라졌다) — 접은 기록만 두고 값은 없다
EXCLUDE_MAX_REMOTE = 200        # 게이트웨이 · 에이전트 서버 창구가 받는 뺄 계정 수의 위쪽(두 쪽 usage_rollup.EXCLUDE_MAX) — 넘기면 그쪽이 4xx 로 거절한다
# 포털 원장에서 지워지기만 하는 수 — 닫기 전 사흘 동안 다시 접을 때 앞서 접은 값보다 줄지 않게 한다(12-04 반대 검토 — 늦게 들어오는 줄은 없고 지운
# 대화 · 만료로 지운 PAT 만큼 줄기만 해, 닫힌 날의 낸 PAT 이 '사흘째까지 살아남은 PAT' 이 되고 수명 이틀 이하 PAT 은 영영 세지지 않았다).
_VANISHING = frozenset(("conversations", "conv_owners", "pat_issued"))
_NGINX_PARTIAL = frozenset(("requests", "people", "unattributed"))
# 에이전트 서버 셈 규칙의 판(그쪽 usage_rollup.RULE) — 이 판 이상을 내는 서버를 처음 만나면 접어 둔 에이전트 날을 모두 한 번 다시 접는다. 닫힌 날은
# 원래 다시 접지 않아, 규칙을 고쳐도 지난 날의 수가 그대로였다(12-04 — 위임 잡 · 이어 돈 잡을 센 닫힌 날). 그쪽 원장은 무기한이라 다시 셀 수 있다.
# 판은 그 서버의 답으로만 올린다 — 포털이 먼저 새 판으로 떠도 옛 서버의 답으로 다시 접고 '다 했다' 로 적지 않는다.
AGENT_RULE = 2

SCHEMA = (
    "CREATE TABLE IF NOT EXISTS usage_daily (day TEXT NOT NULL, source TEXT NOT NULL, metric TEXT NOT NULL, dims TEXT NOT NULL DEFAULT '',"
    " value REAL NOT NULL, PRIMARY KEY (day, source, metric, dims)) WITHOUT ROWID",
    "CREATE TABLE IF NOT EXISTS usage_actor_daily (day TEXT NOT NULL, email TEXT NOT NULL, source TEXT NOT NULL, n INTEGER NOT NULL,"
    " affiliation TEXT NOT NULL DEFAULT '', PRIMARY KEY (day, email, source)) WITHOUT ROWID",
    "CREATE TABLE IF NOT EXISTS usage_fold (day TEXT NOT NULL, source TEXT NOT NULL, folded_at INTEGER NOT NULL, final INTEGER NOT NULL,"
    " ex TEXT NOT NULL DEFAULT '', note TEXT NOT NULL DEFAULT '', PRIMARY KEY (day, source)) WITHOUT ROWID",
    "CREATE TABLE IF NOT EXISTS usage_rule (source TEXT PRIMARY KEY, rule INTEGER NOT NULL) WITHOUT ROWID",
    "CREATE TABLE IF NOT EXISTS usage_llm_daily (day TEXT NOT NULL, email TEXT NOT NULL, kind TEXT NOT NULL, model TEXT NOT NULL,"
    " calls INTEGER NOT NULL, unknown INTEGER NOT NULL, tokens_in INTEGER NOT NULL, tokens_out INTEGER NOT NULL, cache_read INTEGER NOT NULL,"
    " affiliation TEXT NOT NULL DEFAULT '', cache_write INTEGER NOT NULL DEFAULT 0, cache_write_1h INTEGER NOT NULL DEFAULT 0,"
    " PRIMARY KEY (day, email, kind, model)) WITHOUT ROWID",
)
# 나중에 더한 칸 — 그 전에 만든 표에는 열 때 붙인다(기본 0 — 그때는 세지 않았다). 캐시 쓰기 · 그중 1시간 몫(docs/chat-llm-claude CC-11).
LLM_ADDED = LLM_NUMS[5:]
_LLM_COLS = ("day", "email", "kind", "model", *LLM_NUMS, "affiliation")
# 에이전트 서버 usage_tokens.KINDS — offload 는 토큰 절감 2판(위임 · 절 초안 · 변환 · 결과에 묻기, docs/token-saving TS-16). 그 전에 접은 날의 그 몫은 other 그대로다.
# pc 는 PC 에이전트 GLM 길(PC 의 Claude Code 가 사내 LLM 으로 부른 호출 — docs/local-workspace §3.3) — 같은 규칙(그 전에 접은 날은 그대로)
LLM_KINDS = ("chat", "think", "delib", "routine", "card_review", "offload", "pc", "other")
# 원천이 쓰는 사람 줄의 갈래 — 그 원천의 날을 다시 접을 때 이 갈래만 지운다
_ACTOR_WHERE = {
    "portal": "source IN ('login', 'chat', 'tile')",
    "snapshot": "0",
    "nginx": "source = 'nginx'",
    "gateway": "(source = 'ra' OR source = 'ra-for' OR source = 'mcp' OR source LIKE 'mcp-%')",
    "agent": "source = 'delib'",
}
_REFOLD_ON_EX = {"gateway", "agent"}        # 원장이 무기한이라 뺄 계정 목록이 바뀌면 닫힌 날도 다시 접는다
_HTTP_WHY = {
    401: "공유 비밀(GATEWAY_SHARED_TOKEN)이 그쪽 것과 다르다(HTTP 401)",
    403: "그쪽이 서비스 호출로 받지 않았다(HTTP 403)",
    404: "그쪽 판이 낡았다 — 이용 통계 창구(/usage-rollup)가 없다(HTTP 404 · 업데이트 · 재기동 뒤 채워진다)",
    405: "그쪽 판이 낡았다 — 이용 통계 창구(/usage-rollup)가 없다(HTTP 405 · 업데이트 · 재기동 뒤 채워진다)",
    503: "그쪽에 공유 비밀이 없다(HTTP 503)",
}


class FoldError(Exception):
    """원천 하나를 접지 못한 까닭 — 사람이 읽는 글(비밀 · 주소는 싣지 않는다)."""


class FoldPending(FoldError):
    """그쪽에 창구가 아직 없다(HTTP 404 · 405 — 업데이트 중 그쪽이 재기동 전 옛 판이다). 까닭은 남기되(접기 상태 화면) 실패로 세지 않고 다음
    주기에 다시 접는다 — cae00 11-23 라운드에서 포털이 게이트웨이 재기동보다 먼저 접어 404 를 받고 '3번 실패 뒤' 로 적혔다."""


@dataclass
class DayFold:
    """한 날 · 한 원천의 접은 줄 — rows 는 (지표, 칸, 값), actors 는 (이메일, 갈래, 수, 그때의 소속)."""
    rows: list[tuple[str, dict, float]] = field(default_factory=list)
    actors: list[tuple[str, str, int, str]] = field(default_factory=list)
    llm: list[tuple] = field(default_factory=list)    # (이메일, 종류, 모델, 호출, 모름, 입력, 출력, 캐시 읽기, 소속) — 에이전트 서버 원천만
    note: str = ""
    # 다시 접을 때 앞서 접은 값보다 줄이지 않을 지표 · 사람 줄 — 같은 뺄 계정 목록으로 접은 날에만 건다(목록이 바뀌면 줄어드는 것이 맞다)
    keep_max: frozenset = frozenset()
    keep_max_actors: bool = False


def dims_text(dims: dict) -> str:
    return json.dumps(dims, ensure_ascii=False, sort_keys=True, separators=(",", ":")) if dims else ""


def _midnight(d: date) -> int:
    return int(datetime(d.year, d.month, d.day, tzinfo=KST).timestamp())


def connect(settings: Settings) -> sqlite3.Connection:
    """접는 표를 쓰는 제 연결 — 감사 원장 파일 안에 표를 만든다(없으면). 잠금은 30초까지 기다린다."""
    path = Path(settings.resolve(settings.agent_audit_log_path))
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=30.0, isolation_level=None)
    for ddl in SCHEMA:
        conn.execute(ddl)
    have = {r[1] for r in conn.execute("PRAGMA table_info(usage_llm_daily)")}
    for col in LLM_ADDED:
        if col not in have:
            try:
                conn.execute(f"ALTER TABLE usage_llm_daily ADD COLUMN {col} INTEGER NOT NULL DEFAULT 0")
            except sqlite3.OperationalError as exc:     # 다른 연결이 먼저 붙였다
                if "duplicate column" not in str(exc):
                    raise
    return conn


def _done(conn: sqlite3.Connection, source: str) -> dict[str, tuple[int, int, str, str]]:
    return {d: (at, fin, ex, note) for d, at, fin, ex, note in conn.execute(
        "SELECT day, folded_at, final, ex, note FROM usage_fold WHERE source = ? AND day != '*'", (source,))}


def due_days(done: dict, first: str | None, today: date, fp: str, *, refold_ex: bool, floor: date | None = None) -> list[str]:
    """다시 접을 날 — 기록이 없는 날 · 오늘 · 닫히지 않았고 오늘 아직 안 접은 날 · (무기한 원천이면) 다른 목록으로 접은 날. first 가 없으면 없다."""
    if not first:
        return []
    lo = max(date.fromisoformat(first), today - timedelta(days=MAX_DAYS - 1), floor or date.min)
    start_today = _midnight(today)
    out, d = [], lo
    while d <= today:
        rec = done.get(d.isoformat())
        if rec is None or d == today or (not rec[1] and rec[0] < start_today) or (refold_ex and rec[2] != fp):
            out.append(d.isoformat())
        d += timedelta(days=1)
    return out


def write_day(conn: sqlite3.Connection, source: str, day: str, fold: DayFold, *, today: date, fp: str, now: float) -> None:
    """한 날 · 한 원천을 바꿔 쓴다(지우고 넣는다 — 다시 접어도 같은 줄). 닫는 판정은 여기서 한다."""
    final = int((today - date.fromisoformat(day)).days >= SETTLE_DAYS)
    rows: dict[tuple[str, str], float] = defaultdict(float)
    for metric, dims, value in fold.rows:
        rows[(metric, dims_text(dims))] += value
    actors: dict[tuple[str, str], list] = {}
    for email, kind, n, aff in fold.actors:
        a = actors.setdefault((email, kind), [0, ""])
        a[0] += n
        a[1] = aff or a[1]
    conn.execute("BEGIN IMMEDIATE")
    try:
        prev = conn.execute("SELECT ex FROM usage_fold WHERE day = ? AND source = ?", (day, source)).fetchone()
        if prev is not None and prev[0] == fp and fold.keep_max:
            marks = ",".join("?" * len(fold.keep_max))
            for m, d, v in conn.execute(f"SELECT metric, dims, value FROM usage_daily WHERE day = ? AND source = ? AND metric IN ({marks})",  # noqa: S608
                                        (day, source, *sorted(fold.keep_max))):
                rows[(m, d)] = max(rows.get((m, d), 0.0), v)
        if prev is not None and prev[0] == fp and fold.keep_max_actors:
            for e, k, n, aff in conn.execute(f"SELECT email, source, n, affiliation FROM usage_actor_daily WHERE day = ? AND {_ACTOR_WHERE[source]}",  # noqa: S608
                                             (day,)):
                a = actors.setdefault((e, k), [0, ""])
                a[0] = max(a[0], n)
                a[1] = a[1] or aff
        conn.execute("DELETE FROM usage_daily WHERE day = ? AND source = ?", (day, source))
        conn.executemany("INSERT INTO usage_daily VALUES (?, ?, ?, ?, ?)", [(day, source, m, d, v) for (m, d), v in rows.items() if v])
        conn.execute(f"DELETE FROM usage_actor_daily WHERE day = ? AND {_ACTOR_WHERE[source]}", (day,))  # noqa: S608 — 고정 글자
        conn.executemany("INSERT OR REPLACE INTO usage_actor_daily VALUES (?, ?, ?, ?, ?)",
                         [(day, e, k, n, aff[:80]) for (e, k), (n, aff) in actors.items() if n > 0])
        if source == "agent":
            llm: dict[tuple, list] = {}
            for email, kind, model, *nums, aff in fold.llm:
                n = len(LLM_NUMS)
                cur = llm.setdefault((email, kind, model), [0] * n + [""])
                for i, v in enumerate(nums):
                    cur[i] += v
                cur[n] = aff or cur[n]
            conn.execute("DELETE FROM usage_llm_daily WHERE day = ?", (day,))
            conn.executemany(f"INSERT INTO usage_llm_daily ({', '.join(_LLM_COLS)}) VALUES ({', '.join('?' * len(_LLM_COLS))})",
                             [(day, *k, *v[:-1], v[-1][:80]) for k, v in llm.items() if v[0] > 0])
        conn.execute("INSERT OR REPLACE INTO usage_fold VALUES (?, ?, ?, ?, ?, ?)", (day, source, int(now), final, fp, fold.note[:200]))
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise


def mark(conn: sqlite3.Connection, source: str, now: float, error: str = "") -> None:
    """그 원천의 마지막 시도 — 실패면 까닭을 남기고, 되면 비운다(day='*')."""
    conn.execute("INSERT OR REPLACE INTO usage_fold VALUES ('*', ?, ?, 0, '', ?)", (source, int(now), error[:300]))


def _affiliations(settings: Settings) -> dict[str, str]:
    """이메일 → 지금 소속(접는 때의 값이 '그때의 소속' 이다). 못 읽으면 빈 표."""
    try:
        with closing(_ro(settings.resolve(settings.user_store_path))) as c:
            return {str(e).lower(): str(a or "") for e, a in c.execute("SELECT email, affiliation FROM users")}
    except sqlite3.Error:
        return {}


def _email(v) -> str:
    s = str(v or "").strip().lower()
    return s if "@" in s and len(s) <= 200 else ""


# ── portal — 접속 · 감사의 사람 줄 · 사라지는 수 ───────────────────────────────────────────────────────────────────────────────────
def _portal_first(settings: Settings) -> str | None:
    """포털 원장들의 가장 이른 줄의 날(KST)."""
    marks = []
    for attr, sql in (("agent_audit_log_path", "SELECT MIN(ts) FROM access_log"), ("agent_audit_log_path", "SELECT MIN(ts) FROM agent_audit"),
                      ("conv_store_path", "SELECT MIN(created_at) FROM conversations"), ("token_store_path", "SELECT MIN(created) FROM pat")):
        try:
            with closing(_ro(settings.resolve(getattr(settings, attr)))) as c:
                v = c.execute(sql).fetchone()[0]
        except sqlite3.Error:
            continue
        if v is not None:
            marks.append(v)
    return kst_day(min(marks)) if marks else None


def portal_days(settings: Settings, days: list[str], ex: list[str]) -> dict[str, DayFold]:
    """포털 원장에서 그 날들을 센다 — 사람 줄(login · chat · tile — 뺄 계정은 읽을 때 뺀다)과 사라지는 수(새 대화 · 낸 PAT — 접을 때 뺀다).
    사라지는 수는 다시 접을 때 앞서 접은 값보다 줄지 않는다(_VANISHING)."""
    out = {d: DayFold(keep_max=_VANISHING) for d in days}
    if not days:
        return out
    lo, hi = _midnight(date.fromisoformat(days[0])), _midnight(date.fromisoformat(days[-1]) + timedelta(days=1))
    aff = _affiliations(settings)
    with closing(_ro(settings.resolve(settings.agent_audit_log_path))) as c:
        for d, email, n_login, n_tile in c.execute(
                f"SELECT {_day('ts')} d, lower(email), SUM(event = 'login'), SUM(event IN ('launch', 'open')) FROM access_log"
                f" WHERE {_ACCESS} AND event IN ('login', 'launch', 'open') GROUP BY d, 2", (lo, hi)):
            e = _email(email)
            if d in out and e:
                out[d].actors += [(e, "login", n_login or 0, aff.get(e, "")), (e, "tile", n_tile or 0, aff.get(e, ""))]
        for d, who, n in c.execute(f"SELECT {_day('ts')} d, lower(principal), COUNT(*) FROM agent_audit WHERE ts >= ? AND ts < ?"
                                   " AND event = 'chat_start' GROUP BY d, 2", (lo, hi)):
            e = _email(who)
            if d in out and e:
                out[d].actors.append((e, "chat", n, aff.get(e, "")))
    try:
        q, a = _not_in(ex, "owner_sub")
        with closing(_ro(settings.resolve(settings.conv_store_path))) as c:
            for d, kind, src, n, owners in c.execute(
                    f"SELECT {_day('created_at')} d, kind, source, COUNT(*), COUNT(DISTINCT lower(owner_sub)) FROM conversations"
                    f" WHERE created_at >= ? AND created_at < ?{q} GROUP BY d, kind, source", (lo, hi, *a)):
                if d in out:
                    dims = {"kind": str(kind)[:40], "source": str(src)[:20]}
                    out[d].rows += [("conversations", dims, n), ("conv_owners", dims, owners)]
        q, a = _not_in(ex, "sub", "email")
        with closing(_ro(settings.resolve(settings.token_store_path))) as c:
            for d, own, n in c.execute(f"SELECT {_day('created')} d, parent_jti IS NULL, COUNT(*) FROM pat WHERE created >= ? AND created < ?{q}"
                                       " GROUP BY d, 2", (lo, hi, *a)):
                if d in out:
                    out[d].rows.append(("pat_issued", {"kind": "personal" if own else "exchanged"}, n))
    except sqlite3.Error as exc:
        raise FoldError(f"대화 · 토큰 원장을 읽지 못했다({type(exc).__name__})") from exc
    return out


def snapshot_day(settings: Settings, now: float, ex: list[str]) -> DayFold:
    """오늘의 '지금 상태' — 살아 있는 PAT · 외부 연결 · 계정 상태 · 개별 허가(뺄 계정은 뺀다). 지난 날의 값은 다시 셀 수 없어 오늘에만 적는다."""
    fold = DayFold()
    q, a = _not_in(ex, "sub", "email")
    with closing(_ro(settings.resolve(settings.token_store_path))) as c:
        for own, n, owners in c.execute(f"SELECT parent_jti IS NULL, COUNT(*), COUNT(DISTINCT lower(sub)) FROM pat WHERE revoked = 0"
                                        f" AND exp >= ?{q} GROUP BY 1", (int(now), *a)):
            dims = {"kind": "personal" if own else "exchanged"}
            fold.rows += [("pats_live", dims, n), ("pat_owners", dims, owners)]
    q, a = _not_in(ex, "email")
    with closing(_ro(settings.resolve(settings.user_store_path))) as c:
        for svc, n in c.execute(f"SELECT service, COUNT(*) FROM connections WHERE 1=1{q} GROUP BY service", a):
            fold.rows.append(("connections", {"service": str(svc)[:60]}, n))
        for status, n in c.execute(f"SELECT status, COUNT(*) FROM users WHERE 1=1{q} GROUP BY status", a):
            fold.rows.append(("accounts", {"status": str(status)[:20]}, n))
        granted: dict[str, int] = defaultdict(int)          # 개별 허가(소속 밖으로 한 사람에게 연 기능 · 플랫폼 키) — 쓰는 계정의 것만
        for (raw,) in c.execute(f"SELECT grants FROM users WHERE status = 'active'{q}", a):
            try:
                keys = json.loads(raw or "[]")
            except ValueError:
                continue
            for k in {str(k) for k in keys} if isinstance(keys, list) else ():
                granted[k[:80]] += 1
        fold.rows += [("grants", {"key": k}, n) for k, n in granted.items()]
    return fold


# ── nginx — 정문 접근 로그 ───────────────────────────────────────────────────────────────────────────────────────────────────────
def nginx_days(settings: Settings, days: list[str], ex: list[str], service_ids: set[str]) -> tuple[dict[str, DayFold], float | None, int]:
    """정문 로그에서 그 날들을 센다 → (날마다 접은 줄, 읽은 로그의 가장 이른 줄의 시각, 못 읽은 파일 수). 로그인 연결 ID(hwax_uid)를 접속 원장의
    로그인 줄과 이어 사람에게 붙인다 — 붙지 않는 요청(로그인 전 · 스캐너 · PAT)은 수만 센다."""
    out = {d: DayFold() for d in days}
    if not days:
        return out, None, 0
    want = set(days)
    lo = _midnight(date.fromisoformat(days[0]))
    logins: dict[str, list[tuple[int, str]]] = defaultdict(list)
    with closing(_ro(settings.resolve(settings.agent_audit_log_path))) as c:
        for uid, email, ts in c.execute("SELECT uid, lower(email), ts FROM access_log WHERE ts >= ? AND event = 'login' AND uid IS NOT NULL"
                                        " ORDER BY ts", (lo - UID_MAX_AGE,)):
            logins[uid].append((ts, email))
    aff = _affiliations(settings)
    skip = set(ex)
    req: dict[tuple[str, str], int] = defaultdict(int)
    people: dict[tuple[str, str], set] = defaultdict(set)
    per_person: dict[tuple[str, str], int] = defaultdict(int)
    loose: dict[str, int] = defaultdict(int)
    earliest, failed = None, 0
    for f in _log_files(Path(settings.resolve(settings.nginx_access_log_path)), lo):
        opener = gzip.open if f.suffix == ".gz" else open
        try:
            with opener(f, "rt", encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    m = _LINE.match(line)
                    if not m:
                        continue
                    _ip, t, _method, path, _status, uid = m.groups()
                    try:
                        ts = datetime.fromisoformat(t).timestamp()
                    except ValueError:
                        continue
                    earliest = ts if earliest is None or ts < earliest else earliest
                    d = kst_day(ts)
                    if d not in want:
                        continue
                    seen = logins.get(uid)
                    if not seen:
                        loose[d] += 1
                        continue
                    i = bisect.bisect_right(seen, (int(ts), "￿")) - 1      # 그 요청보다 앞선 마지막 로그인(없으면 가장 이른 것)
                    who = _email(seen[max(i, 0)][1])
                    if not who:
                        loose[d] += 1
                        continue
                    per_person[(d, who)] += 1
                    if who in skip:
                        continue
                    svc = _service_of(path, service_ids)[:80]
                    req[(d, svc)] += 1
                    people[(d, svc)].add(who)
        except (OSError, EOFError, zlib.error, UnicodeDecodeError):
            failed += 1
    for (d, svc), n in req.items():
        out[d].rows += [("requests", {"service": svc}, n), ("people", {"service": svc}, len(people[(d, svc)]))]
    for d, n in loose.items():
        out[d].rows.append(("unattributed", {}, n))
    for (d, who), n in per_person.items():
        out[d].actors.append((who, "nginx", n, aff.get(who, "")))
    return out, earliest, failed


# ── gateway · agent — 공유 비밀 창구 ────────────────────────────────────────────────────────────────────────────────────────────────
def gateway_days(resp: dict, days: list[str], aff: dict[str, str]) -> dict[str, DayFold]:
    """게이트웨이 창구의 답 → 날마다 접은 줄. 꼴이 다르면 FoldError."""
    try:
        if list((resp.get("rules") or {}).get("lat_le_ms") or []) != list(LAT_LE_MS):
            raise FoldError("게이트웨이의 지연 칸이 포털의 것과 다르다 — 두 리포의 판이 어긋났다(usage_rollup.LAT_LE_MS · usage_stats.LAT_LE_MS)")
        out = {d: DayFold() for d in days}
        for k, d in (resp.get("fields") or {}).items():         # 칸이 처음 나온 날 — 그 날의 줄로 적어 둔다(화면이 '그 전은 기록 전' 이라 말한다)
            if d in out:
                out[d].rows.append(("field_first", {"field": str(k)[:20]}, 1))
        for r in resp["calls"]:
            f = out.get(r["day"])
            if f is None:
                continue
            key = {"app": str(r["backend"]), "tool": str(r["tool"]), "via": str(r["via"])}
            f.rows += [("calls", {**key, "st": 1} if r.get("status") else key, r["calls"]), ("err_app", key, r["errors_app"]),
                       ("err_gate", key, r["errors_gate"]), ("cache", key, r["cache"]), ("big", key, r["big"]), ("chars", key, r["chars"])]
            for i, n in enumerate(r.get("lat") or []):
                if n:
                    f.rows.append(("lat", {"app": key["app"], "tool": key["tool"], "le": i}, n))
        for r in resp.get("auth") or []:
            if r["day"] in out:
                out[r["day"]].rows.append(("auth_fail", {"reason": str(r["reason"])[:40]}, r["n"]))
        for r in resp.get("anon") or []:
            if r["day"] in out:
                out[r["day"]].rows.append(("anon_calls", {"via": str(r["via"])}, r["n"]))
        for r in resp["actors"]:
            e = _email(r["caller"])
            if r["day"] in out and e:
                via = str(r["via"])
                out[r["day"]].actors.append((e, f"mcp-{via}" if via else "mcp", int(r["n"]), aff.get(e, "")))
        for r in resp.get("actor_tools") or []:
            e = _email(r["caller"])
            if r["day"] in out and e and r["tool"] == RA_DRAFT_TOOL:
                out[r["day"]].actors.append((e, "ra", int(r["n"]), aff.get(e, "")))
        # 누구의 일(감사 전용 머리 — 검증하지 않은 주장, OD-52) — 호출자가 빈 엔진 호출을 그 일의 사람에게 따로 잇는다. 옛 게이트웨이는 칸이 없다.
        for r in resp.get("actors_for") or []:
            e = _email(r["user"])
            if r["day"] in out and e:
                via = str(r["via"])
                out[r["day"]].actors.append((e, f"mcp-for-{via}" if via else "mcp-for", int(r["n"]), aff.get(e, "")))
                out[r["day"]].rows.append(("for_calls", {"via": via}, int(r["n"])))
        for r in resp.get("actor_tools_for") or []:
            e = _email(r["user"])
            if r["day"] in out and e and r["tool"] == RA_DRAFT_TOOL:
                out[r["day"]].actors.append((e, "ra-for", int(r["n"]), aff.get(e, "")))
        return out
    except (KeyError, TypeError, ValueError) as exc:
        raise FoldError(f"게이트웨이 답의 꼴이 다르다({type(exc).__name__})") from exc


def agent_days(resp: dict, days: list[str], aff: dict[str, str]) -> dict[str, DayFold]:
    """에이전트 서버 창구의 답 → 날마다 접은 줄. 소속은 잡을 연 때의 값(없으면 지금 원장의 값)."""
    try:
        out = {d: DayFold() for d in days}
        for r in resp["jobs"]:
            f = out.get(r["day"])
            if f is None:
                continue
            kind = {"kind": str(r["kind"])}
            f.rows += [("jobs", {**kind, "status": str(r["status"]), "llm": str(r.get("llm") or "glm")}, r["n"]),
                       ("jobs_report", kind, r["with_report"]), ("seats", kind, r["seats"]), ("seated", kind, r["seated"]),
                       ("rounds", kind, r["rounds"]), ("dur_s", kind, r["dur_s"]), ("dur_n", kind, r["dur_n"])]
        for r in resp.get("anon") or []:
            if r["day"] in out:
                out[r["day"]].rows.append(("anon_jobs", {}, r["n"]))
        for r in resp["actors"]:
            e = _email(r["user"])
            if r["day"] in out and e:
                out[r["day"]].actors.append((e, "delib", int(r["n"]), str(r.get("aff") or "") or aff.get(e, "")))
        # 사람별 LLM 토큰(OD-53) — 사람 × 종류 × 모델은 usage_llm_daily(관리자만 · 400일), 사람을 뺀 합은 usage_daily(종류 × 모델)에 둔다. 옛 에이전트 서버는
        # 칸이 없다(그동안 토큰 카드는 '적기 전' 이다). 적기 시작한 날(llm_since)은 그 날의 표지 줄로 남긴다 — 그 전 날은 0 이 아니라 기록 전이다.
        if resp.get("llm_since") in out:
            out[resp["llm_since"]].rows.append(("llm_since", {}, 1))
        for r in resp.get("llm") or []:
            f = out.get(r["day"])
            if f is None:
                continue
            kind = str(r["kind"]) if r["kind"] in LLM_KINDS else "other"
            model = str(r["model"])[:80] or "(unknown)"
            # 캐시 쓰기 칸은 그 판(CC-11)부터다 — 옛 에이전트 서버의 답에는 없어 0
            nums = [int(r[k]) for k in LLM_NUMS[:5]] + [int(r.get(k) or 0) for k in LLM_ADDED]
            e = _email(r.get("user"))
            f.llm.append((e, kind, model, *nums, aff.get(e, "") if e else ""))
            dims = {"kind": kind, "model": model}
            f.rows += [(f"llm_{k}", dims, v) for k, v in zip(("calls", "unknown", "in", "out", "cache", "cache_write", "cache_write_1h"), nums,
                                                              strict=True)]
        return out
    except (KeyError, TypeError, ValueError) as exc:
        raise FoldError(f"에이전트 서버 답의 꼴이 다르다({type(exc).__name__})") from exc


async def ask(client: httpx.AsyncClient, base: str, token: str, body: dict, timeout: float, who: str) -> dict:
    """공유 비밀 창구에 한 번 묻는다 → 답(JSON 객체). 실패는 FoldError(까닭) — 비밀 · 주소는 싣지 않는다."""
    if not token:
        raise FoldError("공유 비밀(GATEWAY_SHARED_TOKEN)이 없어 묻지 않는다")
    if not base:
        raise FoldError(f"{who} 주소가 없다")
    try:
        r = await client.post(f"{base.rstrip('/')}{PATH}", json=body, headers={"Authorization": f"Bearer {token}"}, timeout=timeout)
    except httpx.HTTPError as exc:
        raise FoldError(f"{who}에 닿지 못했다({type(exc).__name__})") from exc
    if r.status_code in (404, 405):
        raise FoldPending(_HTTP_WHY[r.status_code])
    if r.status_code != 200:
        raise FoldError(_HTTP_WHY.get(r.status_code, f"{who} 답이 HTTP {r.status_code} 이다"))
    try:
        data = r.json()
    except ValueError:
        data = None
    if not isinstance(data, dict) or data.get("contract") != 1:
        raise FoldError(f"{who} 답의 꼴이 다르다(contract 1 이 아니다)")
    return data


# ── 한 번 돌기 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def _write_many(settings: Settings, source: str, folds: dict[str, DayFold], *, today: date, fp: str, now: float) -> int:
    with closing(connect(settings)) as conn:
        for day in sorted(folds):
            write_day(conn, source, day, folds[day], today=today, fp=fp, now=now)
        mark(conn, source, now)
    return len(folds)


def _state(settings: Settings, source: str) -> dict:
    with closing(connect(settings)) as conn:
        return _done(conn, source)


def _fold_portal(settings: Settings, now: float, ex: list[str], fp: str) -> int:
    today = datetime.fromtimestamp(now, KST).date()
    days = due_days(_state(settings, "portal"), _portal_first(settings), today, fp, refold_ex=False)
    return _write_many(settings, "portal", portal_days(settings, days, ex), today=today, fp=fp, now=now)


def _fold_snapshot(settings: Settings, now: float, ex: list[str], fp: str) -> int:
    today = datetime.fromtimestamp(now, KST).date()
    return _write_many(settings, "snapshot", {today.isoformat(): snapshot_day(settings, now, ex)}, today=today, fp=fp, now=now)


def _fold_nginx(settings: Settings, now: float, ex: list[str], fp: str, service_ids: set[str]) -> int:
    today = datetime.fromtimestamp(now, KST).date()
    log = Path(settings.resolve(settings.nginx_access_log_path))
    if not (log.parent.is_dir() and any(log.parent.glob(log.name + "*"))):
        raise FoldError("정문 접근 로그가 없다(NGINX_ACCESS_LOG_PATH) — 정문 nginx 를 쓰지 않는 박스면 이 칸은 비어 있다")
    done = _state(settings, "nginx")
    first = min(done) if done else (today - timedelta(days=NGINX_KEEP_DAYS)).isoformat()
    days = due_days(done, first, today, fp, refold_ex=False, floor=today - timedelta(days=NGINX_KEEP_DAYS))
    folds, earliest, failed = nginx_days(settings, days, ex, service_ids)
    if earliest is None and failed:
        # 로그를 하나도 읽지 못했다(권한 · 입출력) — '덮지 않음' 으로 지난 날을 닫으면 고친 뒤에도 다시 세지 않는다(12-04 반대 검토). 실패로 남긴다.
        raise FoldError(f"정문 접근 로그 파일 {failed}개를 하나도 읽지 못했다(권한 · 입출력) — 고치면 다음 접기에 채워진다")
    keep: dict[str, DayFold] = {}
    for d, f in folds.items():
        start = _midnight(date.fromisoformat(d))
        if earliest is None or start + 86400 <= earliest:
            if d not in done or done[d][3] == NOCOVER:  # 로그가 그날을 덮지 않는다 — 그렇다고만 적는다. 접어 둔 값이 있는 날은 건드리지 않는다
                keep[d] = DayFold(note=NOCOVER)
            continue
        if start < earliest:
            # 로그가 이날 중간부터 있다 — 회전으로 앞이 잘린 날이면 다시 셀 때 줄고, 로그가 막 시작한 날이면 는다. 건너뛰면 처음 접은 값으로 굳고
            # 닫히지도 않았다(12-04 반대 검토). 앞서 접은 값과 큰 쪽을 적는다 — 잘려도 줄지 않고, 시작한 날은 자라며 사흘째에 닫힌다.
            f.keep_max, f.keep_max_actors = _NGINX_PARTIAL, True
            f.note = "일부만 — 정문 로그가 이날 중간부터 있다"
        if failed:
            f.note = (f.note + " · " if f.note else "") + f"로그 파일 {failed}개를 끝까지 못 읽었다"
        keep[d] = f
    return _write_many(settings, "nginx", keep, today=today, fp=fp, now=now)


async def _fold_remote(settings: Settings, source: str, now: float, ex: list[str], fp: str, client: httpx.AsyncClient) -> int:
    """게이트웨이 · 에이전트 서버 — 다시 접을 날을 앞에서부터 SPAN_DAYS 일씩 묻고 그 날들만 바꿔 쓴다. 처음에는 오늘 하루를 물어 그쪽 원장의 첫 날을
    안다(400일을 한 답으로 받지 않는다). 게이트웨이가 원장을 다 못 접었으면(complete=false) 그 답은 쓰지 않고 다시 묻는다 — 한 번 도는 동안
    REMOTE_ASKS 번까지, 남으면 다음에 잇는다."""
    today = datetime.fromtimestamp(now, KST).date()
    gateway = source == "gateway"
    base = (getattr(settings, "mcp_gateway_url", "") if gateway else getattr(settings, "agent_server_url", "")) or ""
    who = "게이트웨이" if gateway else "에이전트 서버"
    if len(ex) > EXCLUDE_MAX_REMOTE:
        # 그쪽 창구가 4xx 로 거절해 'HTTP 400 · 422' 만 남고 까닭이 보이지 않았다(12-04 반대 검토). 목록을 잘라 보내면 뺄 계정이 통계에 든다.
        raise FoldError(f"뺄 계정(USAGE_EXCLUDE_ACCOUNTS)이 {len(ex)}개다 — {who} 창구는 {EXCLUDE_MAX_REMOTE}개까지 받는다. 목록을 줄이면 다음 접기에 채워진다")
    written, first_known, behind = 0, None, ""
    for _ in range(REMOTE_ASKS):
        done = await asyncio.to_thread(_state, settings, source)
        first = min(done) if done else first_known
        days = due_days(done, first, today, fp, refold_ex=True) if first else None
        if days is None:
            span = [today.isoformat()]
        else:
            last = (date.fromisoformat(days[0]) + timedelta(days=SPAN_DAYS - 1)).isoformat()
            span = [d for d in days if d <= last]
        body = {"since": span[0], "until": span[-1], "exclude": ex}
        if gateway:
            body["actor_tools"] = [RA_DRAFT_TOOL]
        resp = await ask(client, base, settings.gateway_shared_token, body, GATEWAY_TIMEOUT_S if gateway else AGENT_TIMEOUT_S, who)
        if not bool(resp.get("complete", True)):
            # 그쪽이 원장을 아직 다 접지 못했다(큰 감사 원장의 첫 물음) — 덜 접은 수를 접어 두지 않는다(닫힌 날이 모자란 채 굳는다). 물을 때마다
            # 그쪽이 이어 접으므로 다시 묻는다.
            behind = str(resp.get("scanned_through") or "")[:16].replace("T", " ")
            continue
        rule = resp.get("rule")
        if (not gateway and isinstance(rule, int) and not isinstance(rule, bool) and rule >= AGENT_RULE
                and await asyncio.to_thread(_rule_reset, settings, source, AGENT_RULE)):
            continue                                    # 접어 둔 날을 다시 접을 날로 돌렸다 — 다시 고른다
        if days is None:
            # 그쪽 원장의 첫 날 — 에이전트 서버는 잡 원장과 토큰 기록 가운데 이른 쪽이다(잡이 하나도 없어도 토큰은 있을 수 있다)
            marks = ([(resp.get("audit") or {}).get("first_day")] if gateway
                     else [(resp.get("ledger") or {}).get("first_day"), resp.get("llm_since")])
            first_known = min((m for m in marks if isinstance(m, str) and m), default=None)
            if not first_known:                         # 그쪽 원장이 비어 있다 — 접을 날이 없다(되면 됐다고 적는다)
                return written + await asyncio.to_thread(_write_many, settings, source, {}, today=today, fp=fp, now=now)
            continue
        aff = await asyncio.to_thread(_affiliations, settings)
        folds = (gateway_days if gateway else agent_days)(resp, span, aff)
        written += await asyncio.to_thread(_write_many, settings, source, folds, today=today, fp=fp, now=now)
        if span[-1] == days[-1]:
            return written
    if behind:
        raise FoldError(f"{who}가 원장을 아직 접는 중이다({behind} 까지 접었다) — 다 접으면 채워진다(다음에 잇는다)")
    raise FoldError(f"{who}의 날을 아직 다 채우지 못했다 — 접은 데까지 채웠고 다음에 잇는다")


def _rule_reset(settings: Settings, source: str, rule: int) -> bool:
    """그 원천의 셈 규칙 판이 올랐으면 접어 둔 날을 모두 다시 접을 날로 돌린다(닫힘을 풀고 접은 때를 지운다) → 돌린 날이 있나. 판은 한 번만 올린다."""
    with closing(connect(settings)) as conn:
        conn.execute("BEGIN IMMEDIATE")
        try:
            got = conn.execute("SELECT rule FROM usage_rule WHERE source = ?", (source,)).fetchone()
            if got is not None and got[0] >= rule:
                conn.execute("COMMIT")
                return False
            n = conn.execute("UPDATE usage_fold SET final = 0, folded_at = 0 WHERE source = ? AND day != '*'", (source,)).rowcount
            conn.execute("INSERT OR REPLACE INTO usage_rule VALUES (?, ?)", (source, rule))
            conn.execute("COMMIT")
        except BaseException:
            conn.execute("ROLLBACK")
            raise
    if n:
        logger.info("이용 통계 — %s 셈 규칙이 %d 판이 되어 접어 둔 날 %d 개를 한 번 다시 접는다", source, rule, n)
    return n > 0


def _prune(settings: Settings, now: float) -> int:
    cut = (datetime.fromtimestamp(now, KST).date() - timedelta(days=RETAIN_ACTOR_DAYS - 1)).isoformat()     # 오늘까지 400일을 둔다
    with closing(connect(settings)) as conn:
        gone = conn.execute("DELETE FROM usage_actor_daily WHERE day < ?", (cut,)).rowcount
        return gone + conn.execute("DELETE FROM usage_llm_daily WHERE day < ?", (cut,)).rowcount


def _mark_error(settings: Settings, source: str, now: float, error: str) -> None:
    with closing(connect(settings)) as conn:
        mark(conn, source, now, error)


async def run_once(app, settings: Settings, *, now: float | None = None, client: httpx.AsyncClient | None = None) -> dict:
    """한 번 접는다 → {원천: 접은 날 수 또는 {"error": 까닭}}. 예외를 내지 않는다 — 원천 하나의 실패가 다른 원천을 막지 않는다."""
    now = time.time() if now is None else now
    ex = excluded_accounts(settings)
    fp = fingerprint(ex)
    try:
        ids = {s.id for s in app.state.catalog.all()} | {"mcp-gw"}
    except Exception:  # noqa: BLE001 — 타일 목록을 못 읽어도 접는다(서비스가 portal 로 뭉친다)
        ids = {"mcp-gw"}
    own = client is None
    cli = client or httpx.AsyncClient()
    out: dict = {}
    try:
        steps = (("portal", lambda: asyncio.to_thread(_fold_portal, settings, now, ex, fp)),
                 ("snapshot", lambda: asyncio.to_thread(_fold_snapshot, settings, now, ex, fp)),
                 ("nginx", lambda: asyncio.to_thread(_fold_nginx, settings, now, ex, fp, ids)),
                 ("gateway", lambda: _fold_remote(settings, "gateway", now, ex, fp, cli)),
                 ("agent", lambda: _fold_remote(settings, "agent", now, ex, fp, cli)))
        for source, step in steps:
            try:
                out[source] = await step()
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001 — 까닭을 남기고 다음 원천으로
                why = str(exc) if isinstance(exc, FoldError) else f"{type(exc).__name__}: {str(exc)[:160]}"
                out[source] = {"error": why, "pending": True} if isinstance(exc, FoldPending) else {"error": why}
                with contextlib.suppress(Exception):
                    await asyncio.to_thread(_mark_error, settings, source, now, why)
        with contextlib.suppress(Exception):
            await asyncio.to_thread(_prune, settings, now)
    finally:
        if own:
            await cli.aclose()
    return out


def _summary(out: dict) -> str:
    """한 번 접은 결과의 한 줄 — 원천마다 접은 날 수, 창구가 아직 없는 원천은 그렇다고."""
    return " · ".join(f"{s} {v}일" if isinstance(v, int) else f"{s} 창구 아직 없음(다음 주기에 다시)" if v.get("pending") else f"{s} 못 접음"
                      for s, v in out.items())


async def run(app, settings: Settings, every: float) -> None:
    """기동 뒤 조금 있다가 한 번, 그 뒤 every 초마다 — 끌 때(cancel)까지. 실패는 까닭이 바뀔 때와 REPEAT_EVERY 번마다 경고로 적는다.
    그쪽에 창구가 아직 없는 것(FoldPending — 업데이트 중 재기동 전 옛 판)은 실패로 세지 않고 다음 주기에 다시 접는다(까닭은 접기 상태에 남는다).
    REPEAT_EVERY 번 이어지면 그때 한 줄 적는다 — 그쪽이 정말 옛 판에 머문 것이다. 줄마다 그 접기의 시작 시각(KST)과 걸린 초를 싣고, 기동 뒤 첫
    접기는 실패가 없어도 한 줄 적는다(밀린 날 채우기가 얼마나 걸렸나 — 포털 로그는 경고 줄만 남는다)."""
    last, fails, waits, n = None, 0, 0, 0
    delay = min(every, FIRST_DELAY_S)
    while True:
        await asyncio.sleep(delay)
        delay = every
        t0 = time.time()
        out = await run_once(app, settings)
        n += 1
        took = f"시작 {datetime.fromtimestamp(t0, KST):%m-%d %H:%M:%S} KST · {time.time() - t0:.1f}초"
        bad = {s: v for s, v in out.items() if isinstance(v, dict)}
        errs = "; ".join(f"{s} — {v['error']}" for s, v in bad.items() if not v.get("pending")) or None
        wait = "; ".join(f"{s} — {v['error']}" for s, v in bad.items() if v.get("pending")) or None
        waits = waits + 1 if wait else 0
        if errs:
            fails += 1
            if errs != last or fails % REPEAT_EVERY == 0:
                logger.warning("이용 통계 접기 — 못 접은 원천이 있다(%d번째 · 다음에 다시 접는다 · %s): %s", fails, took, errs)
        else:
            if last:
                logger.warning("이용 통계 접기 — 못 접던 원천을 다시 접었다(%d번 실패 뒤 · %s): %s", fails, took, _summary(out))
            elif n == 1:
                logger.warning("이용 통계 접기 — 기동 뒤 첫 접기(%s): %s", took, _summary(out))
            fails = 0
        if wait and waits % REPEAT_EVERY == 0:
            logger.warning("이용 통계 접기 — 그쪽 창구가 %d번 이어 없다(옛 판 그대로다 — 업데이트 · 재기동을 본다 · %s): %s", waits, took, wait)
        last = errs
        app.state.usage_fold_last = {"at": time.time(), "result": out}


def start(app, settings: Settings) -> asyncio.Task | None:
    """기동 때 — 손잡이(USAGE_FOLD_S)가 0 이하면 띄우지 않는다(None — 접어 둔 표는 그대로 읽힌다)."""
    every = int(getattr(settings, "usage_fold_s", 0) or 0)
    if every <= 0:
        logger.info("이용 통계 접기 — USAGE_FOLD_S=0 이라 날마다 접지 않는다(관리자 이용 통계의 MCP · 심의 · 정문 칸이 채워지지 않는다)")
        return None
    return asyncio.get_running_loop().create_task(run(app, settings, float(every)), name="usage-fold")


async def stop(task: asyncio.Task | None) -> None:
    if task is None:
        return
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task
