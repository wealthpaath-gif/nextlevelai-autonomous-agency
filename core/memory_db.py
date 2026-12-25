"""SQLite history database + JSON strategy memory for deduplication and learning."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from core.config import DATA_DIR, ist_now

DB_PATH = DATA_DIR / "history.db"
STRATEGY_PATH = DATA_DIR / "strategy_memory.json"

DEFAULT_STRATEGY: dict[str, Any] = {
    "version": 1,
    "winning_hooks": [
        "Shocking ₹/time loss contrast in first 2.5 seconds",
        "Hidden free AI alternative vs paid ₹1,500+/mo subscription",
        "3-step live automation proof before explaining the tool",
    ],
    "avoid_patterns": [
        "Generic intro ('Hello dosto', 'Aaj hum baat karenge')",
        "Static frames longer than 2 seconds",
        "Robotic un-paced TTS without emotional pauses",
    ],
    "mistakes_learned": [],
    "platform_notes": {
        "youtube_ch1": "High-CTR AI tools & tutorials",
        "youtube_ch2": "Fast AI news, breaking drops & comparisons",
        "blogspot": "SEO Hinglish/English step-by-step companion guides",
    },
}


def get_conn(db_path: Path = DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: Path = DB_PATH) -> None:
    with get_conn(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS topics_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                topic_hash TEXT UNIQUE NOT NULL,
                title TEXT NOT NULL,
                source TEXT,
                url TEXT,
                created_at_ist TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS publications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id TEXT NOT NULL,
                platform TEXT NOT NULL,
                channel_key TEXT NOT NULL,
                topic_title TEXT NOT NULL,
                external_id TEXT,
                status TEXT NOT NULL,
                views INTEGER DEFAULT 0,
                engagement_score REAL DEFAULT 0.0,
                published_at_ist TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS mistakes_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                department TEXT NOT NULL,
                error_summary TEXT NOT NULL,
                remediation TEXT NOT NULL,
                created_at_ist TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS tool_upgrades (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                repo_name TEXT UNIQUE NOT NULL,
                category TEXT NOT NULL,
                summary TEXT NOT NULL,
                status TEXT NOT NULL,
                discovered_at_ist TEXT NOT NULL
            );
            """
        )
    if not STRATEGY_PATH.exists():
        STRATEGY_PATH.write_text(json.dumps(DEFAULT_STRATEGY, indent=2), encoding="utf-8")


def is_topic_seen(topic_hash: str, db_path: Path = DB_PATH) -> bool:
    init_db(db_path)
    with get_conn(db_path) as conn:
        row = conn.execute(
            "SELECT 1 FROM topics_history WHERE topic_hash = ?", (topic_hash,)
        ).fetchone()
    return row is not None


def record_topic(
    topic_hash: str, title: str, source: str = "", url: str = "", db_path: Path = DB_PATH
) -> None:
    init_db(db_path)
    with get_conn(db_path) as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO topics_history (topic_hash, title, source, url, created_at_ist)
            VALUES (?, ?, ?, ?, ?)
            """,
            (topic_hash, title, source, url, ist_now().isoformat()),
        )


def count_today_uploads(platform: str, channel_key: str, db_path: Path = DB_PATH) -> int:
    init_db(db_path)
    today_prefix = ist_now().date().isoformat()
    with get_conn(db_path) as conn:
        row = conn.execute(
            """
            SELECT COUNT(*) AS cnt FROM publications
            WHERE platform = ? AND channel_key = ?
              AND status = 'PUBLISHED'
              AND published_at_ist LIKE ?
            """,
            (platform, channel_key, f"{today_prefix}%"),
        ).fetchone()
    return int(row["cnt"]) if row else 0


def record_publication(
    run_id: str,
    platform: str,
    channel_key: str,
    topic_title: str,
    external_id: str,
    status: str,
    db_path: Path = DB_PATH,
) -> None:
    init_db(db_path)
    with get_conn(db_path) as conn:
        conn.execute(
            """
            INSERT INTO publications
            (run_id, platform, channel_key, topic_title, external_id, status, published_at_ist)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (run_id, platform, channel_key, topic_title, external_id, status, ist_now().isoformat()),
        )


def load_strategy(path: Path = STRATEGY_PATH) -> dict[str, Any]:
    init_db()
    return json.loads(path.read_text(encoding="utf-8"))


def save_strategy(data: dict[str, Any], path: Path = STRATEGY_PATH) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
