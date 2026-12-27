"""Hermes Main Orchestrator — Coordinates all 7 departments with anti-ban & isolation guards."""

from __future__ import annotations

import argparse
import re

from datetime import date

from core.auto_learn import log_mistake_and_adapt
from core.config import AgencyConfig, assert_business_isolation, ist_now
from core.memory_db import init_db, load_strategy, save_strategy
from departments.discord_bot import send_discord_alert
from departments.distributor import distribute_all
from departments.email_guardian import send_agency_email
from departments.niche_learner import learn_from_top_performers
from departments.revenue_agent import find_placeholder_affiliates, match_affiliate_offer
from departments.security_backup import backup_agency_state, cleanup_temp_storage
from departments.studio_engine import render_vertical_video
from departments.trend_radar import fetch_fresh_trend
from departments.viral_agency import generate_viral_script


def _slugify(text: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "_", text.lower()).strip("_")
    return (cleaned[:36] or "nextlevel_ai_reel") + "_" + ist_now().strftime("%Y%m%d_%H%M")


def is_trained_for_publish(virality_score: float) -> tuple[bool, int]:
    """Ensure system completed enough practice cycles and passes virality gate before publishing."""
    cfg = AgencyConfig()
    strategy = load_strategy()
    practice_count = int(strategy.get("practice_runs_count", 0))
    return (practice_count >= cfg.min_practice_runs and virality_score >= cfg.min_virality_score), practice_count


def _record_practice_cycle(topic: str, virality_score: float, critic_notes: str) -> int:
    """Log a daytime practice/self-training cycle into strategy_memory.json."""
    strategy = load_strategy()
    count = int(strategy.get("practice_runs_count", 0)) + 1
    strategy["practice_runs_count"] = count
    history = strategy.setdefault("practice_log", [])
    history.append(
        {
            "cycle": count,
            "topic": topic[:120],
            "virality_score": virality_score,
            "notes": critic_notes[:180],
            "timestamp_ist": ist_now().isoformat(),
        }
    )
    strategy["practice_log"] = history[-30:]
    save_strategy(strategy)
    return count


def run_pipeline(
    topic: str = "",
    style: str = "fast",
    video_format: str = "short",
    practice: bool = False,
    dry_run: bool = False,
) -> dict:
    """Execute practice-training or publish pipeline for NextLevel AI."""
    assert_business_isolation()
    init_db()
    run_id = ist_now().strftime("run_%Y%m%d_%H%M%S")

    try:
        study_stats = learn_from_top_performers() if practice else {"studied": 0, "patterns_added": 0}
        trend = fetch_fresh_trend(manual_topic=topic or None, capture_proof=not (dry_run or practice))
        pkg = generate_viral_script(trend.title, trend.summary, style="deep" if video_format == "long" else style)
        affiliate = match_affiliate_offer(trend.title, trend.summary)
        if affiliate.get("footer"):
            pkg.youtube_description = f"{pkg.youtube_description}{affiliate['footer']}"
            pkg.blog_markdown = f"{pkg.blog_markdown}{affiliate['footer']}"
        slug = _slugify(trend.title)
        try:
            media = render_vertical_video(
                script_text=pkg.voice_script,
                caption_lines=pkg.caption_lines,
                topic=trend.title,
                slug=slug,
                video_format=video_format,
            )
        except Exception as render_exc:
            log_mistake_and_adapt(
                "studio_engine",
                f"Primary render failed: {render_exc}",
                "Auto-cleaned temp_render and retried render_vertical_video",
            )
            cleanup_temp_storage(keep_output_in_dry_run=True)
            media = render_vertical_video(
                script_text=pkg.voice_script,
                caption_lines=pkg.caption_lines,
                topic=trend.title,
                slug=f"{slug}_retry",
                video_format=video_format,
            )

        if practice:
            cycle = _record_practice_cycle(trend.title, pkg.virality_score, pkg.critic_notes)
            backup_dir = backup_agency_state()
            cleaned = cleanup_temp_storage(keep_output_in_dry_run=False)
            summary = (
                f"Practice Cycle #{cycle} Complete (No Upload)\n"
                f"Niche Study: `{study_stats['studied']}` top videos analyzed (`+{study_stats['patterns_added']}` patterns)\n"
                f"Topic: **{trend.title}** | Virality: `{pkg.virality_score}/10`\n"
                f"Critic: {pkg.critic_notes} | Temp purged: `{cleaned}` | Backup: `{backup_dir}`"
            )
            send_discord_alert("Hermes Practice & Training Cycle", summary, color=0xA855F7)
            return {
                "status": "PRACTICE_COMPLETE",
                "practice_cycle": cycle,
                "topic": trend.title,
                "virality_score": pkg.virality_score,
            }

        trained, practice_count = is_trained_for_publish(pkg.virality_score)
        if not trained and not dry_run:
            cycle = _record_practice_cycle(trend.title, pkg.virality_score, f"Held from publish: {pkg.critic_notes}")
            cleanup_temp_storage(keep_output_in_dry_run=False)
            msg = (
                f"Skipped YouTube/Blogspot publish — Training Gate not yet met "
                f"(practice={practice_count}/{AgencyConfig().min_practice_runs}, score={pkg.virality_score}). "
                f"Logged as Practice Cycle #{cycle}."
            )
            send_discord_alert("Training Gate: Held Publish", msg, color=0xFFE600)
            return {"status": "HOLD_TRAINING_NOT_READY", "practice_cycle": cycle, "virality_score": pkg.virality_score}

        dist_results = distribute_all(
            media.video_path,
            pkg,
            run_id=run_id,
            cover_path=media.cover_path,
            video_format=video_format,
            dry_run=dry_run,
        )
        backup_dir = backup_agency_state()
        cleaned = cleanup_temp_storage(keep_output_in_dry_run=dry_run)

        cfg = AgencyConfig()
        days_left = max((date.fromisoformat(cfg.target_deadline) - ist_now().date()).days, 0)
        summary = (
            f"Run: `{run_id}` | Style: `{style}` | TTS: `{media.tts_engine}`\n"
            f"Target: **1M/platform by {cfg.target_deadline}** (`{days_left}d` left)\n"
            f"Topic: **{trend.title}** (Virality: `{pkg.virality_score}/10`)\n"
            f"Video: `{media.video_path.name}` ({media.duration_sec}s)\n"
            f"Distribution: `{dist_results}`\n"
            f"Backup: `{backup_dir}` | Temp files purged: `{cleaned}`"
        )
        send_discord_alert("Hermes Run Completed", summary, color=0x00F0FF)
        pending_aff = find_placeholder_affiliates()
        if pending_aff and not dry_run:
            send_discord_alert(
                "Affiliate Links Needed (Human Action)",
                f"Send `!affiliate <id> <your-real-url>` for: `{', '.join(pending_aff)}`",
                color=0xFFE600,
            )
        if not dry_run:
            send_agency_email(f"Run Report: {trend.title[:45]}", summary)

        return {
            "status": "SUCCESS",
            "run_id": run_id,
            "topic": trend.title,
            "virality_score": pkg.virality_score,
            "tts_engine": media.tts_engine,
            "video_path": str(media.video_path),
            "distribution": dist_results,
        }
    except Exception as exc:
        log_mistake_and_adapt("hermes_orchestrator", str(exc), "Auto-captured exception in run_pipeline")
        send_discord_alert("Hermes Run FAILED", f"Run `{run_id}` failed: {exc}", color=0xFF2A4B)
        send_agency_email("URGENT: Hermes Pipeline Failure", f"Run {run_id} failed:\n{exc}")
        raise


def main() -> None:
    parser = argparse.ArgumentParser(description="Hermes Autonomous Media Agency Orchestrator")
    parser.add_argument("--topic", default="", help="Optional manual topic override")
    parser.add_argument("--style", default="fast", choices=["fast", "deep"], help="Pacing style")
    parser.add_argument("--format", dest="video_format", default="short", choices=["short", "long"], help="short (9:16) or long (16:9)")
    parser.add_argument("--practice", action="store_true", help="Self-training/practice cycle without publishing")
    parser.add_argument("--dry-run", action="store_true", help="Render locally without external uploads")
    args = parser.parse_args()

    result = run_pipeline(
        topic=args.topic,
        style=args.style,
        video_format=args.video_format,
        practice=args.practice,
        dry_run=args.dry_run,
    )
    print(result)


if __name__ == "__main__":
    main()
