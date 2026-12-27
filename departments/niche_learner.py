"""Department 9: Niche Top-Performer Learner — Study top AI/Tech videos & copy winning styles."""

from __future__ import annotations

import json
import subprocess
from typing import Any

from core.config import ist_now
from core.memory_db import get_conn, init_db, load_strategy, save_strategy
from departments.viral_agency import _call_free_llm

NICHE_QUERIES = [
    "ytsearch5:AI tools India Hinglish",
    "ytsearch5:AI automation workflow tutorial",
    "ytsearch5:best free AI tools 2026",
]


def _ensure_benchmarks_table() -> None:
    init_db()
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS niche_benchmarks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                video_id TEXT UNIQUE NOT NULL,
                title TEXT NOT NULL,
                channel TEXT,
                view_count INTEGER DEFAULT 0,
                duration_sec INTEGER DEFAULT 0,
                learned_at_ist TEXT NOT NULL
            )
            """
        )


def fetch_top_niche_videos(max_per_query: int = 4) -> list[dict[str, Any]]:
    """Fetch metadata of top-performing AI/Tech YouTube videos via yt-dlp (no API quota used)."""
    _ensure_benchmarks_table()
    videos: list[dict[str, Any]] = []
    for query in NICHE_QUERIES:
        try:
            proc = subprocess.run(
                ["yt-dlp", "--dump-single-json", "--flat-playlist", "--no-warnings", query],
                capture_output=True,
                text=True,
                timeout=25,
                check=False,
            )
            if proc.returncode != 0 or not proc.stdout.strip():
                continue
            data = json.loads(proc.stdout)
            for entry in (data.get("entries") or [])[:max_per_query]:
                vid = str(entry.get("id") or "")
                title = str(entry.get("title") or "").strip()
                if not (vid and title):
                    continue
                item = {
                    "video_id": vid,
                    "title": title,
                    "channel": str(entry.get("channel") or entry.get("uploader") or ""),
                    "view_count": int(entry.get("view_count") or 0),
                    "duration_sec": int(entry.get("duration") or 0),
                }
                videos.append(item)
        except Exception:
            continue

    if videos:
        now_iso = ist_now().isoformat()
        with get_conn() as conn:
            for v in videos:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO niche_benchmarks
                    (video_id, title, channel, view_count, duration_sec, learned_at_ist)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (v["video_id"], v["title"], v["channel"], v["view_count"], v["duration_sec"], now_iso),
                )
    return videos


def learn_from_top_performers() -> dict[str, Any]:
    """Analyze top-performing niche videos and update strategy_memory.json with winning styles."""
    videos = fetch_top_niche_videos()
    strategy = load_strategy()

    if not videos:
        return {"studied": 0, "patterns_added": 0}

    top_sorted = sorted(videos, key=lambda x: x["view_count"], reverse=True)[:8]
    titles_block = "\n".join(
        f"- {v['title']} (views={v['view_count']}, dur={v['duration_sec']}s)" for v in top_sorted
    )
    prompt = (
        "Analyze these top-performing AI/Tech YouTube videos and extract 3 concise winning "
        "Hinglish hook/title/pacing patterns we should adapt (NOT plagiarize word-for-word) "
        "for NextLevel AI (India-based Hinglish):\n"
        f"{titles_block}\n"
        "Return ONLY a JSON array of 3 short pattern strings."
    )
    patterns: list[str] = []
    raw = _call_free_llm(prompt)
    if raw:
        try:
            start = raw.find("[")
            end = raw.rfind("]") + 1
            if start != -1 and end > start:
                parsed = json.loads(raw[start:end])
                patterns = [str(p).strip() for p in parsed if str(p).strip()][:3]
        except Exception:
            pass

    if not patterns:
        patterns = [
            f"Study top performer structure: '{top_sorted[0]['title'][:70]}'",
            "Lead with concrete rupee/time payoff in first 3 seconds + proof-first demo",
        ]

    learned = strategy.setdefault("learned_competitor_patterns", [])
    added = 0
    for p in patterns:
        if p not in learned:
            learned.append(p)
            added += 1
    strategy["learned_competitor_patterns"] = learned[-15:]
    strategy["last_niche_study_ist"] = ist_now().isoformat()
    save_strategy(strategy)
    return {"studied": len(videos), "patterns_added": added}
