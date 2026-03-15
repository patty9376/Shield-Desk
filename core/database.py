"""
database.py - SQLite persistence layer.

Tables
──────
sessions        : one row per focus session (start, end, total_focused_sec, distraction_count)
distraction_events : timestamped distraction events with window title & AI verdict
"""

import sqlite3
import os
import logging
from datetime import datetime
from core.config import DB_PATH

logger = logging.getLogger("shield_desk.database")


def _connect() -> sqlite3.Connection:
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create tables if they don't exist."""
    conn = _connect()
    cur = conn.cursor()
    cur.executescript("""
        CREATE TABLE IF NOT EXISTS sessions (
            id                  INTEGER PRIMARY KEY AUTOINCREMENT,
            started_at          TEXT NOT NULL,
            ended_at            TEXT,
            total_focused_sec   INTEGER DEFAULT 0,
            distraction_count   INTEGER DEFAULT 0,
            notes               TEXT
        );

        CREATE TABLE IF NOT EXISTS distraction_events (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id      INTEGER REFERENCES sessions(id),
            occurred_at     TEXT NOT NULL,
            window_title    TEXT,
            ai_verdict      TEXT,
            ai_confidence   REAL,
            action_taken    TEXT   -- 'alert' | 'popup' | 'closed_app'
        );
    """)
    conn.commit()
    conn.close()
    logger.info("Database initialised at %s", DB_PATH)


# ── Sessions ───────────────────────────────────────────────────────────────────

def start_session() -> int:
    conn = _connect()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO sessions (started_at) VALUES (?)",
        (datetime.now().isoformat(),),
    )
    session_id = cur.lastrowid
    conn.commit()
    conn.close()
    logger.info("Session %d started.", session_id)
    return session_id


def end_session(session_id: int, total_focused_sec: int, distraction_count: int):
    conn = _connect()
    cur = conn.cursor()
    cur.execute(
        """UPDATE sessions
           SET ended_at=?, total_focused_sec=?, distraction_count=?
           WHERE id=?""",
        (datetime.now().isoformat(), total_focused_sec, distraction_count, session_id),
    )
    conn.commit()
    conn.close()
    logger.info("Session %d ended. Focused: %ds, Distractions: %d",
                session_id, total_focused_sec, distraction_count)


def log_distraction(session_id: int, window_title: str,
                    ai_verdict: str, ai_confidence: float, action_taken: str):
    conn = _connect()
    cur = conn.cursor()
    cur.execute(
        """INSERT INTO distraction_events
           (session_id, occurred_at, window_title, ai_verdict, ai_confidence, action_taken)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (session_id, datetime.now().isoformat(), window_title,
         ai_verdict, ai_confidence, action_taken),
    )
    conn.commit()
    conn.close()


# ── Queries ────────────────────────────────────────────────────────────────────

def get_all_sessions() -> list[dict]:
    conn = _connect()
    cur = conn.cursor()
    cur.execute("SELECT * FROM sessions ORDER BY id DESC")
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def get_session_distractions(session_id: int) -> list[dict]:
    conn = _connect()
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM distraction_events WHERE session_id=? ORDER BY id",
        (session_id,),
    )
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def get_lifetime_stats() -> dict:
    conn = _connect()
    cur = conn.cursor()
    cur.execute("""
        SELECT
            COUNT(*)                        AS total_sessions,
            COALESCE(SUM(total_focused_sec),0) AS total_focused_sec,
            COALESCE(SUM(distraction_count),0) AS total_distractions
        FROM sessions
        WHERE ended_at IS NOT NULL
    """)
    row = dict(cur.fetchone())
    conn.close()
    return row
