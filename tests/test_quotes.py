"""Tests for quote selection, deduplication, and history persistence."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

from src.quotes import (
    BRAND_HASHTAG,
    CAPTION_CTAS,
    HASHTAG_POOL,
    MAX_POSTED_HISTORY,
    Quote,
    format_caption,
    load_curated_quotes,
    load_history,
    pick_cta,
    pick_hashtags,
    pick_next_quote,
    prune_posted_quotes,
    save_history,
)


def test_history_roundtrip(tmp_path: Path) -> None:
    history_file = tmp_path / "posted_quotes.json"
    quote = Quote(text="Simplicity is the ultimate sophistication.", author="Leonardo da Vinci")

    save_history(
        quote,
        "cobalt_white",
        history_file,
        cta="Read that again.",
        hashtags=[BRAND_HASHTAG, "#quotes", "#mindset"],
        music_name="warm_pad.mp3",
    )
    loaded = load_history(history_file)

    assert quote.digest in loaded["posted"]
    assert loaded["last_palette"] == "cobalt_white"
    assert loaded["recent_ctas"] == ["Read that again."]
    assert loaded["last_hashtags"] == [BRAND_HASHTAG, "#quotes", "#mindset"]
    assert loaded["recent_music"] == ["warm_pad.mp3"]


def test_pick_next_quote_skips_seen(tmp_path: Path) -> None:
    history_file = tmp_path / "posted_quotes.json"
    seen_quote = Quote(text="Already posted quote.", author="Author A")
    fresh_quote = Quote(text="Fresh unseen quote for today.", author="Author B")
    save_history(seen_quote, "Blue bg - White text", history_file)

    with patch("src.quotes.fetch_online_quotes", return_value=[seen_quote, fresh_quote]):
        picked = pick_next_quote(history_file, quotes_path=tmp_path / "missing_quotes.json")

    assert picked == fresh_quote


def test_curated_quotes_bank_checked_first(tmp_path: Path) -> None:
    history_file = tmp_path / "posted_quotes.json"
    quotes_file = tmp_path / "quotes.json"
    quotes_file.write_text(
        json.dumps([{"text": "Curated quote one.", "author": ""}]),
        encoding="utf-8",
    )

    loaded = load_curated_quotes(quotes_file)
    assert len(loaded) == 1
    assert loaded[0].text == "Curated quote one."

    online_quote = Quote(text="Online fallback quote.", author="Author X")
    with patch("src.quotes.fetch_online_quotes", return_value=[online_quote]) as mock_online:
        picked = pick_next_quote(history_file, quotes_path=quotes_file)
        assert picked.text == "Curated quote one."
        mock_online.assert_not_called()

    # Once curated quote is posted, it falls back to online quotes
    save_history(picked, "cobalt_white", history_file)
    with patch("src.quotes.fetch_online_quotes", return_value=[online_quote]) as mock_online:
        picked_next = pick_next_quote(history_file, quotes_path=quotes_file)
        assert picked_next == online_quote
        mock_online.assert_called_once()


def test_format_caption() -> None:
    quote = Quote(text="Stay hungry, stay foolish.", author="Steve Jobs")
    caption = format_caption(quote)
    assert '"Stay hungry, stay foolish."' in caption
    assert "— Steve Jobs" in caption
    assert any(cta in caption for cta in CAPTION_CTAS)
    assert BRAND_HASHTAG in caption


def test_format_caption_without_author() -> None:
    quote = Quote(text="Just a standalone quote.", author="")
    caption = format_caption(quote)
    assert '"Just a standalone quote."' in caption
    assert "—" not in caption
    assert any(cta in caption for cta in CAPTION_CTAS)
    assert BRAND_HASHTAG in caption


def test_pick_cta_and_hashtags_avoid_repeats() -> None:
    recent_ctas = list(CAPTION_CTAS[:4])
    for _ in range(15):
        cta = pick_cta(recent_ctas)
        assert cta not in recent_ctas

    prev_tags = [BRAND_HASHTAG, *HASHTAG_POOL[:4]]
    next_tags = pick_hashtags(prev_tags, count=4)
    assert next_tags[0] == BRAND_HASHTAG
    assert len(next_tags) == 5
    assert set(next_tags[1:]).isdisjoint(set(prev_tags[1:]))


def test_save_history_caps_posted_size(tmp_path: Path) -> None:
    history_file = tmp_path / "posted_quotes.json"
    seed = {"posted": [f"old_{i}" for i in range(MAX_POSTED_HISTORY + 25)]}
    history_file.write_text(json.dumps(seed), encoding="utf-8")

    save_history(Quote(text="Newest quote.", author=""), "cobalt_white", history_file)
    loaded = load_history(history_file)

    assert len(loaded["posted"]) == MAX_POSTED_HISTORY
    assert "old_0" not in loaded["posted"]
    assert Quote(text="Newest quote.", author="").digest == loaded["posted"][-1]


def test_prune_posted_quotes(tmp_path: Path) -> None:
    history_file = tmp_path / "posted_quotes.json"
    quotes_file = tmp_path / "quotes.json"
    posted_q = Quote(text="Already posted quote.", author="")
    unseen_q = Quote(text="Unposted queued quote.", author="Author")

    save_history(posted_q, "cobalt_white", history_file)
    quotes_file.write_text(
        json.dumps(
            [
                {"text": posted_q.text, "author": posted_q.author},
                {"text": unseen_q.text, "author": unseen_q.author},
            ]
        ),
        encoding="utf-8",
    )

    removed = prune_posted_quotes(quotes_file, history_file)
    assert removed == 1
    remaining = load_curated_quotes(quotes_file)
    assert remaining == [unseen_q]
