"""Randomized schedule gate for spacing out Reel posts irregularly."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import random
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_HISTORY_FILE = ROOT_DIR / "data" / "posted_quotes.json"

MIN_REEL_GAP_HOURS = 4.0
MAX_REEL_GAP_HOURS = 7.5


def compute_next_reel_at(
    now: datetime | None = None,
    min_hours: float = MIN_REEL_GAP_HOURS,
    max_hours: float = MAX_REEL_GAP_HOURS,
) -> str:
    """Pick a randomized UTC timestamp between min_hours and max_hours from now."""
    current = now or datetime.now(timezone.utc)
    delay_hours = random.uniform(min_hours, max_hours)
    target = current + timedelta(hours=delay_hours)
    return target.astimezone(timezone.utc).isoformat()


def should_run_scheduled_reel(
    history_path: Path = DEFAULT_HISTORY_FILE,
    now: datetime | None = None,
) -> tuple[bool, str]:
    """Return (should_run, reason) based on next_reel_at in history_path."""
    current = now or datetime.now(timezone.utc)
    if not history_path.exists():
        return True, "No history file found; running now."

    try:
        data = json.loads(history_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return True, f"Could not parse history ({exc}); running now."

    next_raw = data.get("next_reel_at")
    if not next_raw:
        return True, "No next_reel_at scheduled yet; running now."

    try:
        normalized = str(next_raw).replace("Z", "+00:00")
        next_dt = datetime.fromisoformat(normalized)
        if next_dt.tzinfo is None:
            next_dt = next_dt.replace(tzinfo=timezone.utc)
    except Exception as exc:
        return True, f"Invalid next_reel_at '{next_raw}' ({exc}); running now."

    if current >= next_dt:
        return True, f"Due since {next_dt.isoformat()} (now={current.isoformat()})."

    remaining_mins = int((next_dt - current).total_seconds() // 60)
    return False, (
        f"Skipping until {next_dt.isoformat()} (~{remaining_mins} min remaining)."
    )


def main() -> int:
    should_run, reason = should_run_scheduled_reel()
    print(reason)

    gh_output = os.getenv("GITHUB_OUTPUT")
    if gh_output:
        with open(gh_output, "a", encoding="utf-8") as fh:
            fh.write(f"should_run={'true' if should_run else 'false'}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
