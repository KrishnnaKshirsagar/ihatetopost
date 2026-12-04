"""Tests for appending and pruning data/quotes.json."""

from __future__ import annotations

import json
from pathlib import Path

from src.manage_quotes import _quote_digest, update_quote_bank


def test_update_quote_bank_appends_and_prunes(tmp_path: Path) -> None:
    quotes_file = tmp_path / "quotes.json"
    history_file = tmp_path / "posted_quotes.json"

    already_posted = "Already posted quote text."
    queued_unseen = "Still waiting in queue."
    quotes_file.write_text(
        json.dumps(
            [
                {"text": already_posted, "author": ""},
                {"text": queued_unseen, "author": "A"},
                {"text": queued_unseen, "author": "A"},  # duplicate
            ]
        ),
        encoding="utf-8",
    )
    history_file.write_text(
        json.dumps({"posted": [_quote_digest(already_posted)]}),
        encoding="utf-8",
    )

    status, count = update_quote_bank(
        text="Brand new quote from internet.",
        author="Someone",
        quotes_path=quotes_file,
        history_path=history_file,
        prune_posted=True,
    )
    assert status == "added"
    assert count == 2

    saved = json.loads(quotes_file.read_text(encoding="utf-8"))
    texts = [item["text"] for item in saved]
    assert texts == [queued_unseen, "Brand new quote from internet."]


def test_update_quote_bank_skips_already_posted(tmp_path: Path) -> None:
    quotes_file = tmp_path / "quotes.json"
    history_file = tmp_path / "posted_quotes.json"
    quotes_file.write_text("[]", encoding="utf-8")
    history_file.write_text(
        json.dumps({"posted": [_quote_digest("Posted before.")]}),
        encoding="utf-8",
    )

    status, count = update_quote_bank(
        text="Posted before.",
        quotes_path=quotes_file,
        history_path=history_file,
    )
    assert status == "already_posted"
    assert count == 0
