# 이메일 로컬 계정 원장(SQLite) — SSO 지연 브리지. 계정 행은 SSO 전환 후에도 남는다.
"""Local email-account store.

conv_store 와 같은 패턴(stdlib sqlite3 + threading.Lock). 이메일이 영구 키(subject)다 —
나중에 SSO 가 붙으면 단언의 email 로 이 행을 찾아 연결하고(note_sso_login), 로그인
수단(auth_source)만 갱신한다. 비밀번호는 stdlib scrypt(의존성 無).
"""
import base64
import copy
import hashlib
import hmac
import json
import logging
import os
import secrets
import sqlite3
import threading
import time
from collections import Counter
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

from app.access.policy import ADMIN_GROUP
from app.auth.conn_crypt import ConnCipher
from app.config import Settings

log = logging.getLogger("hwax.user_store")
HUB_VIEW_REV = 1                 # 저장한 보기 글의 판(_migrate_hub_views) — 영역 표가 바뀌어 옮길 일이 생기면 올린다

_SCRYPT_N, _SCRYPT_R, _SCRYPT_P = 2**14, 8, 1
LOCK_AFTER_FAILS = 5          # 연속 실패 이 횟수에서 잠금
LOCK_SECONDS = 600            # 10분
SSO_GROUPS_MAX = 500          # 한 사람에게서 보관하는 SSO 그룹 수
SSO_GROUP_LEN = 256           # 그룹 값 하나의 글자 수
_KST = timezone(timedelta(hours=9))


def _now() -> int:
    return int(datetime.now(tz=UTC).timestamp())


def _iso_kst(ts: int | None) -> str | None:
    return datetime.fromtimestamp(ts, tz=_KST).isoformat() if ts else None


def hash_password(pw: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(pw.encode(), salt=salt, n=_SCRYPT_N, r=_SCRYPT_R, p=_SCRYPT_P)
    return (f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}"
            f"${base64.b64encode(salt).decode()}${base64.b64encode(dk).decode()}")


def verify_password(pw: str, stored: str) -> bool:
    try:
        _, n, r, p, salt_b64, dk_b64 = stored.split("$")
        dk = hashlib.scrypt(pw.encode(), salt=base64.b64decode(salt_b64),
                            n=int(n), r=int(r), p=int(p))
        return hmac.compare_digest(dk, base64.b64decode(dk_b64))
    except (ValueError, TypeError):
        return False


def norm_email(email: str) -> str:
    return email.strip().lower()


class UserStore:
    def __init__(self, settings: Settings) -> None:
        raw = getattr(settings, "user_store_path", None) or "data/users.sqlite"
        path = Path(settings.resolve(raw))
        path.parent.mkdir(parents=True, exist_ok=True)
        # 연결 하나를 스레드풀이 나눠 쓴다(check_same_thread=False) — 읽기도 잠가야 한다. 권한을
        # 요청마다 계산하면서 get() 이 모든 요청에서 동시에 돌자 'bad parameter or other API
        # misuse'·열 개수 불일치로 500 이 났다(dev 실측). 쓰기 안에서 get() 을 부르므로 재진입 잠금.
        self._lock = threading.RLock()
        # 권한을 요청마다 계산하면서 get() 이 **모든 요청**의 임계경로가 됐다. 연결 하나를 락으로
        # 직렬화하므로 사람이 늘수록 여기서 줄을 선다. 아주 짧은 TTL 로 같은 사람의 연속 조회를
        # 합친다 — 쓰기는 _commit 이 epoch 를 올려 **즉시** 무효화하므로, 관리자가 권한을 바꾸면
        # 그 순간부터 새 값이다(TTL 은 '아무도 안 고쳤을 때'만 의미가 있다). 0 이면 캐시 끔.
        self._row_ttl = float(os.environ.get("USER_ROW_TTL_S", "3") or 0)
        self._row_cache: dict[str, tuple[float, int, dict | None]] = {}
        self._epoch = 0
        self._conn = sqlite3.connect(str(path), check_same_thread=False)
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS users ("
            "email TEXT PRIMARY KEY, name TEXT NOT NULL, pw_hash TEXT, "
            "groups TEXT NOT NULL DEFAULT '[]', "          # JSON 배열 — require_role 이 보는 역할
            "status TEXT NOT NULL DEFAULT 'pending', "     # pending | active | disabled
            "auth_source TEXT NOT NULL DEFAULT 'local', "  # local | sso — 마지막 로그인 수단
            "created_at INTEGER NOT NULL, approved_at INTEGER, approved_by TEXT, "
            "last_login_at INTEGER, failed_count INTEGER NOT NULL DEFAULT 0, "
            "locked_until INTEGER NOT NULL DEFAULT 0)"
        )
        # 부서 — 가입 폼 입력(또는 RA 연동 시 자동 채움). 기존 DB 는 컬럼 추가 마이그레이션.
        self._add_column("department", "TEXT NOT NULL DEFAULT ''")
        # 소속·개별 허가 — 권한 계산의 입력(docs/access-control). 소속은 관리자만 정한다 — 부서(자유
        # 텍스트, 본인 입력)와 따로 둔다. 본인이 바꿀 수 있는 값이 권한이 되면 스스로 올릴 수 있다.
        self._add_column("affiliation", "TEXT NOT NULL DEFAULT ''")
        self._add_column("grants", "TEXT NOT NULL DEFAULT '[]'")
        # 허브에서 끈 앱(게이트웨이 앱 키 JSON 배열) — 본인이 고른다. 도구를 **덜 보게만** 하므로 본인이 바꿔도 되지만
        # 권한(grants)과 섞지 않는다(docs/mcp-app-toggle D-5). 게이트웨이가 개인 MCP 시야에서 숨긴다.
        self._add_column("hub_muted_apps", "TEXT NOT NULL DEFAULT '[]'")
        # 개인 Claude 보기(full · bundle:<영역>,… · light — app/access/hub_view.py 의 글) — 본인이 고른다. 끄기와 같은 자리다(선호이지 권한이
        # 아니다 — 목록만 줄이고 검색 · 부르기는 그대로, docs/request-1029 E-4). 빈 값은 전체다.
        self._add_column("hub_view", "TEXT NOT NULL DEFAULT ''")
        # 보기 글의 판(HUB_VIEW_REV) — 영역 표가 바뀌어 저장한 묶음을 옮겨 줄 때 한 번만 옮기려고 둔다. 새로 저장한 글은 그때의 판이다.
        self._add_column("hub_view_rev", "INTEGER NOT NULL DEFAULT 0")
        self._migrate_hub_views()
        # 업데이트 이력 '본 날짜'(ISO) — 종전엔 브라우저 저장소에만 있어 새 PC·캐시 삭제 뒤 첫 로그인에
        # '마지막으로 보신 뒤' 가 비어 처음 온 사람처럼 다뤄졌다(docs/ui-refresh 단계 4). 앞으로만 간다.
        self._add_column("changelog_seen", "TEXT NOT NULL DEFAULT ''")
        # 부서 코드(IdP 의 DeptId) — 표시용 department 와 따로 둔다. 한 칸에 받으면 사람이 적은 부서명이 코드로 덮인다(10차 요청 §7).
        self._add_column("dept_id", "TEXT NOT NULL DEFAULT ''")
        # 사번(IdP 의 Sabun) — 정지를 이메일뿐 아니라 사번으로도 본다(disabled_by_sabun). 이메일이 바뀌어도 같은 사람이다(10차 요청 §6).
        self._add_column("sabun", "TEXT NOT NULL DEFAULT ''")
        # 정지 시각 — 정지는 그 시각까지 낸 세션(refresh)을 죽인다. 되살려도 지우지 않는다 — /auth/refresh 가 토큰의 iat 와 견줘,
        # 정지 전에 낸 refresh 는 되살린 뒤에도 받지 않는다(docs/request_1015.md K2-6 후속). 이 칸이 생기기 전에 정지된 행은
        # 처음 열 때 한 번 채운다 — 0 이면 정지 전·후를 가를 수 없다(WHERE disabled_at = 0 이라 다시 열어도 밀리지 않는다).
        self._add_column("disabled_at", "INTEGER NOT NULL DEFAULT 0")
        self._conn.execute("UPDATE users SET disabled_at = ? WHERE status = 'disabled' AND disabled_at = 0", (_now(),))
        # 허가 요청 — 사용자가 내 권한 페이지에서 보내고 관리자가 승인·거절한다.
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS access_requests ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT NOT NULL, key TEXT NOT NULL, "
            # status: pending | approved | rejected
            "note TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'pending', "
            "created_at INTEGER NOT NULL, decided_at INTEGER, decided_by TEXT)"
        )
        # 외부 서비스 연결 토큰(예: Report Archive PAT) — 사용자가 등록, 게이트웨이가 소비.
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS connections ("
            "email TEXT NOT NULL, service TEXT NOT NULL, token TEXT NOT NULL, "
            "workspace TEXT NOT NULL DEFAULT '', "   # RA 부서(워크스페이스) slug — 호출 헤더용
            "created_at INTEGER NOT NULL, PRIMARY KEY (email, service))"
        )
        # 배선 설정의 '확인함' — 포털이 스스로 확인할 수 없는 항목(manual)은 사람이 했다고 표시해야 상자에서
        # 빠진다. 종전엔 영원히 남아 '늘 노란 상자' 가 됐다(docs/ui-refresh 단계 4). 누가·언제를 같이 남긴다.
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS setup_acks ("
            "id TEXT PRIMARY KEY, by TEXT NOT NULL, at INTEGER NOT NULL)"
        )
        # SSO 가 보낸 그룹 — **보기만** 한다(docs/sso-groups-view). users 에 칸으로 두지 않는다: 권한 계산·토큰·목록이 그 행을 읽는다.
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS sso_groups ("
            "email TEXT PRIMARY KEY, total INTEGER, "       # 자르기 전 개수 — NULL 이면 그 로그인에 항목이 오지 않았다
            "truncated INTEGER NOT NULL DEFAULT 0, groups TEXT NOT NULL DEFAULT '[]', at INTEGER NOT NULL)"
        )
        self._commit()
        # 연결 토큰 암호화(docs/request-1027 HP-05 · 사용자 결정 D-5) — 쓸 때 잠그고 읽을 때 푼다. 옛 평문 행은 여기서 제자리에서 바꾼다.
        self._cipher = ConnCipher(settings.resolve(getattr(settings, "conn_key_path", None) or "secrets/conn.key"))
        self._encrypt_plain_connections()

    def _encrypt_plain_connections(self) -> None:
        """평문으로 남은 연결 토큰을 암호문으로 바꾸고, 풀 수 없는 암호문(키를 잃었다)이 있으면 몇 건인지 크게 남긴다(값은 찍지 않는다)."""
        with self._lock:
            rows = self._conn.execute("SELECT rowid, token FROM connections").fetchall()
            plain = [(rid, tok) for rid, tok in rows if not self._cipher.is_enc(tok)]
            for rid, tok in plain:
                self._conn.execute("UPDATE connections SET token = ? WHERE rowid = ?", (self._cipher.encrypt(tok), rid))
            if plain:
                self._commit()
        lost = sum(1 for _rid, tok in rows if self._cipher.is_enc(tok) and self._cipher.decrypt(tok) is None)
        if plain:
            log.info("연결 토큰 %d건을 암호문으로 바꿨다(HP-05)", len(plain))
        if lost:
            log.error("연결 토큰 %d건을 풀 수 없다 — 암호 키(%s)가 바뀌었거나 없어졌다. 비밀 묶음(backup-local secrets)의 "
                      "portal/backend/secrets/conn.key 를 되살리거나, 그 사람들이 '외부 연결' 에서 다시 등록한다", lost, self._cipher.path)

    def _plain(self, stored: str, email: str, service: str) -> str | None:
        tok = self._cipher.decrypt(stored)
        if tok is None:
            log.warning("연결 토큰을 풀 수 없다(%s · %s) — 등록이 없는 것으로 본다(암호 키가 바뀌었다)", service, norm_email(email))
        return tok

    def _migrate_hub_views(self) -> None:
        """저장한 묶음 보기를 지금 영역 표로 옮긴다 — 판(hub_view_rev)이 낮은 줄만 한 번. 1 판(12-04 TS-22): ODB 허브 · 개발실 체크리스트가 cad 에서
        새 영역 ecad 로 옮겼다 — 그 전에 cad 를 고른 사람의 목록에서 두 앱이 말없이 빠졌다(반대 검토). 그 사람의 묶음에 ecad 를 더한다(새 화면에서
        cad 만 고른 사람은 판 1 로 저장돼 옮기지 않는다 — 역할 「디지털 워커」 는 회로를 뺀다, 사용자 결정)."""
        from app.access.hub_view import AREAS_MAX, format_view, parse_view  # noqa: PLC0415 — 늦은 import(순환 회피)
        moved = 0
        with self._lock:
            rows = self._conn.execute("SELECT email, hub_view FROM users WHERE hub_view_rev < ?", (HUB_VIEW_REV,)).fetchall()
            for email, raw in rows:
                v = parse_view(raw)
                new = raw
                if v and v[0] == "bundle" and "cad" in v[1] and "ecad" not in v[1] and len(v[1]) < AREAS_MAX:
                    new, moved = format_view("bundle", [*v[1], "ecad"]), moved + 1
                self._conn.execute("UPDATE users SET hub_view = ?, hub_view_rev = ? WHERE email = ?", (new, HUB_VIEW_REV, email))
            if rows:
                self._commit()
        if moved:
            log.info("저장한 묶음 보기 %d건에 회로(ecad)를 더했다 — ODB 허브 · 개발실 체크리스트가 cad 에서 옮겨 갔다(TS-22)", moved)

    def _add_column(self, name: str, decl: str) -> None:
        """users 표에 칸을 더한다 — **이미 있는 칸만** 조용히 넘어간다(재기동마다 지나는 자리다).

        종전엔 `OperationalError` 를 통째로 삼켰다. 그 예외에는 'database is locked' 도 있다 — 다른 프로세스가 쓰기 잠금을 쥔 채
        포털이 뜨면 칸이 안 생긴 채 기동이 성공하고, 그 칸을 읽는 사용자 목록은 요청마다 500, SSO 원장 쓰기는 로그인마다 실패한다
        (재기동할 때까지). 못 더했으면 던진다 — 기동이 멈추고 start.sh 가 인스턴스 로그 끝을 보인다. 다시 띄우면 스스로 낫는다."""
        try:
            self._conn.execute(f"ALTER TABLE users ADD COLUMN {name} {decl}")  # noqa: S608 — 칸 이름·선언은 이 파일의 고정 문자열
        except sqlite3.OperationalError as exc:
            if "duplicate column name" not in str(exc).lower():
                raise

    def _commit(self) -> None:
        """쓰기 확정 — 행 캐시도 함께 버린다. 쓰기가 이 함수를 안 거치면 캐시가 낡은 권한을
        들고 있게 되므로, 테스트가 `self._conn.commit()` 직접 호출이 없는지 대조한다."""
        self._conn.commit()
        self._epoch += 1

    # ── 조회 ────────────────────────────────────────────────────────────────
    def get(self, email: str) -> dict | None:
        key = norm_email(email)
        hit = self._row_cache.get(key)
        if hit and hit[1] == self._epoch and (time.monotonic() - hit[0]) < self._row_ttl:
            return copy.deepcopy(hit[2])   # 호출부가 고쳐도 캐시가 오염되지 않게
        with self._lock:
            cur = self._conn.execute("SELECT * FROM users WHERE email = ?", (key,))
            row = cur.fetchone()
            cols = [c[0] for c in cur.description] if row is not None else []
        d: dict | None = None
        if row is not None:
            d = dict(zip(cols, row, strict=True))
            d["groups"] = json.loads(d.get("groups") or "[]")
            d["grants"] = json.loads(d.get("grants") or "[]")
            d["hub_muted_apps"] = json.loads(d.get("hub_muted_apps") or "[]")
        if self._row_ttl > 0:
            self._row_cache[key] = (time.monotonic(), self._epoch, d)
        return copy.deepcopy(d)

    def list_users(self) -> list[dict]:
        with self._lock:
            cur = self._conn.execute(
                "SELECT email, name, department, dept_id, affiliation, grants, groups, status, auth_source, "
                "created_at, approved_at, last_login_at, locked_until FROM users "
                "ORDER BY created_at DESC")
            cols = [c[0] for c in cur.description]
            rows = cur.fetchall()
        out = []
        for row in rows:
            d = dict(zip(cols, row, strict=True))
            d["groups"] = json.loads(d.get("groups") or "[]")
            d["grants"] = json.loads(d.get("grants") or "[]")
            out.append(d)
        return out

    def count(self) -> int:
        with self._lock:
            return self._conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]

    def count_local(self) -> int:
        """비밀번호를 가진(=로컬 가입) 계정 수 — SSO 가 먼저 원장 행을 만들어도
        부트스트랩 창이 닫히지 않도록 부트스트랩 판정은 이걸 쓴다."""
        with self._lock:
            return self._conn.execute(
                "SELECT COUNT(*) FROM users WHERE pw_hash IS NOT NULL").fetchone()[0]

    def no_active_admin(self, pinned: frozenset[str] = frozenset()) -> bool:
        """원장에 사람은 있는데 관리자 화면을 열 사람이 없나 — 관리자를 IdP 그룹으로 받던 박스(mock·oidc)가 원장 전용 판정
        (docs/change-request-8-10 D-3)으로 올라온 직후가 이 모양이다. 관리자 지정은 관리자만 할 수 있어 화면으로는 못 푼다.
        세는 법은 set_admin·suspend 의 '마지막 관리자' 보호와 같다 — **활성 행**의 표지 또는 고정 목록(pinned). 목록에만 있고 원장에
        행이 없는 주소는 세지 않는다.
        빈 원장은 '아니다' 로 답한다 — 처음 뜬 박스는 아직 아무도 들어오지 않았다(첫 관리자는 부트스트랩 가입이나 고정 목록의 첫
        로그인으로 생긴다). 그것까지 알리면 새 박스마다 뜨는 소음이 된다."""
        with self._lock:
            total = self._conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            rows = self._conn.execute("SELECT email, groups FROM users WHERE status = 'active'").fetchall()
        return total > 0 and not any(ADMIN_GROUP in json.loads(g or "[]") or e in pinned for e, g in rows)

    # ── 가입·승인 ───────────────────────────────────────────────────────────
    def signup(self, *, email: str, name: str, password: str,
               bootstrap_admins: list[str], department: str = "") -> dict:
        """가입 신청. 원칙은 pending — 단 테이블이 비어 있고 부트스트랩 명단에 든 이메일이면
        즉시 active+portal-admin (첫 관리자를 만들 다른 경로가 없다)."""
        email = norm_email(email)
        with self._lock:
            if self.get(email) is not None:
                raise ValueError("already exists")
            bootstrap = (self.count_local() == 0
                         and email in [norm_email(e) for e in bootstrap_admins])
            status = "active" if bootstrap else "pending"
            groups = ["portal-admin"] if bootstrap else []
            now = _now()
            self._conn.execute(
                "INSERT INTO users (email, name, pw_hash, groups, status, created_at, "
                "approved_at, approved_by, department) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (email, name.strip()[:80], hash_password(password), json.dumps(groups),
                 status, now, now if bootstrap else None, "bootstrap" if bootstrap else None,
                 department.strip()[:80]))
            self._commit()
        return {"email": email, "status": status}

    def approve(self, email: str, *, by: str, groups: list[str] | None = None) -> bool:
        with self._lock:
            cur = self._conn.execute(
                "UPDATE users SET status = 'active', approved_at = ?, approved_by = ?, "
                "groups = COALESCE(?, groups) WHERE email = ? AND status = 'pending'",
                (_now(), norm_email(by), json.dumps(groups) if groups is not None else None,
                 norm_email(email)))
            self._commit()
            return cur.rowcount > 0

    def set_status(self, email: str, status: str) -> bool:
        if status not in ("active", "disabled"):
            raise ValueError("bad status")
        with self._lock:
            if status == "disabled":   # 정지 시각을 남긴다 — 되살릴 때는 지우지 않는다(위 disabled_at 칸 주석)
                cur = self._conn.execute(
                    "UPDATE users SET status = 'disabled', disabled_at = ? WHERE email = ?", (_now(), norm_email(email)))
            else:
                cur = self._conn.execute(
                    "UPDATE users SET status = ? WHERE email = ?", (status, norm_email(email)))
            self._commit()
            return cur.rowcount > 0

    def suspend(self, email: str, *, pinned: frozenset[str] = frozenset(), actor: str = "",
                by_sabun: bool = False) -> str:
        """정지 — "set"(정지했다) · "missing"(행이 없다) · "last"(마지막 활성 관리자가 막힌다 — 안 했다) ·
        "self"(정지하는 사람 자신이 함께 막힌다 — 안 했다).

        정지된 관리자는 권한이 0 이다(policy.compute) — 마지막 관리자가 정지되면 관리자 화면을 열 사람이 없고 되돌리는 길이 박스의
        셸뿐이다. 관리자 해제(set_admin)는 그것을 거절하는데 정지는 같은 결과를 내면서 거절하지 않았다.
        판정과 쓰기를 잠금 안에서 한 번에 한다 — 따로 하면 두 관리자가 서로를 동시에 정지할 때 각자 '상대가 남는다' 로 보고 둘 다
        통과한다. 남는 관리자를 세는 법은 set_admin 과 같다(**활성 행**의 표지 또는 고정 목록 pinned). 정지는 고정 목록보다 먼저라
        고정 관리자도 정지하면 관리자가 아니다 — 그래서 고정 관리자도 마지막이면 거절한다.

        by_sabun(사번을 보는 박스 — SAML_ATTR_SABUN) — 이 쓰기 뒤에는 **같은 사번의 활성 행 전부**가 다음 SSO 로그인에서 거절된다
        (disabled_by_sabun). 종전엔 대상 행 하나만 세어, 주소가 둘인 관리자가 안 쓰는 쪽 행을 정리 삼아 정지하면 본인·마지막 관리자
        보호를 지나 제 SSO 로그인을 막았다. 그래서 '함께 막히는 행' 을 한 묶음으로 센다 — 그 안에 정지하는 사람(actor)의 다른 행이
        있으면 "self", 활성 관리자가 그 묶음 밖에 하나도 안 남으면 "last". 같은 사번이 같은 사람이라는 주장이 아니다(사번이 회사를
        넘어 유일한지는 확인된 적이 없다 — config 주석) — 콜백이 실제로 막는 범위를 그대로 따를 뿐이다. 빈 사번은 아무와도 묶지 않는다."""
        key = norm_email(email)
        with self._lock:
            row = self._conn.execute("SELECT groups, status, sabun FROM users WHERE email = ?", (key,)).fetchone()
            if row is None:
                return "missing"
            active = self._conn.execute("SELECT email, groups, sabun FROM users WHERE status = 'active'").fetchall()
            sab = (row[2] or "").strip() if by_sabun else ""
            hit = {key} | ({e for e, _g, s in active if (s or "") == sab} if sab else set())
            me = norm_email(actor)
            if me and me != key and me in hit:
                return "self"
            admins = [e for e, g, _s in active if ADMIN_GROUP in json.loads(g or "[]") or e in pinned]
            if any(e in hit for e in admins) and all(e in hit for e in admins):
                return "last"
            self._conn.execute("UPDATE users SET status = 'disabled', disabled_at = ? WHERE email = ?", (_now(), key))
            self._commit()
            return "set"

    def set_password(self, email: str, password: str) -> bool:
        with self._lock:
            cur = self._conn.execute(
                "UPDATE users SET pw_hash = ?, failed_count = 0, locked_until = 0 "
                "WHERE email = ?", (hash_password(password), norm_email(email)))
            self._commit()
            return cur.rowcount > 0

    def set_department(self, email: str, department: str) -> bool:
        with self._lock:
            cur = self._conn.execute(
                "UPDATE users SET department = ? WHERE email = ?",
                (department.strip()[:80], norm_email(email)))
            self._commit()
            return cur.rowcount > 0

    def changelog_seen(self, email: str) -> str:
        with self._lock:
            row = self._conn.execute(
                "SELECT changelog_seen FROM users WHERE email = ?", (norm_email(email),)).fetchone()
        return (row[0] or "") if row else ""

    def mark_changelog_seen(self, email: str, date: str) -> bool:
        """본 날짜를 **앞으로만** 옮긴다 — 옛 탭이 늦게 옛 날짜를 적어도 되돌아가지 않는다(ISO 는 문자열 비교로 순서가 맞다)."""
        with self._lock:
            cur = self._conn.execute(
                "UPDATE users SET changelog_seen = ? WHERE email = ? AND changelog_seen < ?",
                (date, norm_email(email), date))
            self._commit()
            return cur.rowcount > 0

    # ── 외부 서비스 연결 토큰(RA PAT 등) ─────────────────────────────────────
    def set_connection(self, *, email: str, service: str, token: str, workspace: str = "") -> None:
        with self._lock:
            self._conn.execute(
                "INSERT OR REPLACE INTO connections (email, service, token, workspace, created_at) "
                "VALUES (?, ?, ?, ?, ?)", (norm_email(email), service, self._cipher.encrypt(token), workspace, _now()))
            self._commit()

    def get_connection(self, *, email: str, service: str) -> dict | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT token, workspace FROM connections WHERE email = ? AND service = ?",
                (norm_email(email), service)).fetchone()
        if not row:
            return None
        tok = self._plain(row[0], email, service)
        return {"token": tok, "workspace": row[1]} if tok is not None else None

    def set_connection_workspace(self, *, email: str, service: str, workspace: str) -> bool:
        """토큰은 그대로 두고 워크스페이스만 바꾼다.

        set_connection 을 쓰면 토큰을 다시 받아야 하는데, 조직만 옮기는 사람에게 PAT 재발급을
        시키는 것은 과하다(그리고 그 과정에서 토큰이 한 번 더 사람 손을 탄다).
        """
        with self._lock:
            cur = self._conn.execute(
                "UPDATE connections SET workspace = ? WHERE email = ? AND service = ?",
                (workspace, norm_email(email), service))
            self._commit()
            return cur.rowcount > 0

    def delete_connection(self, *, email: str, service: str) -> bool:
        with self._lock:
            cur = self._conn.execute(
                "DELETE FROM connections WHERE email = ? AND service = ?",
                (norm_email(email), service))
            self._commit()
            return cur.rowcount > 0

    def connection_meta(self, *, email: str, service: str) -> dict | None:
        """토큰 원문 없이 표시용 요약만 — 꼬리 4자·부서·등록 시각."""
        with self._lock:
            row = self._conn.execute(
                "SELECT token, workspace, created_at FROM connections "
                "WHERE email = ? AND service = ?", (norm_email(email), service)).fetchone()
        if not row:
            return None
        tok = self._plain(row[0], email, service)
        if tok is None:
            return {"tail": "", "workspace": row[1], "created_at": row[2], "unreadable": True}
        return {"tail": tok[-4:], "workspace": row[1], "created_at": row[2]}

    def connection_services(self, email: str) -> list[str]:
        """그 사람이 토큰을 등록한 service 들 — 토큰 칸은 읽지 않는다('외부 연결' 화면의 고아 줄, docs/ext-connect)."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT service FROM connections WHERE email = ? ORDER BY service", (norm_email(email),)).fetchall()
        return [r[0] for r in rows]

    def set_hub_app_muted(self, email: str, app: str, muted: bool) -> list[str] | None:
        """허브에서 앱 **하나**를 끄거나 켠다 — 읽고-고쳐-쓰기를 잠금 안에서 한 번에. 목록을 통째로 받던 때는 두 탭이
        각자 옛 목록을 보내 서로의 선택을 조용히 되돌렸다(검토 2026-09-29). 행이 없으면 None, 있으면 새 목록."""
        key = norm_email(email)
        with self._lock:
            row = self._conn.execute("SELECT hub_muted_apps FROM users WHERE email = ?", (key,)).fetchone()
            if row is None:
                return None
            cur = set(json.loads(row[0] or "[]"))
            if muted:
                cur.add(app)
            else:
                cur.discard(app)
            new = sorted(cur)
            self._conn.execute("UPDATE users SET hub_muted_apps = ? WHERE email = ?", (json.dumps(new), key))
            self._commit()
            return new

    def set_hub_view(self, email: str, view: str) -> str | None:
        """개인 Claude 보기 글을 바꾼다(꼴 검사는 부르는 쪽 — app/access/hub_view.py). 행이 없으면 None, 있으면 저장한 글."""
        key = norm_email(email)
        with self._lock:
            cur = self._conn.execute("UPDATE users SET hub_view = ?, hub_view_rev = ? WHERE email = ?", (view, HUB_VIEW_REV, key))
            if cur.rowcount == 0:
                return None
            self._commit()
            return view

    # ── 배선 설정 '확인함' ──────────────────────────────────────────────────
    def setup_acks(self) -> dict[str, dict]:
        with self._lock:
            rows = self._conn.execute("SELECT id, by, at FROM setup_acks").fetchall()
        return {r[0]: {"by": r[1], "at": r[2]} for r in rows}

    def ack_setup(self, rid: str, *, by: str) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO setup_acks (id, by, at) VALUES (?, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET by = excluded.by, at = excluded.at",
                (rid, norm_email(by), int(time.time())),
            )
            self._commit()

    def unack_setup(self, rid: str) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM setup_acks WHERE id = ?", (rid,))
            self._commit()
        return cur.rowcount > 0

    def set_groups(self, email: str, groups: list[str]) -> bool:
        with self._lock:
            cur = self._conn.execute(
                "UPDATE users SET groups = ? WHERE email = ?",
                (json.dumps(list(groups)), norm_email(email)))
            self._commit()
            return cur.rowcount > 0

    def set_admin(self, email: str, on: bool, *, pinned: frozenset[str] = frozenset()) -> str:
        """관리자 표지(groups 의 portal-admin)를 붙이거나 뗀다 — 다른 그룹은 그대로 둔다(10차 요청 §3).

        돌려주는 것: "set"(바꿨다) · "same"(이미 그 상태) · "missing"(행이 없다) · "last"(떼면 관리자가 한 명도 안 남는다 — 안 뗐다).
        읽고-고쳐-쓰기와 '마지막 관리자' 판정을 잠금 안에서 한 번에 한다. 따로 하면 두 관리자가 서로를 동시에 해제할 때 각자
        '상대가 남는다' 로 보고 둘 다 통과한다.
        남는 관리자로 세는 것은 **활성 행**의 관리자다 — 원장에 표지가 있거나 고정 목록(pinned, PORTAL_ADMIN_EMAILS)에 있는 사람.
        목록에만 있고 원장에 없는 주소, 승인 대기·정지인 행은 세지 않는다. 그 사람이 들어와 이 화면을 열 수 있는지 확인된 적이
        없다 — 세면 설정의 오타나 떠난 사람의 주소 하나를 믿고 마지막으로 일하던 관리자를 해제하게 된다."""
        key = norm_email(email)
        with self._lock:
            row = self._conn.execute("SELECT groups FROM users WHERE email = ?", (key,)).fetchone()
            if row is None:
                return "missing"
            groups = list(json.loads(row[0] or "[]"))
            if (ADMIN_GROUP in groups) == on:
                return "same"
            if on:
                groups.append(ADMIN_GROUP)
            else:
                others = self._conn.execute(
                    "SELECT email, groups FROM users WHERE status = 'active' AND email <> ?", (key,)).fetchall()
                if not any(ADMIN_GROUP in json.loads(g or "[]") or e in pinned for e, g in others):
                    return "last"
                groups = [g for g in groups if g != ADMIN_GROUP]
            self._conn.execute("UPDATE users SET groups = ? WHERE email = ?", (json.dumps(groups), key))
            self._commit()
            return "set"

    # ── 소속·개별 허가·허가 요청(docs/access-control) ──────────────────────────
    def set_access(self, email: str, *, affiliation: str | None = None,
                   grants: list[str] | None = None) -> bool:
        """준 칸만 바꾼다. 소속은 관리자만 정한다(호출부가 관리자 확인)."""
        sets, args = [], []
        if affiliation is not None:
            sets.append("affiliation = ?")
            args.append(affiliation.strip()[:40])
        if grants is not None:
            sets.append("grants = ?")
            args.append(json.dumps(sorted(set(grants))))
        if not sets:
            return False
        with self._lock:
            cur = self._conn.execute(f"UPDATE users SET {', '.join(sets)} WHERE email = ?",  # noqa: S608 — 칸 이름은 고정 목록
                                     (*args, norm_email(email)))
            self._commit()
            return cur.rowcount > 0

    def create_request(self, *, email: str, key: str, note: str = "") -> dict:
        """허가 요청. 같은 키로 대기 중인 요청이 있으면 새로 만들지 않고 그걸 돌려준다
        (두 번 누름)."""
        email = norm_email(email)
        with self._lock:
            row = self._conn.execute(
                "SELECT id FROM access_requests WHERE email = ? AND key = ? AND status = 'pending'",
                (email, key)).fetchone()
            if row:
                return {"id": row[0], "status": "pending", "duplicate": True}
            cur = self._conn.execute(
                "INSERT INTO access_requests (email, key, note, created_at) VALUES (?, ?, ?, ?)",
                (email, key, note.strip()[:500], _now()))
            self._commit()
            return {"id": cur.lastrowid, "status": "pending", "duplicate": False}

    def list_requests(self, *, status: str | None = None, email: str | None = None,
                      limit: int = 200) -> list[dict]:
        q = ("SELECT id, email, key, note, status, created_at, decided_at, decided_by "
             "FROM access_requests")
        args: list = []
        conds = []
        if status:
            conds.append("status = ?")
            args.append(status)
        if email:
            conds.append("email = ?")
            args.append(norm_email(email))
        if conds:
            q += " WHERE " + " AND ".join(conds)
        with self._lock:
            cur = self._conn.execute(q + " ORDER BY id DESC LIMIT ?", (*args, limit))
            cols = [c[0] for c in cur.description]
            rows = cur.fetchall()
        return [dict(zip(cols, r, strict=True)) for r in rows]

    def decide_request(self, req_id: int, *, approve: bool, by: str) -> dict | None:
        """승인이면 그 키를 사용자 개별 허가에 더한다. 이미 결정된 요청은 건드리지 않는다(None)."""
        with self._lock:
            row = self._conn.execute(
                "SELECT email, key FROM access_requests WHERE id = ? AND status = 'pending'",
                (req_id,)).fetchone()
            if not row:
                return None
            email, key = row
            self._conn.execute(
                "UPDATE access_requests SET status = ?, decided_at = ?, decided_by = ? "
                "WHERE id = ?",
                ("approved" if approve else "rejected", _now(), norm_email(by), req_id))
            if approve:
                cur = self._conn.execute(
                    "SELECT grants FROM users WHERE email = ?", (email,)).fetchone()
                have = set(json.loads((cur or ["[]"])[0] or "[]"))
                have.add(key)
                self._conn.execute("UPDATE users SET grants = ? WHERE email = ?",
                                   (json.dumps(sorted(have)), email))
            self._commit()
            return {"id": req_id, "email": email, "key": key,
                    "status": "approved" if approve else "rejected"}

    # ── 로그인 ──────────────────────────────────────────────────────────────
    def verify_login(self, *, email: str, password: str) -> dict:
        """성공 시 user dict. 실패는 ValueError(사유) — 호출부는 사유를 사용자에게
        구분해 주지 않는다(계정 존재 여부 노출 방지). 잠금만 별도 문구."""
        email = norm_email(email)
        u = self.get(email)
        # 계정 유무와 무관하게 해시 1회를 태워 타이밍 차이를 줄인다.
        if u is None or not u.get("pw_hash"):
            verify_password(password, hash_password("timing-equalizer"))
            raise ValueError("bad credentials")
        now = _now()
        if u["locked_until"] > now:
            raise ValueError("locked")
        if not verify_password(password, u["pw_hash"]):
            with self._lock:
                fails = u["failed_count"] + 1
                locked = now + LOCK_SECONDS if fails >= LOCK_AFTER_FAILS else 0
                self._conn.execute(
                    "UPDATE users SET failed_count = ?, locked_until = ? WHERE email = ?",
                    (0 if locked else fails, locked, email))
                self._commit()
            raise ValueError("locked" if locked else "bad credentials")
        if u["status"] != "active":
            raise ValueError("not active")
        with self._lock:
            self._conn.execute(
                "UPDATE users SET failed_count = 0, locked_until = 0, last_login_at = ?, "
                "auth_source = 'local' WHERE email = ?", (now, email))
            self._commit()
        return u

    # ── SSO 연동(미래) ──────────────────────────────────────────────────────
    def note_sso_login(self, *, email: str, name: str | None, department: str | None = None,
                       dept_id: str | None = None, affiliation: str = "", sabun: str | None = None) -> bool:
        """SSO 콜백 훅 — 같은 이메일 행이 있으면 연결(auth_source 갱신), 없으면 원장에
        생성(active — IdP 가 이미 신원을 보증). 계정·비밀번호 해시는 남는다.

        이름은 **비어 있을 때만** 채운다 — 사람이 적은 이름을 보존하고, IdP 가 이름을 안 주는 동안 들어온 사람도 나중에 Claim 이
        오면 스스로 낫는다. 예전엔 새 행에 이메일을 이름으로 박고 UPDATE 는 이름을 안 건드려 영구히 이메일로 굳었다 — 그래서
        이름이 이메일과 같은 행도 빈 것으로 본다(6차 요청 §4-B-3). 읽을 때의 대체는 deps.entitled 가 한다.
        부서는 IdP 값이 있으면 덮는다(사람 입력 표기가 21종으로 갈려 있다), 없으면 그대로 둔다.
        부서 **코드**(dept_id)도 같은 규칙이되 제 칸에만 적는다 — 표시용 부서는 코드로 덮지 않는다(10차 요청 §7).
        사번(sabun)도 같은 규칙이다 — IdP 값이 있으면 적고 없으면 그대로 둔다. **정지된 행에도 적는다**: 사번을 받기 전에 정지된
        사람이 제 Mail 로 들어온 그때 적혀야, 그다음에 다른 Mail 로 오는 것을 사번으로 잡는다(10차 요청 §6).
        ⚠ affiliation·groups·grants·status 는 **절대 안 건드린다** — 권한 입력이다(§4-B-4).
        단 하나, 행을 **처음 만들 때만** `affiliation` 을 넣는다(10차 요청 §2 — Claim 매핑·기본 소속, 값은 호출부가 권한 표로
        거른다). 있던 행에는 주어도 쓰지 않는다 — 로그인 때마다 채우면 관리자가 일부러 비운 소속이 되살아난다.
        새 행을 만들었으면 True 를 돌려준다(호출부가 '넣었다' 는 흔적을 남길 때 쓴다)."""
        email = norm_email(email)
        name = (name or "").strip()[:80]
        dept = (department or "").strip()[:80] or None
        did = (dept_id or "").strip()[:80] or None
        sab = (sabun or "").strip()[:80] or None
        now = _now()
        with self._lock:
            created = self.get(email) is None
            if created:
                self._conn.execute(
                    "INSERT INTO users (email, name, groups, status, auth_source, created_at, "
                    "approved_at, approved_by, last_login_at, department, dept_id, affiliation, sabun) "
                    "VALUES (?, ?, '[]', 'active', 'sso', ?, ?, 'sso', ?, ?, ?, ?, ?)",
                    (email, name, now, now, now, dept or "", did or "", (affiliation or "").strip()[:40], sab or ""))
            else:
                self._conn.execute(
                    "UPDATE users SET auth_source = 'sso', last_login_at = ?, "
                    "name = CASE WHEN ? <> '' AND (TRIM(name) = '' OR lower(TRIM(name)) = lower(email)) "
                    "THEN ? ELSE name END, "
                    "department = COALESCE(?, department), dept_id = COALESCE(?, dept_id), "
                    "sabun = COALESCE(?, sabun) WHERE email = ?",
                    (now, name, name, dept, did, sab, email))
            self._commit()
        return created

    # ── SSO 그룹 — 보기 전용(docs/sso-groups-view) ─────────────────────────────
    # ⚠ 권한 계산·토큰 발급에서 부르지 않는다. 값을 권한에 쓸지는 아직 정하지 않았다.
    def note_sso_groups(self, email: str, values: list | None) -> tuple[int | None, bool]:
        """이번 로그인에서 받은 그룹으로 바꿔 적는다 — None 은 '항목이 오지 않음', 빈 목록은 '왔지만 0개'. (원래 개수, 잘렸나)를 돌려준다."""
        vals = [v.strip() for v in values or [] if isinstance(v, str) and v.strip()]
        kept = [v[:SSO_GROUP_LEN] for v in vals[:SSO_GROUPS_MAX]]
        total, cut = (None if values is None else len(vals)), kept != vals
        with self._lock:
            self._conn.execute(
                "INSERT OR REPLACE INTO sso_groups (email, total, truncated, groups, at) VALUES (?, ?, ?, ?, ?)",
                (norm_email(email), total, int(cut), json.dumps(kept, ensure_ascii=False), _now()))
            self._commit()
        return total, cut

    def sso_groups(self, email: str) -> dict:
        """한 사람의 그룹 — 칸 이름은 /auth/me 와 같다. 적힌 것이 없으면 시각까지 None 이다."""
        with self._lock:
            row = self._conn.execute(
                "SELECT total, truncated, groups, at FROM sso_groups WHERE email = ?", (norm_email(email),)).fetchone()
        total, cut, raw, at = row or (None, 0, "[]", None)
        return {"sso_groups": None if total is None else json.loads(raw), "sso_groups_count": total,
                "sso_groups_truncated": bool(cut), "sso_groups_at": _iso_kst(at)}

    def sso_group_counts(self) -> dict[str, dict]:
        """이메일 → 개수와 시각만(사용자 목록용) — 값은 싣지 않는다."""
        with self._lock:
            rows = self._conn.execute("SELECT email, total, at FROM sso_groups").fetchall()
        return {e: {"sso_groups_count": total, "sso_groups_at": _iso_kst(at)} for e, total, at in rows}

    def sso_group_tally(self) -> dict:
        """그룹 값별 인원수 — 보관한 값으로 센다(잘린 사람의 뒤쪽 그룹은 빠진다 — truncated 가 그 사람 수)."""
        with self._lock:
            rows = self._conn.execute("SELECT total, truncated, groups FROM sso_groups").fetchall()
        tally: Counter[str] = Counter()
        for _total, _cut, raw in rows:
            tally.update(set(json.loads(raw)))
        return {"recorded": len(rows), "missing": sum(t is None for t, _c, _g in rows), "empty": sum(t == 0 for t, _c, _g in rows),
                "truncated": sum(bool(c) for _t, c, _g in rows),
                "groups": [{"name": n, "users": c} for n, c in sorted(tally.items(), key=lambda x: (-x[1], x[0]))]}

    def disabled_by_sabun(self, sabun: str | None) -> bool:
        """이 사번을 가진 행 중 **정지된 것**이 있나 — 이메일이 달라도 같은 사람이다(10차 요청 §6).
        빈 사번은 아무와도 맞지 않는다: 사번 없이 정지된 행 하나가 사번 Claim 이 없는 사람 전부를 막으면 안 된다."""
        sab = (sabun or "").strip()[:80]
        if not sab:
            return False
        with self._lock:
            return self._conn.execute(
                "SELECT 1 FROM users WHERE sabun = ? AND status = 'disabled' LIMIT 1", (sab,)).fetchone() is not None
