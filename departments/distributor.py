"""Department 4: Multi-Platform Distributor — 2 YouTube Channels, Blogspot, & Schedule-Guarded IG/FB."""

from __future__ import annotations

import os
import random
import time
from pathlib import Path
from typing import Any

import requests

from core.auto_learn import log_mistake_and_adapt
from core.config import AgencyConfig, is_ig_fb_schedule_locked
from core.memory_db import count_today_uploads, record_publication
from departments.viral_agency import ScriptPackage


def _anti_ban_jitter(dry_run: bool) -> None:
    """Human-like delay between platform calls to avoid burst automation flags."""
    if not dry_run:
        time.sleep(random.uniform(3.0, 7.5))


def _refresh_google_token(client_id: str, client_secret: str, refresh_token: str) -> str | None:
    if not (client_id and client_secret and refresh_token):
        return None
    resp = requests.post(
        "https://oauth2.googleapis.com/token",
        data={
            "client_id": client_id,
            "client_secret": client_secret,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        },
        timeout=20,
    )
    if resp.status_code == 200:
        return resp.json().get("access_token")
    return None


def publish_youtube_channel(
    channel_key: str,
    refresh_token_env: str,
    video_path: Path,
    cover_path: Path | None,
    pkg: ScriptPackage,
    run_id: str,
    video_format: str = "short",
    dry_run: bool = False,
) -> dict[str, Any]:
    """Upload 1 Short or 1 Long-Form video/day per YouTube channel (anti-ban cap)."""
    cfg = AgencyConfig()
    yt_bucket = "youtube_long" if video_format == "long" else "youtube_short"
    daily_cap = cfg.max_daily_yt_long_per_ch if video_format == "long" else cfg.max_daily_yt_shorts_per_ch
    if count_today_uploads(yt_bucket, channel_key) >= daily_cap:
        return {"platform": yt_bucket, "channel": channel_key, "status": "SKIPPED_DAILY_CAP"}

    refresh_token = os.getenv(refresh_token_env, "").strip()
    client_id = os.getenv("YT_GOOGLE_CLIENT_ID", "").strip()
    client_secret = os.getenv("YT_GOOGLE_CLIENT_SECRET", "").strip()

    if dry_run or not (refresh_token and client_id and client_secret):
        status = "DRY_RUN" if dry_run else "SKIPPED_NO_OAUTH"
        record_publication(run_id, yt_bucket, channel_key, pkg.topic, "pending", status)
        return {"platform": yt_bucket, "channel": channel_key, "status": status}

    _anti_ban_jitter(dry_run)
    try:
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build
        from googleapiclient.http import MediaFileUpload

        access_token = _refresh_google_token(client_id, client_secret, refresh_token)
        if not access_token:
            raise RuntimeError("Failed to refresh Google OAuth token")

        creds = Credentials(
            token=access_token,
            refresh_token=refresh_token,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=client_id,
            client_secret=client_secret,
        )
        yt = build("youtube", "v3", credentials=creds)
        body = {
            "snippet": {
                "title": pkg.youtube_title[:95],
                "description": f"{pkg.youtube_description}\n\n{' '.join(pkg.hashtags)}",
                "tags": [h.lstrip("#") for h in pkg.hashtags],
                "categoryId": "28",
            },
            "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False},
        }
        media = MediaFileUpload(str(video_path), chunksize=-1, resumable=True, mimetype="video/mp4")
        resp = yt.videos().insert(part="snippet,status", body=body, media_body=media).execute()
        vid_id = resp.get("id", "")
        if vid_id and cover_path and cover_path.exists():
            try:
                thumb = MediaFileUpload(str(cover_path), mimetype="image/jpeg")
                yt.thumbnails().set(videoId=vid_id, media_body=thumb).execute()
            except Exception:
                pass
        record_publication(run_id, yt_bucket, channel_key, pkg.topic, vid_id, "PUBLISHED")
        return {"platform": yt_bucket, "channel": channel_key, "status": "PUBLISHED", "id": vid_id}
    except Exception as exc:
        err_str = str(exc)
        log_mistake_and_adapt("distributor", f"{channel_key} upload failed: {err_str}", "Check YT OAuth token")
        record_publication(run_id, yt_bucket, channel_key, pkg.topic, "", "FAILED")
        if any(tok in err_str.lower() for tok in ("invalid_grant", "token", "401", "403", "expired")):
            from departments.discord_bot import send_discord_alert

            send_discord_alert(
                f"Human Verification Needed: {channel_key}",
                f"OAuth token expired or rejected (`{err_str[:180]}`). Re-authorize or Publish App on Google Cloud Console.",
                color=0xFF2A4B,
            )
        return {"platform": yt_bucket, "channel": channel_key, "status": "FAILED", "error": err_str}


def publish_blogspot(pkg: ScriptPackage, run_id: str, dry_run: bool = False) -> dict[str, Any]:
    """Publish SEO companion post to Blogspot via Blogger API v3."""
    cfg = AgencyConfig()
    if count_today_uploads("blogspot", "main_blog") >= cfg.max_daily_blog_posts:
        return {"platform": "blogspot", "status": "SKIPPED_DAILY_CAP"}

    blog_id = os.getenv("BLOGSPOT_BLOG_ID", "").strip()
    refresh_token = os.getenv("YT_CH1_REFRESH_TOKEN", "").strip()
    client_id = os.getenv("YT_GOOGLE_CLIENT_ID", "").strip()
    client_secret = os.getenv("YT_GOOGLE_CLIENT_SECRET", "").strip()

    if dry_run or not (blog_id and refresh_token and client_id and client_secret):
        status = "DRY_RUN" if dry_run else "SKIPPED_NO_BLOG_CONFIG"
        record_publication(run_id, "blogspot", "main_blog", pkg.topic, "pending", status)
        return {"platform": "blogspot", "status": status}

    _anti_ban_jitter(dry_run)
    access_token = _refresh_google_token(client_id, client_secret, refresh_token)
    if not access_token:
        return {"platform": "blogspot", "status": "FAILED_TOKEN"}

    html_content = "<p>" + pkg.blog_markdown.replace("\n\n", "</p><p>").replace("\n", "<br/>") + "</p>"
    resp = requests.post(
        f"https://www.googleapis.com/blogger/v3/blogs/{blog_id}/posts/",
        headers={"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"},
        json={
            "kind": "blogger#post",
            "title": pkg.youtube_title,
            "content": html_content,
            "labels": [h.lstrip("#") for h in pkg.hashtags],
        },
        timeout=25,
    )
    if resp.status_code in (200, 201):
        post_id = resp.json().get("id", "")
        record_publication(run_id, "blogspot", "main_blog", pkg.topic, post_id, "PUBLISHED")
        return {"platform": "blogspot", "status": "PUBLISHED", "id": post_id}
    return {"platform": "blogspot", "status": "FAILED", "code": resp.status_code}


def distribute_all(
    video_path: Path,
    pkg: ScriptPackage,
    run_id: str,
    cover_path: Path | None = None,
    video_format: str = "short",
    dry_run: bool = False,
) -> list[dict[str, Any]]:
    """Distribute 1 Short + 1 Long/day per YT channel, Blogspot, & 1 Reel/day (2 after algo trained)."""
    cfg = AgencyConfig()
    results: list[dict[str, Any]] = []
    results.append(publish_youtube_channel("yt_ch1", "YT_CH1_REFRESH_TOKEN", video_path, cover_path, pkg, run_id, video_format, dry_run))
    results.append(publish_youtube_channel("yt_ch2", "YT_CH2_REFRESH_TOKEN", video_path, cover_path, pkg, run_id, video_format, dry_run))
    results.append(publish_blogspot(pkg, run_id, dry_run))

    locked, reason = is_ig_fb_schedule_locked()
    if locked:
        record_publication(run_id, "instagram_facebook", "@nextlevelai.dipe", pkg.topic, "locked", "LOCKED_SCHEDULE")
        results.append({"platform": "instagram_facebook", "status": "LOCKED_SCHEDULE", "reason": reason})
    elif video_format == "long":
        results.append({"platform": "instagram_facebook", "status": "SKIPPED_LONG_FORMAT_YT_ONLY"})
    elif count_today_uploads("instagram_facebook", "@nextlevelai.dipe") >= cfg.max_daily_ig_fb_posts:
        results.append({"platform": "instagram_facebook", "status": "SKIPPED_DAILY_CAP"})
    else:
        results.append({"platform": "instagram_facebook", "status": "READY_FOR_GRAPH_API", "daily_cap": cfg.max_daily_ig_fb_posts})

    return results
