"""Department 6: Security & Backup Guardian — DB backups + cloud storage cleanup."""

from __future__ import annotations

import shutil
from pathlib import Path

from core.config import AgencyConfig, BACKUPS_DIR, OUTPUT_DIR, TEMP_DIR, ist_now
from core.memory_db import DB_PATH, STRATEGY_PATH


def backup_agency_state(max_keep: int = 3) -> Path | None:
    """Create lightweight JSON snapshot of strategy_memory.json; prune old backups to keep repo tiny."""
    stamp = ist_now().strftime("%Y%m%d_%H%M%S")
    snap_dir = BACKUPS_DIR / stamp
    snap_dir.mkdir(parents=True, exist_ok=True)

    copied = False
    for src in (STRATEGY_PATH,):
        if src.exists():
            shutil.copy2(src, snap_dir / src.name)
            copied = True

    all_snaps = sorted([p for p in BACKUPS_DIR.iterdir() if p.is_dir()])
    for old in all_snaps[:-max_keep]:
        shutil.rmtree(old, ignore_errors=True)

    return snap_dir if copied else None


def cleanup_temp_storage(keep_output_in_dry_run: bool = False) -> int:
    """Purge temp_render/ and rendered MP4s to keep GitHub Actions & repo storage near zero."""
    if not AgencyConfig().auto_clean_temp:
        return 0

    removed = 0
    for f in TEMP_DIR.glob("*"):
        if f.is_file():
            f.unlink(missing_ok=True)
            removed += 1

    if not keep_output_in_dry_run:
        for pattern in ("*.mp4", "*_cover.jpg"):
            for f in OUTPUT_DIR.glob(pattern):
                f.unlink(missing_ok=True)
                removed += 1
    return removed
