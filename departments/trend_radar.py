"""Department 1: Trend Radar — 12h AI/Tech news scraper, SQLite dedup, dark-mode proof capture."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import feedparser

from core.config import TEMP_DIR
from core.memory_db import is_topic_seen, record_topic

RSS_FEEDS = [
    ("TechCrunch AI", "https://techcrunch.com/category/artificial-intelligence/feed/"),
    ("The Verge AI", "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml"),
    ("Hacker News AI", "https://hnrss.org/newest?q=AI+OR+LLM+OR+OpenAI+OR+Claude&points=30"),
    ("HuggingFace Blog", "https://huggingface.co/blog/feed.xml"),
]


@dataclass
class TrendCandidate:
    topic_hash: str
    title: str
    summary: str
    source: str
    url: str
    screenshot_path: str | None = None


def _hash_title(title: str) -> str:
    return hashlib.sha256(title.strip().lower().encode("utf-8")).hexdigest()[:16]


def fetch_fresh_trend(manual_topic: str | None = None, capture_proof: bool = True) -> TrendCandidate:
    """Return a fresh, non-duplicate AI/tech topic (or use manual_topic)."""
    if manual_topic and manual_topic.strip():
        title = manual_topic.strip()
        t_hash = _hash_title(title)
        record_topic(t_hash, title, source="manual", url="")
        return TrendCandidate(
            topic_hash=t_hash,
            title=title,
            summary=f"Deep dive and practical breakdown of: {title}",
            source="manual",
            url="",
        )

    cutoff = datetime.now(timezone.utc) - timedelta(hours=12)
    fallback_candidates: list[TrendCandidate] = []

    for source_name, feed_url in RSS_FEEDS:
        try:
            parsed = feedparser.parse(feed_url)
            for entry in parsed.entries[:10]:
                title = (entry.get("title") or "").strip()
                if not title:
                    continue
                t_hash = _hash_title(title)
                if is_topic_seen(t_hash):
                    continue

                link = (entry.get("link") or "").strip()
                summary = (entry.get("summary") or title)[:400]
                cand = TrendCandidate(
                    topic_hash=t_hash,
                    title=title,
                    summary=summary,
                    source=source_name,
                    url=link,
                )

                published_parsed = entry.get("published_parsed")
                if published_parsed:
                    pub_dt = datetime(*published_parsed[:6], tzinfo=timezone.utc)
                    if pub_dt >= cutoff:
                        record_topic(t_hash, title, source=source_name, url=link)
                        if capture_proof and link:
                            cand.screenshot_path = capture_dark_proof(link, t_hash)
                        return cand
                fallback_candidates.append(cand)
        except Exception:
            continue

    if fallback_candidates:
        chosen = fallback_candidates[0]
        record_topic(chosen.topic_hash, chosen.title, source=chosen.source, url=chosen.url)
        if capture_proof and chosen.url:
            chosen.screenshot_path = capture_dark_proof(chosen.url, chosen.topic_hash)
        return chosen

    evergreen = "Free Open-Source AI Automation Workflow That Saves 2 Hours Daily"
    e_hash = _hash_title(f"{evergreen}-{datetime.now(timezone.utc).strftime('%Y%m%d%H')}")
    record_topic(e_hash, evergreen, source="evergreen_fallback", url="")
    return TrendCandidate(
        topic_hash=e_hash,
        title=evergreen,
        summary="Practical no-cost AI workflow for Indian creators, students, and developers.",
        source="evergreen_fallback",
        url="",
    )


def capture_dark_proof(url: str, slug: str, out_dir: Path = TEMP_DIR) -> str | None:
    """Capture a 1080p dark-mode proof screenshot via Playwright if available."""
    out_path = out_dir / f"proof_{slug}.png"
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(
                viewport={"width": 1080, "height": 1080},
                color_scheme="dark",
            )
            page = context.new_page()
            page.goto(url, wait_until="domcontentloaded", timeout=15000)
            page.screenshot(path=str(out_path))
            browser.close()
        return str(out_path)
    except Exception:
        return None
