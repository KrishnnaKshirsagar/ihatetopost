"""Tests for quote card image generation."""

from __future__ import annotations

from pathlib import Path
from PIL import Image

from src.config import PALETTES
from src.generator import generate_quote_image, pick_palette


def test_pick_palette_avoids_repeat() -> None:
    for _ in range(20):
        chosen = pick_palette(last_palette="blush_espresso")
        assert chosen.name != "blush_espresso"


def test_generate_quote_image_dimensions_and_file(tmp_path: Path) -> None:
    out_file = tmp_path / "card.jpg"
    palette = PALETTES[0]

    result = generate_quote_image(
        quote_text="Some people might try to convince you that you are a basic blue gel pen.",
        output_path=out_file,
        palette=palette,
        signature="-ff",
        width=1080,
        height=1350,
    )

    assert result == out_file
    assert out_file.exists()
    with Image.open(out_file) as img:
        assert img.size == (1080, 1350)
        assert img.mode == "RGB"


def test_generate_reel_card_long_quote_and_safe_zone(tmp_path: Path) -> None:
    out_file = tmp_path / "reel_card.jpg"
    palette = PALETTES[1]
    long_quote = " ".join(["Keep moving forward even when the path is steep."] * 10)

    result = generate_quote_image(
        quote_text=long_quote,
        output_path=out_file,
        palette=palette,
        signature="-ff",
        width=1080,
        height=1920,
    )

    assert result == out_file
    with Image.open(out_file) as img:
        assert img.size == (1080, 1920)
        # Bottom 15% and lower-right Share button area should stay clear of -ff ink.
        bottom_strip = img.crop((0, 1650, 1080, 1920))
        right_rail = img.crop((890, 1400, 1080, 1920))
        for region in (bottom_strip, right_rail):
            pixels = list(region.getdata())
            min_luma = min(0.299 * r + 0.587 * g + 0.114 * b for r, g, b in pixels)
            assert min_luma > 100
