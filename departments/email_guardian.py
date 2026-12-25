"""Department 5: Business Email Guardian — business.nextlevelai@gmail.com ONLY."""

from __future__ import annotations

import os
import smtplib
from email.message import EmailMessage

from core.config import assert_business_isolation


def send_agency_email(subject: str, body: str) -> dict[str, str]:
    """Send status, sponsor alert, or [UPGRADE PROPOSAL] via business.nextlevelai@gmail.com."""
    assert_business_isolation()
    user = os.getenv("GMAIL_USER", "business.nextlevelai@gmail.com").strip()
    app_pw = os.getenv("GMAIL_APP_PASSWORD", "").strip()
    if not app_pw:
        return {"status": "SKIPPED_NO_APP_PASSWORD", "to": user}

    msg = EmailMessage()
    msg["From"] = user
    msg["To"] = user
    msg["Subject"] = f"[NextLevel AI Agency] {subject}"
    msg.set_content(body)

    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20) as smtp:
        smtp.login(user, app_pw)
        smtp.send_message(msg)
    return {"status": "SENT", "to": user}
