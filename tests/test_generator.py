"""Tests for quote card image generation."""

from __future__ import annotations

from pathlib import Path
from PIL import Image
import pytest

from src.config import PALETTES
from src.generator import generate_quote_image, pick_palette


def test_pick_palette_cycles_in_order_and_wraps() -> None:
    assert pick_palette(last_palette=None) == PALETTES[0]
    assert pick_palette(last_palette="Removed palette name") == PALETTES[0]

    for idx, palette in enumerate(PALETTES):
        expected = PALETTES[(idx + 1) % len(PALETTES)]
        assert pick_palette(last_palette=palette.name) == expected


def test_brick_red_palette_removed() -> None:
    assert all(p.name != "Brick Red bg - White text" for p in PALETTES)
    with pytest.raises(ValueError, match="Unknown palette"):
        pick_palette(palette_name="Brick Red bg - White text")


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
        # Bottom 15% and lower-right Share button area should stay clear of ink.
        bottom_strip = img.crop((0, 1650, 1080, 1920))
        right_rail = img.crop((890, 1400, 1080, 1920))
        tr, tg, tb = palette.text_rgb
        for region in (bottom_strip, right_rail):
            pixels = list(region.getdata())
            ink_pixels = sum(
                1 for r, g, b in pixels if abs(r - tr) + abs(g - tg) + abs(b - tb) < 120
            )
            assert ink_pixels == 0
