"""Tests for randomized Reel scheduling gate."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path

from src.quotes import Quote, load_history, save_history
from src.schedule_gate import (
    MAX_REEL_GAP_HOURS,
    MIN_REEL_GAP_HOURS,
    compute_next_reel_at,
    should_run_scheduled_reel,
)


def test_compute_next_reel_at_within_bounds() -> None:
    now = datetime(2026, 12, 4, 12, 0, 0, tzinfo=timezone.utc)
    for _ in range(25):
        next_iso = compute_next_reel_at(now=now)
        next_dt = datetime.fromisoformat(next_iso)
        delta_hours = (next_dt - now).total_seconds() / 3600.0
        assert MIN_REEL_GAP_HOURS <= delta_hours <= MAX_REEL_GAP_HOURS


def test_should_run_scheduled_reel_respects_timestamp(tmp_path: Path) -> None:
    history = tmp_path / "posted_quotes.json"
    now = datetime(2026, 12, 4, 12, 0, 0, tzinfo=timezone.utc)

    # Missing file -> should run
    assert should_run_scheduled_reel(history, now=now)[0] is True

    # Future next_reel_at -> should skip
    future = (now + timedelta(hours=2)).isoformat()
    history.write_text(json.dumps({"next_reel_at": future}), encoding="utf-8")
    should_run, _ = should_run_scheduled_reel(history, now=now)
    assert should_run is False

    # Past next_reel_at -> should run
    past = (now - timedelta(minutes=5)).isoformat()
    history.write_text(json.dumps({"next_reel_at": past}), encoding="utf-8")
    should_run, _ = should_run_scheduled_reel(history, now=now)
    assert should_run is True


def test_manual_run_preserves_next_reel_at(tmp_path: Path) -> None:
    history = tmp_path / "posted_quotes.json"
    scheduled_time = "2026-12-04T20:00:00+00:00"
    history.write_text(json.dumps({"next_reel_at": scheduled_time}), encoding="utf-8")

    # Manual run passes next_reel_at=None
    save_history(
        quote=Quote(text="Manual run quote.", author=""),
        palette_name="cobalt_white",
        history_path=history,
        next_reel_at=None,
    )
    loaded = load_history(history)
    assert loaded["next_reel_at"] == scheduled_time
