"""Weekly Future-Proof Free Tool & Agent Discovery Engine (GitHub + Hugging Face)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import requests

from core.config import ist_now
from core.memory_db import get_conn, init_db
from departments.discord_bot import send_discord_alert
from departments.email_guardian import send_agency_email

QUERIES = [
    ("TTS", "text-to-speech open source python fast"),
    ("ASR", "whisper faster-whisper speech-to-text"),
    ("VIDEO", "ffmpeg programmatic video motion graphics python"),
    ("AGENT", "autonomous ai agent workflow open source"),
]


def scan_free_opensource_tools(limit_per_cat: int = 2) -> list[dict[str, Any]]:
    """Search GitHub for recently updated 100% open-source tools suitable for Ubuntu runners."""
    init_db()
    since = (datetime.now(timezone.utc) - timedelta(days=30)).strftime("%Y-%m-%d")
    proposals: list[dict[str, Any]] = []

    for category, q in QUERIES:
        try:
            r = requests.get(
                "https://api.github.com/search/repositories",
                params={"q": f"{q} pushed:>={since}", "sort": "stars", "order": "desc", "per_page": 5},
                headers={"Accept": "application/vnd.github+json"},
                timeout=20,
            )
            if r.status_code != 200:
                continue
            items = r.json().get("items", [])[:limit_per_cat]
            for repo in items:
                full_name = repo.get("full_name", "")
                license_info = (repo.get("license") or {}).get("spdx_id") or "CHECK_LICENSE"
                if license_info in ("NOASSERTION", ""):
                    continue
                proposals.append(
                    {
                        "category": category,
                        "repo": full_name,
                        "stars": repo.get("stargazers_count", 0),
                        "license": license_info,
                        "url": repo.get("html_url", ""),
                        "description": (repo.get("description") or "")[:180],
                    }
                )
        except Exception:
            continue

    with get_conn() as conn:
        for p in proposals:
            conn.execute(
                """
                INSERT OR IGNORE INTO tool_upgrades (repo_name, category, summary, status, discovered_at_ist)
                VALUES (?, ?, ?, 'PROPOSED', ?)
                """,
                (p["repo"], p["category"], p["description"], ist_now().isoformat()),
            )
    return proposals


def run_tool_scout() -> str:
    """Run weekly tool discovery and send [UPGRADE PROPOSAL] to Discord & Gmail."""
    proposals = scan_free_opensource_tools()
    if not proposals:
        return "No new free open-source proposals found this cycle."

    lines = [
        f"- **[{p['category']}] {p['repo']}** (★{p['stars']}, `{p['license']}`): {p['description']}\n  {p['url']}"
        for p in proposals
    ]
    report = (
        f"[UPGRADE PROPOSAL] Weekly Free Tool Scout ({ist_now().strftime('%Y-%m-%d %H:%M IST')})\n\n"
        + "\n".join(lines)
        + "\n\nNote: Zero auto-installs performed. Review & approve before merging."
    )
    send_discord_alert("[UPGRADE PROPOSAL] Weekly Free Tool Scout", report, color=0x22C55E)
    send_agency_email("[UPGRADE PROPOSAL] Weekly Free Tool Scout", report)
    return report


if __name__ == "__main__":
    print(run_tool_scout())
