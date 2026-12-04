"""CLI utility (stdlib-only) to append or prune quotes in data/quotes.json."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_QUOTES_FILE = ROOT_DIR / "data" / "quotes.json"
DEFAULT_HISTORY_FILE = ROOT_DIR / "data" / "posted_quotes.json"


def _quote_digest(text: str) -> str:
    normalized = " ".join(text.lower().split())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:16]


def _load_json(path: Path, default: object) -> object:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def update_quote_bank(
    text: str = "",
    author: str = "",
    quotes_path: Path = DEFAULT_QUOTES_FILE,
    history_path: Path = DEFAULT_HISTORY_FILE,
    prune_posted: bool = True,
) -> tuple[str, int]:
    """Append a quote if provided (deduplicated) and optionally prune posted quotes."""
    raw_quotes = list(_load_json(quotes_path, []))
    history = dict(_load_json(history_path, {}))
    posted_digests = set(history.get("posted", []))

    cleaned: list[dict[str, str]] = []
    seen_digests: set[str] = set()
    for item in raw_quotes:
        item_text = " ".join(str(item.get("text", "")).split())
        item_author = " ".join(str(item.get("author", "")).split())
        if not item_text:
            continue
        digest = _quote_digest(item_text)
        if digest in seen_digests:
            continue
        if prune_posted and digest in posted_digests:
            continue
        seen_digests.add(digest)
        cleaned.append({"text": item_text, "author": item_author})

    clean_text = " ".join(text.split())
    clean_author = " ".join(author.split())
    status = "pruned"

    if clean_text:
        new_digest = _quote_digest(clean_text)
        if new_digest in seen_digests:
            status = "already_in_bank"
        elif new_digest in posted_digests:
            status = "already_posted"
        else:
            cleaned.append({"text": clean_text, "author": clean_author})
            status = "added"

    quotes_path.parent.mkdir(parents=True, exist_ok=True)
    quotes_path.write_text(json.dumps(cleaned, indent=2) + "\n", encoding="utf-8")
    return status, len(cleaned)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Append or clean quotes in data/quotes.json.")
    parser.add_argument("--quote", type=str, default=None, help="Quote text to append.")
    parser.add_argument("--author", type=str, default=None, help="Optional author name.")
    parser.add_argument(
        "--no-prune",
        action="store_true",
        help="Do not remove already-posted quotes from data/quotes.json.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    text = args.quote if args.quote is not None else os.getenv("NEW_QUOTE", "")
    author = args.author if args.author is not None else os.getenv("NEW_AUTHOR", "")
    prune_env = os.getenv("PRUNE_POSTED", "true").lower() in ("1", "true", "yes")
    prune_posted = False if args.no_prune else prune_env

    status, total = update_quote_bank(
        text=text,
        author=author,
        prune_posted=prune_posted,
    )
    print(f"Quote bank status: {status} (total queued quotes: {total})")
    if status == "already_posted":
        print("Notice: This quote was already posted previously, so it was not added.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
