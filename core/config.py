"""Central configuration and strict business-isolation guards."""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, date
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")

IST = ZoneInfo("Asia/Kolkata")
DATA_DIR = ROOT_DIR / "data"
BACKUPS_DIR = DATA_DIR / "backups"
TEMP_DIR = ROOT_DIR / "temp_render"
OUTPUT_DIR = ROOT_DIR / "output"
ASSETS_DIR = ROOT_DIR / "assets"

for _d in (DATA_DIR, BACKUPS_DIR, TEMP_DIR, OUTPUT_DIR, ASSETS_DIR):
    _d.mkdir(parents=True, exist_ok=True)


def ist_now() -> datetime:
    """Return current timezone-aware datetime in Asia/Kolkata (IST)."""
    return datetime.now(IST)


def assert_business_isolation() -> None:
    """Prevent accidental cross-contamination with WealthPaath or WhatsApp."""
    gmail = os.getenv("GMAIL_USER", "").strip().lower()
    if "wealthpaath" in gmail or "wealthpath" in gmail:
        raise RuntimeError(
            "ISOLATION VIOLATION: GMAIL_USER points to WealthPaath. "
            "NextLevel AI must use business.nextlevelai@gmail.com only."
        )
    for forbidden in ("WHATSAPP_ACCESS_TOKEN", "WHATSAPP_PHONE_NUMBER_ID"):
        if os.getenv(forbidden):
            raise RuntimeError(
                f"ISOLATION VIOLATION: {forbidden} must not be configured in NextLevel AI."
            )


def get_elevenlabs_keys() -> list[str]:
    """Collect all configured ElevenLabs API keys in rotation order."""
    names = [
        "ELEVENLABS_API_KEY",
        "ELEVENLABS_API_KEY_BACKUP",
        *[f"ELEVENLABS_API_KEY_{i}" for i in range(3, 15)],
    ]
    keys: list[str] = []
    for name in names:
        val = os.getenv(name, "").strip()
        if val and val not in keys:
            keys.append(val)
    return keys


def is_ig_fb_schedule_locked(today: date | None = None) -> tuple[bool, str]:
    """Return (locked, reason) to protect the active 29-day Meta Business Suite queue."""
    paused_flag = os.getenv("IG_FB_PAUSED_UNTIL_SCHEDULE_DONE", "true").lower() == "true"
    publish_after_str = os.getenv("IG_FB_PUBLISH_AFTER", "2027-01-23").strip()
    cur_date = today or ist_now().date()
    try:
        unlock_date = date.fromisoformat(publish_after_str)
    except ValueError:
        unlock_date = date(2027, 1, 23)

    if paused_flag and cur_date < unlock_date:
        return (
            True,
            f"IG/FB auto-publish locked until {unlock_date.isoformat()} "
            f"(today IST: {cur_date.isoformat()}) to protect scheduled Meta queue.",
        )
    return False, "IG/FB schedule lock expired; eligible for publishing."


@dataclass(frozen=True)
class AgencyConfig:
    brand_name: str = os.getenv("BRAND_NAME", "NextLevel AI")
    audience_region: str = "India"
    language_style: str = "Hinglish"
    target_followers_per_platform: int = 1_000_000
    target_deadline: str = "2027-03-01"
    ig_handle: str = os.getenv("IG_HANDLE", "@nextlevelai.dipe")
    fb_page_name: str = os.getenv("FB_PAGE_NAME", "Nextlevelai.dipe")
    gmail_user: str = os.getenv("GMAIL_USER", "business.nextlevelai@gmail.com")
    min_virality_score: float = float(os.getenv("MIN_VIRALITY_SCORE", "9.0"))
    min_practice_runs: int = int(os.getenv("MIN_PRACTICE_RUNS", "3"))
    algo_trained: bool = os.getenv("ALGO_TRAINED", "false").lower() == "true"
    max_daily_yt_shorts_per_ch: int = int(os.getenv("MAX_DAILY_YT_SHORTS_PER_CH", "1"))
    max_daily_yt_long_per_ch: int = int(os.getenv("MAX_DAILY_YT_LONG_PER_CH", "1"))
    max_daily_blog_posts: int = int(os.getenv("MAX_DAILY_BLOG_POSTS", "1"))
    max_daily_ig_fb_posts: int = 2 if os.getenv("ALGO_TRAINED", "false").lower() == "true" else 1
    auto_clean_temp: bool = os.getenv("AUTO_CLEAN_TEMP_MEDIA", "true").lower() == "true"
