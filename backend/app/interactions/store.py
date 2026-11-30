# 상호작용 원장(SQLite) — 사건 · 공유한 Claude 대화 · 가져오기 자리 · 원문 열람 감사 넷과 지우기 표지(contract §2 · IX-10)
"""대화 저장소(app/agent/conv_store.py)와 같은 꼴 — stdlib sqlite3 + threading.Lock, WAL, 잠금 대기는 CONV_STORE_BUSY_TIMEOUT_S, 쓰기는 전부
`with self._lock, self._conn:`(도중에 실패하면 rollback — conv_store 머리 주석의 까닭 그대로).

넣기는 `UNIQUE(source, source_ref)` 로 한 번만이다 — 같은 원천을 다시 훑어도(가져오기 자리를 쓰기 전에 죽은 뒤 · 되돌아보기 창) 둘이 되지 않는다.
글은 넣기 전에 한 번 더 가린다(redact — 게이트웨이가 가린 것도 다시). 한 줄 상한(INTERACTIONS_OUTPUT_MAX_BYTES)을 넘는 글은 앞부분만 두고
원래 크기(output_chars) · sha256 을 남긴다.

지우기 청구는 그 사람의 사건 · 공유 대화를 지우고 **지우기 표지**(erase_marks — 그 사람 · 그 시각)를 남긴다. 표지가 없으면 대화 저장소의
되돌아보기 창이나 게이트웨이 창고에 남은 그 시각 전 줄이 다음 주기에 다시 들어와 지운 것이 조용히 되살아난다(IX-14)."""
from __future__ import annotations

import hashlib
import json
import logging
import os
import sqlite3
import struct
import threading
import time
import uuid
import zlib
from pathlib import Path

from app.config import Settings
from app.interactions.redact import redact, redact_text

logger = logging.getLogger(__name__)

SURFACES = ("web_chat", "web_delib", "think", "routine", "procedure", "mcp_call", "tool_search", "shared_claude", "risk")
EVENT_COLS = ("id", "ts", "surface", "actor", "affiliation", "client", "conv_id", "turn_id", "corr", "rid", "via", "app", "tool",
              "model", "status", "ms", "tokens_in", "tokens_out", "input", "output", "output_chars", "output_sha256", "meta",
              "source", "source_ref")
META_MAX_CHARS = 1_000_000     # meta JSON 상한 — 넘으면 큰 날것 칸(detail_full · result_full · result_preview)부터 떼고, 그래도 넘으면 앞부분 표지만
PREVIEW_IN, PREVIEW_OUT = 200, 300
PROCESSED_COLS = ("event_id", "ts", "day", "surface", "role", "pseudo", "affiliation", "app", "tool", "status", "masked_input",
                  "masked_output", "signals", "intent", "topic", "summary", "llm_state", "llm_tries", "llm_model", "llm_error", "rule_ver",
                  "processed_at")
KNOWLEDGE_COLS = ("id", "created", "proposed_by", "title", "question", "answer", "agent_key", "note", "state", "decided_by", "decided_at",
                  "decide_note", "sent_at", "aidh_record", "send_error", "source_erased", "updated")
KNOWLEDGE_STATES = ("proposed", "approved", "rejected", "sent", "send_failed")
READ_MAX = 8000            # 가공층이 원장에서 읽는 글 앞부분(가리기 전) — 가린 뒤 process.TEXT_MAX 로 자른다

_DDL = (
    """CREATE TABLE IF NOT EXISTS events (
        id TEXT PRIMARY KEY, ts INTEGER NOT NULL, surface TEXT NOT NULL, actor TEXT, affiliation TEXT, client TEXT,
        conv_id TEXT, turn_id TEXT, corr TEXT, rid TEXT, via TEXT, app TEXT, tool TEXT, model TEXT, status TEXT,
        ms INTEGER, tokens_in INTEGER, tokens_out INTEGER, input TEXT, output TEXT, output_chars INTEGER, output_sha256 TEXT,
        meta TEXT, source TEXT NOT NULL, source_ref TEXT NOT NULL,
        UNIQUE (source, source_ref))""",
    "CREATE INDEX IF NOT EXISTS ix_ev_actor_id ON events (actor, id)",
    "CREATE INDEX IF NOT EXISTS ix_ev_surface_id ON events (surface, id)",
    "CREATE INDEX IF NOT EXISTS ix_ev_corr ON events (corr) WHERE corr IS NOT NULL",
    """CREATE TABLE IF NOT EXISTS shared_sessions (
        id TEXT PRIMARY KEY, owner TEXT NOT NULL, session_id TEXT NOT NULL, title TEXT, client TEXT,
        created INTEGER NOT NULL, updated INTEGER NOT NULL, messages BLOB NOT NULL, chars INTEGER NOT NULL,
        kind TEXT NOT NULL, raw BLOB,
        UNIQUE (owner, session_id))""",
    "CREATE TABLE IF NOT EXISTS ingest_cursors (source TEXT PRIMARY KEY, cursor TEXT, updated INTEGER NOT NULL)",
    """CREATE TABLE IF NOT EXISTS view_audit (
        n INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER NOT NULL, viewer TEXT NOT NULL, owner TEXT,
        event_id TEXT, shared_id TEXT, action TEXT NOT NULL)""",
    "CREATE INDEX IF NOT EXISTS ix_audit_ts ON view_audit (ts)",
    "CREATE TABLE IF NOT EXISTS erase_marks (actor TEXT PRIMARY KEY, upto INTEGER NOT NULL)",
    # ── 가공층(M5 — IX-24 ~) — 사건 하나에 가린 사본 한 줄. 원문 id(event_id)를 가리켜 지우기 · 폐기가 원문과 함께 지운다(_cascade) ──
    "CREATE INDEX IF NOT EXISTS ix_ev_conv ON events (conv_id, ts) WHERE conv_id IS NOT NULL",
    """CREATE TABLE IF NOT EXISTS processed (
        event_id TEXT PRIMARY KEY, ts INTEGER NOT NULL, day TEXT NOT NULL, surface TEXT NOT NULL, role TEXT, pseudo TEXT,
        affiliation TEXT, app TEXT, tool TEXT, status TEXT, masked_input TEXT, masked_output TEXT, signals TEXT NOT NULL,
        intent TEXT, topic TEXT, summary TEXT, llm_state TEXT NOT NULL, llm_tries INTEGER NOT NULL DEFAULT 0, llm_model TEXT,
        llm_error TEXT, rule_ver INTEGER NOT NULL, processed_at INTEGER NOT NULL)""",
    "CREATE INDEX IF NOT EXISTS ix_proc_day ON processed (day, surface)",
    "CREATE INDEX IF NOT EXISTS ix_proc_llm ON processed (llm_state, ts)",
    """CREATE TABLE IF NOT EXISTS processed_vectors (
        event_id TEXT PRIMARY KEY, tag TEXT NOT NULL, dim INTEGER NOT NULL, vec BLOB NOT NULL, ts INTEGER NOT NULL)""",
    # ── 지식 후보 큐(M6) — 분석가가 올리고 승인자가 승인해야 AIDataHub 로 간다. 근거 사건은 knowledge_sources 로 잇는다(지우기가 찾는다) ──
    """CREATE TABLE IF NOT EXISTS knowledge_candidates (
        id TEXT PRIMARY KEY, created INTEGER NOT NULL, proposed_by TEXT NOT NULL, title TEXT NOT NULL, question TEXT NOT NULL,
        answer TEXT NOT NULL, agent_key TEXT, note TEXT, state TEXT NOT NULL, decided_by TEXT, decided_at INTEGER, decide_note TEXT,
        sent_at INTEGER, aidh_record TEXT, send_error TEXT, source_erased INTEGER NOT NULL DEFAULT 0, updated INTEGER NOT NULL)""",
    "CREATE INDEX IF NOT EXISTS ix_kn_state ON knowledge_candidates (state, created)",
    "CREATE TABLE IF NOT EXISTS knowledge_sources (cand_id TEXT NOT NULL, event_id TEXT NOT NULL, PRIMARY KEY (cand_id, event_id))",
    "CREATE INDEX IF NOT EXISTS ix_kn_src_event ON knowledge_sources (event_id)",
    # ── 용량 추세(M7) — KST 날마다 한 줄(원장 파일 · 디스크 · 줄 수) ──
    """CREATE TABLE IF NOT EXISTS capacity_daily (
        day TEXT PRIMARY KEY, ts INTEGER NOT NULL, db_bytes INTEGER NOT NULL, wal_bytes INTEGER NOT NULL, events INTEGER NOT NULL,
        processed INTEGER NOT NULL, vectors INTEGER NOT NULL, shared INTEGER NOT NULL, disk_total INTEGER, disk_free INTEGER)""",
)

_B32 = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


def ulid(ts: float | None = None) -> str:
    """ULID — 앞 10자는 그 사건의 시각(밀리초)이라 id 차례가 시각 차례다(목록의 before 자리로 쓴다). 뒤 16자는 무작위."""
    ms = int((time.time() if ts is None else ts) * 1000)
    n = (ms << 80) | int.from_bytes(os.urandom(10), "big")
    return "".join(_B32[(n >> (5 * i)) & 31] for i in range(25, -1, -1))


def clip_utf8(s: str, max_bytes: int) -> str:
    """UTF-8 로 max_bytes 안의 앞부분 — 글자 중간에서 자르지 않는다."""
    b = s.encode("utf-8")
    return s if len(b) <= max_bytes else b[:max_bytes].decode("utf-8", "ignore")


def _meta_json(meta: dict | None) -> str | None:
    if not meta:
        return None
    s = json.dumps(meta, ensure_ascii=False, default=str)
    if len(s) <= META_MAX_CHARS:
        return s
    slim = json.loads(s)
    for a in slim.get("activity") or []:
        if isinstance(a, dict):
            for k in ("detail_full", "result_full", "result_preview"):
                a.pop(k, None)
    slim["meta_trimmed"] = True
    s = json.dumps(slim, ensure_ascii=False, default=str)
    return s if len(s) <= META_MAX_CHARS else json.dumps({"meta_trimmed": True, "meta_chars": len(s)})


class InteractionStore:
    def __init__(self, settings: Settings) -> None:
        self._path = Path(settings.resolve(settings.interactions_store_path))
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._max = max(1024, int(settings.interactions_output_max_bytes))
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(str(self._path), check_same_thread=False)
        self._conn.execute(f"PRAGMA busy_timeout={int(settings.conv_store_busy_timeout_s * 1000)}")
        try:
            mode = self._conn.execute("PRAGMA journal_mode=WAL").fetchone()[0]
        except sqlite3.OperationalError as exc:
            mode = f"실패 — {exc}"
        if str(mode).lower() != "wal":
            logger.warning("상호작용 원장을 WAL 로 바꾸지 못했다(%s) — 이번 기동은 종전 저널로 돈다 · %s", mode, self._path)
        with self._lock, self._conn:
            for stmt in _DDL:
                self._conn.execute(stmt)

    @property
    def path(self) -> Path:
        return self._path

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    # ── 넣기 ────────────────────────────────────────────────────────────────
    def _row(self, ev: dict) -> tuple:
        """사건 하나 → 표 한 줄. 글은 가리고 상한을 건다. output_chars · sha256 을 원천이 주었으면(게이트웨이 — 이미 자른 글) 그것을 쓴다."""
        out = ev.get("output")
        out = redact_text(out) if isinstance(out, str) else (None if out is None else redact_text(json.dumps(redact(out), ensure_ascii=False, default=str)))
        inp = ev.get("input")
        inp = redact_text(inp) if isinstance(inp, str) else (None if inp is None else json.dumps(redact(inp), ensure_ascii=False, default=str))
        meta = dict(ev.get("meta") or {})
        chars = ev.get("output_chars")
        sha = ev.get("output_sha256")
        if out is not None:
            if chars is None:
                chars = len(out)
            if sha is None:
                sha = hashlib.sha256(out.encode("utf-8")).hexdigest()
            clipped = clip_utf8(out, self._max)
            if clipped != out:
                meta["output_clipped"] = True
                out = clipped
        if inp is not None:
            clipped = clip_utf8(inp, self._max)
            if clipped != inp:
                meta["input_chars"] = len(inp)
                meta["input_clipped"] = True
                inp = clipped
        ts = int(ev.get("ts") or time.time())
        actor = (str(ev["actor"]).strip().lower() or None) if ev.get("actor") else None
        vals = {**ev, "id": ev.get("id") or ulid(ts), "ts": ts, "actor": actor, "input": inp, "output": out,
                "output_chars": chars, "output_sha256": sha, "meta": _meta_json(redact(meta))}
        return tuple(vals.get(c) for c in EVENT_COLS)

    def _erased(self) -> dict[str, int]:
        return {a: u for a, u in self._conn.execute("SELECT actor, upto FROM erase_marks")}

    def put_events(self, events: list[dict], *, update: bool = False) -> int:
        """사건 여럿을 한 트랜잭션으로 → 새로 들어간(또는 update 면 바뀐) 줄 수. 지우기 표지보다 앞선 그 사람의 사건은 넣지 않는다.
        update — 같은 (source, source_ref) 가 있으면 글 · meta 를 바꾼다(도구 검색 질의 — 뒤이은 호출이 나중에 붙는다 · 공유 대화 — 같은 세션 덮어쓰기).
        바뀐 것이 없으면 쓰지 않는다(WHERE)."""
        if not events:
            return 0
        rows = [self._row(e) for e in events]
        cols = ", ".join(EVENT_COLS)
        marks = ", ".join("?" for _ in EVENT_COLS)
        if update:
            sql = (f"INSERT INTO events ({cols}) VALUES ({marks}) ON CONFLICT(source, source_ref) DO UPDATE SET "
                   "ts = excluded.ts, actor = excluded.actor, client = excluded.client, input = excluded.input, "
                   "output = excluded.output, output_chars = excluded.output_chars, output_sha256 = excluded.output_sha256, "
                   "meta = excluded.meta, status = excluded.status "
                   "WHERE events.output_sha256 IS NOT excluded.output_sha256 OR events.meta IS NOT excluded.meta "
                   "OR events.input IS NOT excluded.input")
        else:
            sql = f"INSERT INTO events ({cols}) VALUES ({marks}) ON CONFLICT(source, source_ref) DO NOTHING"
        ia, it = EVENT_COLS.index("actor"), EVENT_COLS.index("ts")
        n = 0
        with self._lock, self._conn:
            erased = self._erased()
            for r in rows:
                if r[ia] and r[ia] in erased and r[it] <= erased[r[ia]]:
                    continue
                n += self._conn.execute(sql, r).rowcount
        return n

    # ── 가져오기 자리 ────────────────────────────────────────────────────────
    def cursor(self, source: str) -> str | None:
        with self._lock:
            row = self._conn.execute("SELECT cursor FROM ingest_cursors WHERE source = ?", (source,)).fetchone()
        return row[0] if row else None

    def set_cursor(self, source: str, cursor: str | None) -> None:
        with self._lock, self._conn:
            self._conn.execute("INSERT INTO ingest_cursors (source, cursor, updated) VALUES (?, ?, ?) "
                               "ON CONFLICT(source) DO UPDATE SET cursor = excluded.cursor, updated = excluded.updated",
                               (source, cursor, int(time.time())))

    # ── 공유한 Claude 대화(M2) ───────────────────────────────────────────────
    def put_shared(self, *, owner: str, session_id: str, title: str, client: str, messages: list[dict], kind: str,
                   raw: str | None, event: dict) -> dict:
        """같은 (주인, session_id) 는 덮어쓴다 → {id, created(새로 만들었나), chars}. 사건(surface shared_claude) 한 줄도 같은 트랜잭션에서
        넣거나 바꾼다 — 공유 대화도 내 기록 · 분석가 검색에 같은 줄로 보인다. 지우기 표지는 보지 않는다(지운 뒤 새로 보낸 것이다)."""
        owner = owner.strip().lower()
        now = int(time.time())
        blob = zlib.compress(json.dumps(messages, ensure_ascii=False).encode("utf-8"))
        rawz = zlib.compress(raw.encode("utf-8")) if raw is not None else None
        chars = sum(len(str(m.get("content") or "")) for m in messages)
        with self._lock, self._conn:
            got = self._conn.execute("SELECT id FROM shared_sessions WHERE owner = ? AND session_id = ?", (owner, session_id)).fetchone()
            sid = got[0] if got else uuid.uuid4().hex
            if got:
                self._conn.execute("UPDATE shared_sessions SET title = ?, client = ?, updated = ?, messages = ?, chars = ?, kind = ?, raw = ? "
                                   "WHERE id = ?", (title, client, now, blob, chars, kind, rawz, sid))
            else:
                self._conn.execute("INSERT INTO shared_sessions (id, owner, session_id, title, client, created, updated, messages, chars, "
                                   "kind, raw) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                                   (sid, owner, session_id, title, client, now, now, blob, chars, kind, rawz))
            row = self._row({**event, "ts": now, "actor": owner, "surface": "shared_claude", "client": client,
                             "source": "share", "source_ref": sid,
                             "meta": {**(event.get("meta") or {}), "shared_id": sid, "session_id": session_id, "kind": kind,
                                      "messages": len(messages), "chars": chars}})
            cols = ", ".join(EVENT_COLS)
            self._conn.execute(
                f"INSERT INTO events ({cols}) VALUES ({', '.join('?' for _ in EVENT_COLS)}) ON CONFLICT(source, source_ref) DO UPDATE SET "
                "ts = excluded.ts, client = excluded.client, input = excluded.input, output = excluded.output, "
                "output_chars = excluded.output_chars, output_sha256 = excluded.output_sha256, meta = excluded.meta", row)
        return {"id": sid, "created": not got, "chars": chars}

    def shared(self, sid: str, owner: str | None = None, *, with_raw: bool = False) -> dict | None:
        """공유 대화 하나 — owner 를 주면 그 사람 것만(남의 것은 없는 것과 같다)."""
        q = "SELECT id, owner, session_id, title, client, created, updated, messages, chars, kind, raw FROM shared_sessions WHERE id = ?"
        args: tuple = (sid,)
        if owner is not None:
            q += " AND owner = ?"
            args = (sid, owner.strip().lower())
        with self._lock:
            r = self._conn.execute(q, args).fetchone()
        if r is None:
            return None
        out = {"id": r[0], "owner": r[1], "session_id": r[2], "title": r[3], "client": r[4], "created": r[5], "updated": r[6],
               "messages": json.loads(zlib.decompress(r[7]).decode("utf-8")), "chars": r[8], "kind": r[9], "raw_available": r[10] is not None}
        if with_raw and r[10] is not None:
            out["raw"] = zlib.decompress(r[10]).decode("utf-8")
        return out

    # ── 읽기 ────────────────────────────────────────────────────────────────
    @staticmethod
    def _like(q: str) -> str:
        return "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"

    def search(self, *, actor: str | None = None, q: str = "", surface: str = "", app: str = "", status: str = "",
               since: int | None = None, until: int | None = None, before: str = "", limit: int = 50) -> dict:
        """사건 목록(새것 먼저) — 글은 앞부분만(preview). actor 를 주면 그 사람 것만. before 는 앞 쪽의 마지막 id(ULID 차례 = 시각 차례)."""
        where, args = [], []
        if actor is not None:
            where.append("actor = ?")
            args.append(actor.strip().lower())
        if surface:
            where.append("surface = ?")
            args.append(surface)
        if app:
            where.append("app = ?")
            args.append(app)
        if status:
            where.append("status = ?")
            args.append(status)
        if since is not None:
            where.append("ts >= ?")
            args.append(int(since))
        if until is not None:
            where.append("ts < ?")
            args.append(int(until))
        if before:
            where.append("id < ?")
            args.append(before)
        if q.strip():
            like = self._like(q.strip())
            where.append("(input LIKE ? ESCAPE '\\' OR output LIKE ? ESCAPE '\\' OR tool LIKE ? ESCAPE '\\')")
            args += [like, like, like]
        lim = max(1, min(200, int(limit)))
        sql = ("SELECT id, ts, surface, actor, affiliation, client, conv_id, app, tool, model, status, ms, via, "
               f"substr(input, 1, {PREVIEW_IN}), substr(output, 1, {PREVIEW_OUT}), output_chars FROM events"
               + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY id DESC LIMIT ?")
        with self._lock:
            rows = self._conn.execute(sql, (*args, lim + 1)).fetchall()
        keys = ("id", "ts", "surface", "actor", "affiliation", "client", "conv_id", "app", "tool", "model", "status", "ms", "via",
                "input_preview", "output_preview", "output_chars")
        items = [dict(zip(keys, r, strict=True)) for r in rows[:lim]]
        return {"items": items, "more": len(rows) > lim, "next_before": items[-1]["id"] if len(rows) > lim else None}

    def get(self, eid: str, actor: str | None = None) -> dict | None:
        """사건 하나의 원문 — actor 를 주면 그 사람 것만(남의 것은 없는 것과 같다)."""
        q = f"SELECT {', '.join(EVENT_COLS)} FROM events WHERE id = ?"
        args: tuple = (eid,)
        if actor is not None:
            q += " AND actor = ?"
            args = (eid, actor.strip().lower())
        with self._lock:
            r = self._conn.execute(q, args).fetchone()
        if r is None:
            return None
        d = dict(zip(EVENT_COLS, r, strict=True))
        d["meta"] = json.loads(d["meta"]) if d["meta"] else None
        return d

    def audit(self, *, viewer: str, owner: str | None, action: str, event_id: str | None = None, shared_id: str | None = None) -> None:
        with self._lock, self._conn:
            self._conn.execute("INSERT INTO view_audit (ts, viewer, owner, event_id, shared_id, action) VALUES (?, ?, ?, ?, ?, ?)",
                               (int(time.time()), viewer.strip().lower(), (owner or "").strip().lower() or None, event_id, shared_id, action))

    def audit_rows(self, limit: int = 100) -> list[dict]:
        with self._lock:
            rows = self._conn.execute("SELECT ts, viewer, owner, event_id, shared_id, action FROM view_audit ORDER BY n DESC LIMIT ?",
                                      (max(1, min(500, limit)),)).fetchall()
        return [dict(zip(("ts", "viewer", "owner", "event_id", "shared_id", "action"), r, strict=True)) for r in rows]

    # ── 지우기(본인 청구 — contract §2) ──────────────────────────────────────
    def _cascade(self, where: str, args: tuple) -> dict:
        """사건을 지울 때 그 사건의 가공본 · 임베딩 · 지식 후보를 함께 지운다(PLAN 4-3 — 원문 id 를 가리킨 것은 한 번에). 부르는 쪽이 잠금 ·
        트랜잭션 안이다. 지식 후보는 아직 보내지 않았으면 지우고, 이미 AIDataHub 로 보냈으면 지울 수 없어 source_erased 로 표시한다(IX-27)."""
        sub = f"SELECT id FROM events WHERE {where}"
        vec = self._conn.execute(f"DELETE FROM processed_vectors WHERE event_id IN ({sub})", args).rowcount
        proc = self._conn.execute(f"DELETE FROM processed WHERE event_id IN ({sub})", args).rowcount
        cands = [r[0] for r in self._conn.execute(f"SELECT DISTINCT cand_id FROM knowledge_sources WHERE event_id IN ({sub})", args)]
        dropped = flagged = 0
        for cid in cands:
            st = self._conn.execute("SELECT state FROM knowledge_candidates WHERE id = ?", (cid,)).fetchone()
            if st is not None and st[0] == "sent":
                flagged += self._conn.execute("UPDATE knowledge_candidates SET source_erased = 1, updated = ? WHERE id = ?",
                                              (int(time.time()), cid)).rowcount
            else:
                dropped += self._conn.execute("DELETE FROM knowledge_candidates WHERE id = ?", (cid,)).rowcount
                self._conn.execute("DELETE FROM knowledge_sources WHERE cand_id = ?", (cid,))
        self._conn.execute(f"DELETE FROM knowledge_sources WHERE event_id IN ({sub})", args)
        ev = self._conn.execute(f"DELETE FROM events WHERE {where}", args).rowcount
        return {"events": ev, "processed": proc, "vectors": vec, "knowledge_dropped": dropped, "knowledge_flagged": flagged}

    def erase(self, actor: str) -> dict:
        """그 사람의 사건 · 공유 대화를 지우고 지우기 표지를 지금 시각으로 남긴다 → 지운 수. 사건의 가공본 · 임베딩 · 지식 후보도 함께다(_cascade).
        열람 감사는 지우지 않는다(누가 봤는지는 남는다)."""
        a = actor.strip().lower()
        now = int(time.time())
        with self._lock, self._conn:
            got = self._cascade("actor = ?", (a,))
            sh = self._conn.execute("DELETE FROM shared_sessions WHERE owner = ?", (a,)).rowcount
            self._conn.execute("INSERT INTO erase_marks (actor, upto) VALUES (?, ?) ON CONFLICT(actor) DO UPDATE SET upto = excluded.upto",
                               (a, now))
        return {**got, "shared": sh, "upto": now}

    def purge_risk(self, project_ids: list[str], target_keys: list[str]) -> dict:
        """리스크 앱이 폐기한 과제의 줄(source risk — meta 의 과제 id 또는 대상 열쇠가 맞는 것)을 원문 · 가공본 · 임베딩까지 지운다(IX-24).
        같은 목록이 다시 와도 지울 것이 없을 뿐이다(멱등)."""
        pids = sorted({str(p) for p in project_ids if p})
        keys = sorted({str(k) for k in target_keys if k})
        if not pids and not keys:
            return {"events": 0, "processed": 0, "vectors": 0, "knowledge_dropped": 0, "knowledge_flagged": 0}
        conds, args = [], []
        for col, vals in (("$.project.project_id", pids), ("$.target.target_key", keys)):
            for i in range(0, len(vals), 500):
                chunk = vals[i:i + 500]
                conds.append(f"json_extract(meta, '{col}') IN ({', '.join('?' for _ in chunk)})")
                args += chunk
        where = f"source = 'risk' AND ({' OR '.join(conds)})"    # meta 는 늘 _meta_json 이 쓴 JSON 이거나 NULL 이다
        with self._lock, self._conn:
            return self._cascade(where, tuple(args))

    # ── 가공층(M5 — IX-25) ───────────────────────────────────────────────────
    def unprocessed(self, after_rowid: int, lookback: int, limit: int) -> tuple[list[dict], int]:
        """가공본이 없는 사건 — 넣은 차례(events.rowid). (사건 목록, 다음 자리). 끝 줄이 지워져 rowid 가 다시 쓰이는 틈은 자리를
        max(rowid) 로 내리고 lookback 만큼 되돌아본다(대화 저장소 수집과 같은 꼴). 글은 앞부분 READ_MAX 자만 읽는다."""
        cols = ("id", "ts", "surface", "actor", "affiliation", "conv_id", "turn_id", "app", "tool", "model", "status", "meta", "source")
        with self._lock:
            top = self._conn.execute("SELECT COALESCE(MAX(rowid), 0) FROM events").fetchone()[0]
            start = max(0, min(int(after_rowid), top) - max(0, int(lookback)))
            rows = self._conn.execute(
                f"SELECT e.rowid, {', '.join('e.' + c for c in cols)}, substr(e.input, 1, {READ_MAX}), substr(e.output, 1, {READ_MAX}) "
                "FROM events e LEFT JOIN processed p ON p.event_id = e.id WHERE e.rowid > ? AND p.event_id IS NULL "
                "ORDER BY e.rowid LIMIT ?", (start, max(1, int(limit)))).fetchall()
        out = []
        for r in rows:
            d = dict(zip(("_rowid", *cols, "input", "output"), r, strict=True))
            try:
                d["meta"] = json.loads(d["meta"]) if d["meta"] else {}
            except ValueError:
                d["meta"] = {}
            out.append(d)
        # 한 쪽이 다 차지 않았으면 창 뒤의 것은 모두 가공됐다 — 자리는 지금 끝. 찼으면 마지막으로 읽은 자리(다음 부름이 거기서 잇는다).
        return out, (top if len(out) < max(1, int(limit)) else out[-1]["_rowid"])

    def conv_neighbors(self, conv_id: str, before_seq: int, n: int = 6) -> list[dict]:
        """같은 대화(대화 저장소 원천)에서 이 차례 앞의 사건 n 개(가까운 것 먼저) — 다시 물음 · 확인 거절 판정과 답의 앞 질문."""
        with self._lock:
            rows = self._conn.execute(
                f"SELECT id, ts, turn_id, substr(input, 1, {READ_MAX}), substr(output, 1, {READ_MAX}), meta FROM events "
                "WHERE conv_id = ? AND source = 'conversations' AND CAST(turn_id AS INTEGER) < ? "
                "ORDER BY CAST(turn_id AS INTEGER) DESC LIMIT ?", (conv_id, int(before_seq), n)).fetchall()
        out = []
        for eid, ts, turn, inp, outp, meta in rows:
            try:
                m = json.loads(meta) if meta else {}
            except ValueError:
                m = {}
            out.append({"id": eid, "ts": ts, "turn_id": turn, "input": inp, "output": outp, "meta": m})
        return out

    def put_processed(self, rows: list[dict]) -> int:
        """가공본 여럿 — 이미 있는 사건은 건너뛴다(규칙 단계는 새 사건만 넣는다). 원문이 없는(그 사이 지운) 사건은 넣지 않는다."""
        now = int(time.time())
        vals = []
        for r in rows:
            ts = int(r.get("ts") or now)
            d = {"role": None, "pseudo": None, "affiliation": None, "app": None, "tool": None, "status": None, "masked_input": None,
                 "masked_output": None, "intent": None, "topic": None, "summary": None, "llm_state": "skip", "llm_tries": 0,
                 "llm_model": None, "llm_error": None, "rule_ver": 0, **r, "ts": ts,
                 "day": r.get("day") or time.strftime("%Y-%m-%d", time.gmtime(ts + 9 * 3600)),
                 "signals": json.dumps(list(r.get("signals") or []), ensure_ascii=False), "processed_at": now}
            vals.append(tuple(d.get(c) for c in PROCESSED_COLS))
        if not vals:
            return 0
        sql = (f"INSERT INTO processed ({', '.join(PROCESSED_COLS)}) SELECT {', '.join('?' for _ in PROCESSED_COLS)} "
               "WHERE EXISTS (SELECT 1 FROM events WHERE id = ?) ON CONFLICT(event_id) DO NOTHING")
        n = 0
        with self._lock, self._conn:
            for v in vals:
                n += self._conn.execute(sql, (*v, v[0])).rowcount
        return n

    def llm_pending(self, limit: int, max_tries: int) -> list[dict]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT event_id, surface, role, masked_input, masked_output, llm_tries FROM processed WHERE llm_state = 'pending' "
                "AND llm_tries < ? ORDER BY ts LIMIT ?", (int(max_tries), max(1, int(limit)))).fetchall()
        return [dict(zip(("event_id", "surface", "role", "masked_input", "masked_output", "llm_tries"), r, strict=True)) for r in rows]

    def set_llm(self, event_id: str, *, ok: bool, summary: str | None = None, topic: str | None = None, intent: str | None = None,
                no_evidence: bool = False, model: str | None = None, error: str | None = None, max_tries: int = 3) -> None:
        """LLM 칸을 채운다. 실패면 시도 수만 올리고 max_tries 에 닿으면 failed(다시 부르지 않는다). 근거 없음이면 신호에 no_evidence 를 더하고
        ok 를 뺀다(실패 신호와 성공은 함께 서지 않는다)."""
        with self._lock, self._conn:
            row = self._conn.execute("SELECT signals, llm_tries FROM processed WHERE event_id = ?", (event_id,)).fetchone()
            if row is None:
                return
            if not ok:
                tries = int(row[1]) + 1
                self._conn.execute("UPDATE processed SET llm_tries = ?, llm_error = ?, llm_model = ?, llm_state = ? WHERE event_id = ?",
                                   (tries, (error or "")[:300], model, "failed" if tries >= max_tries else "pending", event_id))
                return
            sig = [x for x in json.loads(row[0] or "[]") if isinstance(x, str)]
            if no_evidence and "no_evidence" not in sig:
                sig = [x for x in sig if x != "ok"] + ["no_evidence"]
            self._conn.execute("UPDATE processed SET summary = ?, topic = ?, intent = ?, signals = ?, llm_state = 'done', llm_model = ?, "
                               "llm_error = NULL, llm_tries = llm_tries + 1 WHERE event_id = ?",
                               (summary, topic, intent, json.dumps(sig, ensure_ascii=False), model, event_id))

    def embed_pending(self, limit: int) -> list[tuple[str, str]]:
        with self._lock:
            return [tuple(r) for r in self._conn.execute(
                "SELECT p.event_id, p.summary FROM processed p LEFT JOIN processed_vectors v ON v.event_id = p.event_id "
                "WHERE p.summary IS NOT NULL AND p.summary <> '' AND v.event_id IS NULL ORDER BY p.ts LIMIT ?", (max(1, int(limit)),))]

    def put_vectors(self, rows: list[tuple[str, str, list[float]]]) -> int:
        """요지 임베딩 — (사건 id, 공간 표지, 벡터). 가공본이 없는(그 사이 지운) 사건은 넣지 않는다."""
        now = int(time.time())
        n = 0
        with self._lock, self._conn:
            for eid, tag, vec in rows:
                n += self._conn.execute(
                    "INSERT INTO processed_vectors (event_id, tag, dim, vec, ts) SELECT ?, ?, ?, ?, ? "
                    "WHERE EXISTS (SELECT 1 FROM processed WHERE event_id = ?) ON CONFLICT(event_id) DO UPDATE SET tag = excluded.tag, "
                    "dim = excluded.dim, vec = excluded.vec, ts = excluded.ts",
                    (eid, tag, len(vec), struct.pack(f"<{len(vec)}f", *vec), now, eid)).rowcount
        return n

    def processed_get(self, event_id: str) -> dict | None:
        with self._lock:
            r = self._conn.execute(f"SELECT {', '.join(PROCESSED_COLS)} FROM processed WHERE event_id = ?", (event_id,)).fetchone()
        if r is None:
            return None
        d = dict(zip(PROCESSED_COLS, r, strict=True))
        d["signals"] = json.loads(d["signals"] or "[]")
        return d

    def processed_count(self) -> int:
        with self._lock:
            return int(self._conn.execute("SELECT COUNT(*) FROM processed").fetchone()[0])

    def vector_count(self) -> int:
        with self._lock:
            return int(self._conn.execute("SELECT COUNT(*) FROM processed_vectors").fetchone()[0])

    def layer_stats(self) -> dict:
        """가공층의 수 — LLM 상태별 · 임베딩 수(분석가 화면 머리)."""
        with self._lock:
            by = dict(self._conn.execute("SELECT llm_state, COUNT(*) FROM processed GROUP BY llm_state").fetchall())
            vec = self._conn.execute("SELECT COUNT(*) FROM processed_vectors").fetchone()[0]
        return {"processed": sum(by.values()), "llm": by, "vectors": vec}

    def processed_rows(self, *, since_day: str, cols: tuple[str, ...], where: str = "", args: tuple = (), limit: int = 200_000) -> list[tuple]:
        """집계 · 실패 지도가 읽는 가공본 칸 — 원문 칸(events)은 읽지 않는다."""
        bad = [c for c in cols if c not in PROCESSED_COLS]
        if bad:
            raise ValueError(f"가공본에 없는 칸: {bad}")
        with self._lock:
            return self._conn.execute(f"SELECT {', '.join(cols)} FROM processed WHERE day >= ?{' AND ' + where if where else ''} "
                                      "ORDER BY ts LIMIT ?", (since_day, *args, int(limit))).fetchall()

    def events_rows(self, *, surface: str, since: int, limit: int) -> list[dict]:
        """내보내기가 읽는 원문 사건(입력 · 글 앞부분 · meta) — 부르는 쪽이 가린 뒤에만 내보낸다."""
        with self._lock:
            rows = self._conn.execute(
                f"SELECT id, ts, conv_id, turn_id, substr(input, 1, {READ_MAX}), substr(output, 1, {READ_MAX}), meta FROM events "
                "WHERE surface = ? AND ts >= ? ORDER BY ts DESC LIMIT ?", (surface, int(since), int(limit))).fetchall()
        out = []
        for eid, ts, cid, turn, inp, outp, meta in rows:
            try:
                m = json.loads(meta) if meta else {}
            except ValueError:
                m = {}
            out.append({"id": eid, "ts": ts, "conv_id": cid, "turn_id": turn, "input": inp, "output": outp, "meta": m})
        return out

    # ── 지식 후보 큐(M6 — IX-27) ─────────────────────────────────────────────
    def knowledge_add(self, *, proposed_by: str, title: str, question: str, answer: str, event_ids: list[str],
                      agent_key: str | None = None, note: str | None = None) -> dict:
        now = int(time.time())
        cid = uuid.uuid4().hex
        with self._lock, self._conn:
            have = [e for e in dict.fromkeys(event_ids) if self._conn.execute("SELECT 1 FROM events WHERE id = ?", (e,)).fetchone()]
            self._conn.execute(f"INSERT INTO knowledge_candidates ({', '.join(KNOWLEDGE_COLS)}) VALUES ({', '.join('?' for _ in KNOWLEDGE_COLS)})",
                               (cid, now, proposed_by.strip().lower(), title, question, answer, agent_key, note, "proposed", None, None, None,
                                None, None, None, 0, now))
            for e in have:
                self._conn.execute("INSERT OR IGNORE INTO knowledge_sources (cand_id, event_id) VALUES (?, ?)", (cid, e))
        return {"id": cid, "sources": len(have)}

    def knowledge_get(self, cid: str) -> dict | None:
        with self._lock:
            r = self._conn.execute(f"SELECT {', '.join(KNOWLEDGE_COLS)} FROM knowledge_candidates WHERE id = ?", (cid,)).fetchone()
            src = [x[0] for x in self._conn.execute("SELECT event_id FROM knowledge_sources WHERE cand_id = ? ORDER BY event_id", (cid,))]
        if r is None:
            return None
        d = dict(zip(KNOWLEDGE_COLS, r, strict=True))
        d["aidh_record"] = json.loads(d["aidh_record"]) if d["aidh_record"] else None
        d["source_erased"] = bool(d["source_erased"])
        return {**d, "event_ids": src}

    def knowledge_list(self, state: str = "", limit: int = 100) -> list[dict]:
        q = f"SELECT id FROM knowledge_candidates{' WHERE state = ?' if state else ''} ORDER BY created DESC LIMIT ?"
        with self._lock:
            ids = [r[0] for r in self._conn.execute(q, ((state,) if state else ()) + (max(1, min(500, int(limit))),))]
        return [x for x in (self.knowledge_get(i) for i in ids) if x]

    def knowledge_set(self, cid: str, *, expect: tuple[str, ...], **cols) -> bool:
        """상태가 expect 가운데 하나일 때만 칸을 바꾼다(두 승인자가 겹쳐 눌러도 한 번) → 바꿨나."""
        bad = [c for c in cols if c not in KNOWLEDGE_COLS or c in ("id", "created", "proposed_by")]
        if bad:
            raise ValueError(f"바꿀 수 없는 칸: {bad}")
        if "aidh_record" in cols and cols["aidh_record"] is not None:
            cols["aidh_record"] = json.dumps(cols["aidh_record"], ensure_ascii=False)
        sets = ", ".join(f"{c} = ?" for c in cols) + ", updated = ?"
        with self._lock, self._conn:
            return self._conn.execute(f"UPDATE knowledge_candidates SET {sets} WHERE id = ? AND state IN ({', '.join('?' for _ in expect)})",
                                      (*cols.values(), int(time.time()), cid, *expect)).rowcount == 1

    # ── 용량(M7 — IX-28) ─────────────────────────────────────────────────────
    def file_bytes(self) -> tuple[int, int]:
        """(원장 파일, WAL 파일) 바이트 — 없으면 0."""
        def size(p: Path) -> int:
            try:
                return p.stat().st_size
            except OSError:
                return 0
        return size(self._path), size(self._path.with_name(self._path.name + "-wal"))

    def capacity_snapshot(self, day: str, disk: tuple[int, int] | None) -> dict:
        """그날(KST) 한 줄 — 원장 파일 · WAL · 줄 수 · 디스크(전체, 남은). 같은 날 다시 부르면 바꿔 쓴다."""
        db, wal = self.file_bytes()
        with self._lock, self._conn:
            n = {t: self._conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                 for t in ("events", "processed", "processed_vectors", "shared_sessions")}
            row = {"day": day, "ts": int(time.time()), "db_bytes": db, "wal_bytes": wal, "events": n["events"], "processed": n["processed"],
                   "vectors": n["processed_vectors"], "shared": n["shared_sessions"], "disk_total": disk[0] if disk else None,
                   "disk_free": disk[1] if disk else None}
            self._conn.execute(f"INSERT INTO capacity_daily ({', '.join(row)}) VALUES ({', '.join('?' for _ in row)}) ON CONFLICT(day) DO UPDATE SET "
                               + ", ".join(f"{k} = excluded.{k}" for k in row if k != "day"), tuple(row.values()))
        return row

    def capacity_rows(self, limit: int = 90) -> list[dict]:
        cols = ("day", "ts", "db_bytes", "wal_bytes", "events", "processed", "vectors", "shared", "disk_total", "disk_free")
        with self._lock:
            rows = self._conn.execute(f"SELECT {', '.join(cols)} FROM capacity_daily ORDER BY day DESC LIMIT ?", (int(limit),)).fetchall()
        return [dict(zip(cols, r, strict=True)) for r in reversed(rows)]

    def counts(self) -> dict:
        with self._lock:
            ev = self._conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
            sh = self._conn.execute("SELECT COUNT(*) FROM shared_sessions").fetchone()[0]
        return {"events": ev, "shared": sh}
