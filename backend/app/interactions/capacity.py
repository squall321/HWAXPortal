# 상호작용 원장의 용량 추세 — 날마다 원장 파일 · 디스크 · 줄 수를 한 줄씩 남기고, 남은 디스크가 문턱보다 작으면 상태판을 붉힌다(docs/interaction-data M7)
"""원문을 무기한 남기므로(IX-5) 원장은 계속 자란다. 보는 것은 셋이다.
  · 지금 — 원장 파일 · WAL 크기와 원장이 사는 디스크의 전체 · 남은 자리(/health/interactions 의 capacity 칸 — 무인증이라 수만).
  · 문턱 — 남은 자리가 INTERACTIONS_DISK_MIN_FREE_GB 보다 작으면 문제 코드 disk_low(상태판 줄이 붉다). 0 이면 보지 않는다.
  · 추세 — 수집기 주기가 KST 날이 바뀐 뒤 처음 돌 때 capacity_daily 에 한 줄(줄 수 세기는 표를 훑으므로 날마다 한 번). 분석가 화면이 최근 날들의
    늘어난 양과 이대로면 며칠 뒤 디스크가 차는지(남은 자리 ÷ 하루 평균 증가)를 보인다."""
from __future__ import annotations

import logging
import shutil
import time

from app.config import Settings
from app.interactions.store import InteractionStore

logger = logging.getLogger(__name__)

GIB = 1024 ** 3


def disk(store: InteractionStore) -> tuple[int, int] | None:
    """원장이 사는 디스크의 (전체, 남은) 바이트 — 못 재면 None."""
    try:
        u = shutil.disk_usage(store.path.parent)
    except OSError:
        return None
    return int(u.total), int(u.free)


def kst_day(now: float | None = None) -> str:
    return time.strftime("%Y-%m-%d", time.gmtime(int(time.time() if now is None else now) + 9 * 3600))


def problems(settings: Settings, store: InteractionStore | None) -> list[str]:
    lim = int(settings.interactions_disk_min_free_gb or 0)
    if lim <= 0 or store is None:
        return []
    d = disk(store)
    return ["disk_low"] if d is not None and d[1] < lim * GIB else []


def view(settings: Settings, store: InteractionStore | None) -> dict | None:
    """/health/interactions 의 capacity 칸 — 수만(경로 · 이름 없음)."""
    if store is None:
        return None
    db, wal = store.file_bytes()
    d = disk(store)
    return {"db_bytes": db, "wal_bytes": wal, "disk_total": d[0] if d else None, "disk_free": d[1] if d else None,
            "min_free_gb": int(settings.interactions_disk_min_free_gb or 0)}


def maybe_snapshot(app, store: InteractionStore, now: float | None = None) -> dict | None:
    """KST 날이 바뀐 뒤 처음이면 그날 한 줄을 남긴다(재기동 뒤 첫 주기도 그날 줄을 바꿔 쓴다) → 남긴 줄 또는 None. 실패해도 수집을 막지 않는다."""
    day = kst_day(now)
    if getattr(app.state, "interactions_capacity_day", None) == day:
        return None
    try:
        row = store.capacity_snapshot(day, disk(store))
    except Exception as exc:  # noqa: BLE001 — 용량 한 줄이 수집을 막지 않는다
        logger.warning("상호작용 용량 — 그날 줄을 남기지 못했다(%s · 다음 주기에 다시)", type(exc).__name__)
        return None
    app.state.interactions_capacity_day = day
    return row


def trend(settings: Settings, store: InteractionStore, days: int = 30) -> dict:
    """분석가 화면 — 최근 날들의 줄 · 하루 평균 증가(바이트) · 이대로면 디스크가 차는 날 수(늘지 않으면 None)."""
    rows = store.capacity_rows(days)
    growth = None
    if len(rows) >= 2:
        a, b = rows[0], rows[-1]
        span = max(1, (b["ts"] - a["ts"]) / 86400)
        growth = ((b["db_bytes"] + b["wal_bytes"]) - (a["db_bytes"] + a["wal_bytes"])) / span
    now = view(settings, store) or {}
    full = None
    if growth and growth > 0 and now.get("disk_free") is not None:
        full = round(now["disk_free"] / growth, 1)
    return {"rows": rows, "growth_per_day": round(growth) if growth is not None else None, "days_to_full": full, "now": now}
