"""CLI entry point for generating a quote image and posting it to Instagram."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import os
from pathlib import Path
import sys

from src.config import HISTORY_FILE, OUTPUT_DIR, QUOTES_BANK_FILE, Settings
from src.generator import generate_quote_image, pick_palette
from src.instagram import publish_photo, publish_reel
from src.quotes import (
    Quote,
    format_caption,
    load_history,
    pick_cta,
    pick_hashtags,
    pick_next_quote,
    prune_posted_quotes,
    save_history,
)
from src.schedule_gate import compute_next_reel_at
from src.uploader import delete_cloudinary_media, upload_image_media, upload_video_media
from src.video import create_reel_video, pick_music_track


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate a textured quote card and post it to Instagram."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Generate image and caption locally without uploading or posting.",
    )
    parser.add_argument(
        "--palette",
        type=str,
        default=None,
        help='Force a specific palette name (e.g., "Blue bg - White text", "Black bg - Red text").',
    )
    parser.add_argument(
        "--quote",
        type=str,
        default=None,
        help="Override quote text instead of fetching from ZenQuotes.",
    )
    parser.add_argument(
        "--author",
        type=str,
        default="",
        help="Author attribution when --quote is provided (optional).",
    )
    parser.add_argument(
        "--signature",
        type=str,
        default=None,
        help="Bottom-right signature (default: -ff).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Custom output file path (default: output/quote_<timestamp>.jpg).",
    )
    parser.add_argument(
        "--mode",
        choices=("photo", "reel"),
        default=None,
        help="Post format: photo (default) or reel.",
    )
    parser.add_argument(
        "--music",
        type=str,
        default=None,
        help="Specific track filename from assets/music/ (or 'none' for silent).",
    )
    parser.add_argument(
        "--scheduled",
        action="store_true",
        help="Mark this run as triggered by the automatic schedule (updates next_reel_at).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    settings = Settings.from_env()
    dry_run = args.dry_run or settings.dry_run
    mode = (args.mode or os.getenv("POST_MODE", "photo")).lower()
    is_scheduled = args.scheduled or os.getenv("SCHEDULED_RUN", "false").lower() in (
        "1",
        "true",
        "yes",
    )
    signature = args.signature if args.signature is not None else settings.signature
    custom_quote = (args.quote if args.quote is not None else os.getenv("CUSTOM_QUOTE", "")).strip()
    custom_author = (
        args.author
        if args.quote is not None
        else os.getenv("CUSTOM_AUTHOR", "").strip()
    )
    custom_palette = (
        args.palette if args.palette is not None else os.getenv("CUSTOM_PALETTE", "").strip()
    ) or None
    custom_music = (
        args.music if args.music is not None else os.getenv("CUSTOM_MUSIC", "").strip()
    ) or None

    history = load_history(HISTORY_FILE)
    quote = (
        Quote(text=custom_quote, author=custom_author)
        if custom_quote
        else pick_next_quote(HISTORY_FILE)
    )
    palette = pick_palette(
        palette_name=custom_palette,
        last_palette=history.get("last_palette"),
    )

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    image_path = args.output or (OUTPUT_DIR / f"quote_{timestamp}.jpg")

    generate_quote_image(
        quote_text=quote.text,
        output_path=image_path,
        palette=palette,
        signature=signature,
        width=settings.image_width,
        height=settings.image_height,
        font_path=settings.font_path,
    )
    cta = pick_cta(history.get("recent_ctas"))
    hashtags = pick_hashtags(history.get("last_hashtags"))
    caption = format_caption(quote, cta=cta, hashtags=hashtags)

    print(f"Mode: {mode}")
    print(f"Generated image: {image_path}")
    print(f"Palette: {palette.name}")
    print(f"Signature: {signature}")

    video_path: Path | None = None
    music_name: str | None = None
    if mode == "reel":
        music_path = pick_music_track(
            recent_music=history.get("recent_music"),
            music_name=custom_music,
        )
        music_name = music_path.name if music_path else None
        video_path = image_path.with_suffix(".mp4")
        create_reel_video(
            image_path=image_path,
            output_path=video_path,
            duration_seconds=6.0,
            music_path=music_path,
        )
        print(f"Generated Reel video: {video_path}")
        print(f"Music track: {music_name or 'none (silent)'}")

    print(f"Caption:\n{caption}\n")

    if dry_run:
        print("Dry run enabled — skipping upload and Instagram publish.")
        return 0

    if mode == "reel":
        assert video_path is not None
        uploaded = upload_video_media(video_path, settings)
        print(f"Uploaded public video URL: {uploaded.url}")
    else:
        uploaded = upload_image_media(image_path, settings)
        print(f"Uploaded public image URL: {uploaded.url}")

    try:
        if mode == "reel":
            media_id = publish_reel(
                ig_user_id=settings.ig_user_id,
                access_token=settings.ig_access_token,
                video_url=uploaded.url,
                caption=caption,
            )
        else:
            media_id = publish_photo(
                ig_user_id=settings.ig_user_id,
                access_token=settings.ig_access_token,
                image_url=uploaded.url,
                caption=caption,
            )
        print(f"Published to Instagram! Media ID: {media_id}")
    finally:
        try:
            if delete_cloudinary_media(uploaded, settings):
                print(f"Cleaned up temporary Cloudinary asset: {uploaded.cloudinary_public_id}")
        except Exception as exc:
            print(f"Warning: temporary Cloudinary cleanup failed: {exc}")

    next_reel_at = compute_next_reel_at() if (mode == "reel" and is_scheduled) else None
    save_history(
        quote=quote,
        palette_name=palette.name,
        history_path=HISTORY_FILE,
        cta=cta,
        hashtags=hashtags,
        music_name=music_name,
        next_reel_at=next_reel_at,
    )
    removed_from_bank = prune_posted_quotes(QUOTES_BANK_FILE, HISTORY_FILE)
    if next_reel_at:
        print(f"Next scheduled Reel eligible after: {next_reel_at}")
    if removed_from_bank:
        print(f"Pruned {removed_from_bank} posted quote(s) from {QUOTES_BANK_FILE}")
    print(f"Updated history: {HISTORY_FILE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
