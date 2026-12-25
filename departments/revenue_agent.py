"""Department 8: Revenue, Affiliate & Sponsor Outreach Agent (Compliant & Organic)."""

from __future__ import annotations

import json
from typing import Any

from core.config import DATA_DIR, ist_now
from core.memory_db import get_conn, init_db

CATALOG_PATH = DATA_DIR / "affiliate_catalog.json"


def _ensure_revenue_table() -> None:
    init_db()
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS revenue_leads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                lead_type TEXT NOT NULL,
                source TEXT NOT NULL,
                summary TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at_ist TEXT NOT NULL
            )
            """
        )


def match_affiliate_offer(topic: str, summary: str) -> dict[str, Any]:
    """Match a relevant, disclosed affiliate link or digital funnel to the topic."""
    _ensure_revenue_table()
    if not CATALOG_PATH.exists():
        return {"matched": False, "footer": ""}

    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    haystack = f"{topic} {summary}".lower()
    for prog in catalog.get("programs", []):
        if any(kw in haystack for kw in prog.get("keywords", [])):
            footer = (
                f"\n\n🔗 {prog['cta_hinglish']}: {prog['url']}\n"
                f"ℹ️ {catalog.get('disclosure', '')}"
            )
            with get_conn() as conn:
                conn.execute(
                    """
                    INSERT INTO revenue_leads (lead_type, source, summary, status, created_at_ist)
                    VALUES ('AFFILIATE_MATCH', ?, ?, 'ATTACHED', ?)
                    """,
                    (prog["id"], topic[:160], ist_now().isoformat()),
                )
            return {"matched": True, "program": prog["name"], "url": prog["url"], "footer": footer}

    return {"matched": False, "footer": ""}


def draft_sponsor_reply(sender_email: str, subject: str, body: str) -> dict[str, str]:
    """Screen sponsor/client emails safely and draft a professional India rate-card reply."""
    _ensure_revenue_table()
    lower = f"{subject} {body}".lower()
    if any(spam in lower for spam in ("crypto giveaway", "whatsapp me urgently", "bank otp", "password")):
        status = "IGNORED_SPAM"
        reply = ""
    else:
        status = "DRAFT_READY"
        reply = (
            f"Hi,\n\nThanks for reaching out to NextLevel AI ({subject})!\n"
            "We create high-retention India-based Hinglish AI/Tech Shorts & Reels.\n"
            "Please share your product brief, deliverables (Dedicated Reel/Short or 15s Integration), "
            "and timeline so we can share our rate card.\n\n"
            "Best,\nNextLevel AI Team (business.nextlevelai@gmail.com)"
        )

    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO revenue_leads (lead_type, source, summary, status, created_at_ist)
            VALUES ('SPONSOR_INQUIRY', ?, ?, ?, ?)
            """,
            (sender_email[:120], subject[:160], status, ist_now().isoformat()),
        )
    if status == "DRAFT_READY":
        from departments.discord_bot import send_discord_alert

        send_discord_alert(
            "Sponsor Lead — Approval Needed",
            f"**From:** {sender_email}\n**Subject:** {subject}\n\n**Draft Reply:**\n{reply}",
            color=0x22C55E,
        )
    return {"status": status, "draft_reply": reply}


def find_placeholder_affiliates() -> list[str]:
    """Return program IDs that still use sample placeholder URLs."""
    if not CATALOG_PATH.exists():
        return []
    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    placeholders: list[str] = []
    for prog in catalog.get("programs", []):
        url = (prog.get("url") or "").lower()
        if "nextlevelai" in url and "blogspot" not in url:
            placeholders.append(prog["id"])
    return placeholders
