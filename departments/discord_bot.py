"""Department 7: Discord Webhook & Command Bridge (!generate, !status, !topic, !style)."""

from __future__ import annotations

import os
from typing import Any

import requests


def send_discord_alert(title: str, message: str, color: int = 0x00F0FF) -> dict[str, Any]:
    """Send structured embed alert to Discord #commands / #alerts webhook."""
    url = os.getenv("DISCORD_WEBHOOK_URL", "").strip()
    if not url:
        return {"status": "SKIPPED_NO_WEBHOOK"}

    payload = {
        "username": "Hermes Orchestrator • NextLevel AI",
        "embeds": [{"title": title[:250], "description": message[:3800], "color": color}],
    }
    try:
        r = requests.post(url, json=payload, timeout=15)
        return {"status": "SENT" if r.status_code in (200, 204) else f"HTTP_{r.status_code}"}
    except Exception as exc:
        return {"status": "FAILED", "error": str(exc)}


def trigger_github_workflow(topic: str = "", style: str = "fast") -> dict[str, Any]:
    """Trigger autonomous_media_pipeline.yml via GitHub API workflow_dispatch."""
    repo = os.getenv("GITHUB_REPOSITORY", "").strip()
    pat = os.getenv("GITHUB_PAT", "").strip()
    if not (repo and pat):
        return {"status": "SKIPPED_NO_GITHUB_CONFIG"}

    r = requests.post(
        f"https://api.github.com/repos/{repo}/actions/workflows/autonomous_media_pipeline.yml/dispatches",
        headers={
            "Authorization": f"Bearer {pat}",
            "Accept": "application/vnd.github+json",
        },
        json={"ref": "main", "inputs": {"topic": topic, "style": style}},
        timeout=15,
    )
    return {"status": "DISPATCHED" if r.status_code == 204 else f"HTTP_{r.status_code}"}


def handle_discord_command(content: str) -> str:
    """Parse !generate, !status, !topic <topic>, !style <fast/deep> commands."""
    cmd = content.strip()
    if cmd == "!status":
        return "Hermes Online | YouTube (2 CH) + Blogspot Active | IG/FB Locked until 2027-01-23."
    if cmd == "!generate":
        res = trigger_github_workflow()
        return f"Triggered autonomous reel pipeline: {res['status']}"
    if cmd.startswith("!topic "):
        topic = cmd[len("!topic ") :].strip()
        res = trigger_github_workflow(topic=topic)
        return f"Triggered pipeline for topic '{topic}': {res['status']}"
    if cmd.startswith("!style "):
        style = cmd[len("!style ") :].strip().lower()
        style = "deep" if style == "deep" else "fast"
        res = trigger_github_workflow(style=style)
        return f"Triggered pipeline with style '{style}': {res['status']}"
    return "Commands: `!generate`, `!status`, `!topic <topic>`, `!style <fast|deep>`"
