"""Self-healing mistake logger & strategy upgrader."""

from __future__ import annotations

from pathlib import Path

from core.config import ist_now
from core.memory_db import DB_PATH, STRATEGY_PATH, get_conn, init_db, load_strategy, save_strategy


def log_mistake_and_adapt(
    department: str,
    error_summary: str,
    remediation: str,
    avoid_rule: str | None = None,
    db_path: Path = DB_PATH,
    strategy_path: Path = STRATEGY_PATH,
) -> None:
    """Persist a runtime mistake to SQLite and update strategy_memory.json."""
    init_db(db_path)
    now_iso = ist_now().isoformat()
    with get_conn(db_path) as conn:
        conn.execute(
            """
            INSERT INTO mistakes_log (department, error_summary, remediation, created_at_ist)
            VALUES (?, ?, ?, ?)
            """,
            (department, error_summary[:500], remediation[:500], now_iso),
        )

    strategy = load_strategy(strategy_path)
    entry = {
        "department": department,
        "error": error_summary[:200],
        "fix": remediation[:200],
        "timestamp_ist": now_iso,
    }
    mistakes = strategy.setdefault("mistakes_learned", [])
    mistakes.append(entry)
    strategy["mistakes_learned"] = mistakes[-50:]

    if avoid_rule and avoid_rule not in strategy.get("avoid_patterns", []):
        strategy.setdefault("avoid_patterns", []).append(avoid_rule)

    save_strategy(strategy, strategy_path)
