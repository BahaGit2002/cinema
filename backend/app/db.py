from __future__ import annotations

import json
import logging
from typing import Any

import psycopg
from psycopg import Connection
from psycopg.rows import dict_row

from .config import settings
from .state import store

logger = logging.getLogger("teacinema.db")

_conn: Connection[dict[str, Any]] | None = None

PERSISTENT_KEYS = (
    "users",
    "refresh_by_token",
    "bookings_by_user",
    "payment_methods",
    "pending_methods",
    "reserved_seats",
)


def _connect() -> Connection[dict[str, Any]]:
    return psycopg.connect(
        settings.database_url,
        row_factory=dict_row,
        connect_timeout=3,
    )


def init_db() -> None:
    global _conn
    try:
        _conn = _connect()
        with _conn.cursor() as cur:
            cur.execute("""
				CREATE TABLE IF NOT EXISTS app_state (
					key TEXT PRIMARY KEY,
					value JSONB NOT NULL,
					updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
				)
				""")
        _conn.commit()
        load_state()
        logger.info("Postgres persistence enabled")
    except Exception as exc:
        _conn = None
        logger.warning("Postgres persistence disabled: %s", exc)


def close_db() -> None:
    global _conn
    if _conn is not None:
        _conn.close()
        _conn = None


def is_enabled() -> bool:
    return _conn is not None


def _jsonable(value: Any) -> Any:
    if isinstance(value, set):
        return sorted(value)
    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_jsonable(v) for v in value]
    return value


def _restore_reserved_seats(value: dict[str, list[str]]) -> dict[str, set[str]]:
    return {screening_id: set(seats) for screening_id, seats in value.items()}


def load_state() -> None:
    if _conn is None:
        return
    with _conn.cursor() as cur:
        cur.execute(
            "SELECT key, value FROM app_state WHERE key = ANY(%s)",
            (list(PERSISTENT_KEYS),),
        )
        rows = cur.fetchall()
    for row in rows:
        key = row["key"]
        value = row["value"]
        if isinstance(value, str):
            value = json.loads(value)
        if key == "reserved_seats":
            value = _restore_reserved_seats(value)
        setattr(store, key, value)


def save_state(*keys: str) -> None:
    if _conn is None:
        return
    keys_to_save = keys or PERSISTENT_KEYS
    try:
        with _conn.cursor() as cur:
            for key in keys_to_save:
                cur.execute(
                    """
					INSERT INTO app_state (key, value, updated_at)
					VALUES (%s, %s::jsonb, now())
					ON CONFLICT (key)
					DO UPDATE SET value = EXCLUDED.value, updated_at = now()
					""",
                    (
                        key,
                        json.dumps(_jsonable(getattr(store, key)), ensure_ascii=False),
                    ),
                )
        _conn.commit()
    except Exception:
        _conn.rollback()
        raise
