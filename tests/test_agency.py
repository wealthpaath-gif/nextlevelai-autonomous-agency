"""Verification suite for NextLevel AI Autonomous Agency."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from core.config import assert_business_isolation, get_elevenlabs_keys, is_ig_fb_schedule_locked
from departments.discord_bot import handle_discord_command
from departments.viral_agency import generate_viral_script


def test_business_isolation_blocks_wealthpaath(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GMAIL_USER", "wealthpaath@gmail.com")
    with pytest.raises(RuntimeError, match="ISOLATION VIOLATION"):
        assert_business_isolation()


def test_business_isolation_blocks_whatsapp(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GMAIL_USER", "business.nextlevelai@gmail.com")
    monkeypatch.setenv("WHATSAPP_ACCESS_TOKEN", "fake")
    with pytest.raises(RuntimeError, match="ISOLATION VIOLATION"):
        assert_business_isolation()


def test_ig_fb_schedule_lock_protects_meta_queue(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("IG_FB_PAUSED_UNTIL_SCHEDULE_DONE", "true")
    monkeypatch.setenv("IG_FB_PUBLISH_AFTER", "2027-01-23")
    locked_before, _ = is_ig_fb_schedule_locked(today=date(2026, 12, 25))
    assert locked_before is True

    locked_after, _ = is_ig_fb_schedule_locked(today=date(2027, 1, 23))
    assert locked_after is False


def test_elevenlabs_key_pool_loaded() -> None:
    keys = get_elevenlabs_keys()
    assert len(keys) >= 1


def test_viral_script_meets_quality_gate() -> None:
    pkg = generate_viral_script(
        "Free AI Coding Agent Workflow",
        "Automate repetitive coding tasks in 2 minutes at zero cost.",
        style="fast",
    )
    assert pkg.virality_score >= 8.8
    assert len(pkg.hashtags) == 5
    assert "hello dosto" not in pkg.voice_script.lower()


def test_nextlevelai_is_india_hinglish_only() -> None:
    from core.config import AgencyConfig

    cfg = AgencyConfig()
    assert cfg.audience_region == "India"
    assert cfg.language_style == "Hinglish"
    assert cfg.target_followers_per_platform == 1_000_000
    assert cfg.target_deadline == "2027-03-01"


def test_revenue_agent_affiliate_and_sponsor() -> None:
    from departments.revenue_agent import draft_sponsor_reply, find_placeholder_affiliates, match_affiliate_offer

    aff = match_affiliate_offer("Free AI Automation Workflow", "Automate tasks")
    assert aff["matched"] is True
    assert "affiliate" in aff["footer"].lower()
    assert isinstance(find_placeholder_affiliates(), list)

    spam = draft_sponsor_reply("x@scam.com", "Bank OTP required", "Send otp")
    assert spam["status"] == "IGNORED_SPAM"

    legit = draft_sponsor_reply("brand@ai.com", "Paid Reel Collaboration", "Want 1 Short")
    assert legit["status"] == "DRAFT_READY"


def test_daily_cadence_caps() -> None:
    from core.config import AgencyConfig

    cfg = AgencyConfig()
    assert cfg.max_daily_yt_shorts_per_ch == 1
    assert cfg.max_daily_yt_long_per_ch == 1
    assert cfg.max_daily_ig_fb_posts == 1


def test_training_gate_blocks_until_trained(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import json
    from core import hermes_orchestrator, memory_db

    strat_file = tmp_path / "strategy.json"
    strat_file.write_text(json.dumps({"practice_runs_count": 1}), encoding="utf-8")
    monkeypatch.setattr(hermes_orchestrator, "load_strategy", lambda: json.loads(strat_file.read_text()))

    ready_low, count = hermes_orchestrator.is_trained_for_publish(9.5)
    assert ready_low is False
    assert count == 1

    strat_file.write_text(json.dumps({"practice_runs_count": 3}), encoding="utf-8")
    ready_ok, count2 = hermes_orchestrator.is_trained_for_publish(9.2)
    assert ready_ok is True
    assert count2 == 3


def test_niche_learner_updates_strategy(monkeypatch: pytest.MonkeyPatch) -> None:
    from departments import niche_learner

    monkeypatch.setattr(
        niche_learner,
        "fetch_top_niche_videos",
        lambda max_per_query=4: [
            {"video_id": "abc123", "title": "Free AI Tool Saves 5 Hours Daily!", "channel": "Tech", "view_count": 120000, "duration_sec": 55}
        ],
    )
    res = niche_learner.learn_from_top_performers()
    assert res["studied"] == 1
    from core.memory_db import load_strategy
    strat = load_strategy()
    assert "learned_blog_patterns" in strat
    assert "learned_reels_patterns" in strat


def test_discord_command_parser() -> None:
    from departments.discord_chat_bot import generate_conversational_reply

    assert "Hermes Online" in handle_discord_command("!status")
    assert "Usage:" in handle_discord_command("!affiliate bad")
    assert "Commands:" in handle_discord_command("unknown")
    assert "Hermes Online" in generate_conversational_reply("!status", channel_name="general")
