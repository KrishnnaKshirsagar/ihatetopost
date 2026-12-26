"""Configuration and defaults for the quote-to-Instagram pipeline."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT_DIR / "assets"
FONTS_DIR = ASSETS_DIR / "fonts"
DATA_DIR = ROOT_DIR / "data"
OUTPUT_DIR = ROOT_DIR / "output"
HISTORY_FILE = DATA_DIR / "posted_quotes.json"
QUOTES_BANK_FILE = DATA_DIR / "quotes.json"

DEFAULT_FONT_PATH = FONTS_DIR / "ShortStack-Regular.ttf"


@dataclass(frozen=True)
class Palette:
    """Color and texture configuration for a quote card."""

    name: str
    bg_rgb: tuple[int, int, int]
    text_rgb: tuple[int, int, int]
    grain_strength: float = 10.0


# Rich, bold textured cardstock palettes matching the reference blue & black samples.
PALETTES: tuple[Palette, ...] = (
    Palette(
        name="Blue bg - White text",
        bg_rgb=(17, 65, 142),       # Deep royal blue
        text_rgb=(244, 246, 250),   # Crisp off-white
        grain_strength=9.0,
    ),
    Palette(
        name="Black bg - Red text",
        bg_rgb=(30, 30, 30),        # Matte black
        text_rgb=(232, 24, 24),     # Vibrant red
        grain_strength=9.0,
    ),
    Palette(
        name="Dark Green bg - White text",
        bg_rgb=(39, 64, 48),        # Deep forest green
        text_rgb=(245, 239, 228),   # Soft off-white
        grain_strength=8.5,
    ),
    Palette(
        name="Brick Red bg - White text",
        bg_rgb=(184, 74, 50),       # Warm brick red / terracotta
        text_rgb=(250, 244, 235),   # Soft off-white
        grain_strength=7.5,
    ),
    Palette(
        name="Black bg - White text",
        bg_rgb=(18, 20, 24),        # Matte obsidian black
        text_rgb=(244, 244, 240),   # Crisp off-white
        grain_strength=9.0,
    ),
    Palette(
        name="Maroon bg - White text",
        bg_rgb=(98, 22, 34),        # Deep maroon / burgundy
        text_rgb=(246, 240, 232),   # Soft off-white
        grain_strength=9.0,
    ),
    Palette(
        name="Dark Teal bg - White text",
        bg_rgb=(16, 74, 86),        # Deep teal
        text_rgb=(242, 246, 248),   # Crisp off-white
        grain_strength=9.0,
    ),
    Palette(
        name="Dark Purple bg - White text",
        bg_rgb=(58, 30, 74),        # Deep purple
        text_rgb=(245, 242, 248),   # Crisp off-white
        grain_strength=9.0,
    ),
    Palette(
        name="Dark Brown bg - White text",
        bg_rgb=(46, 32, 24),        # Deep dark brown
        text_rgb=(246, 239, 228),   # Soft off-white
        grain_strength=9.0,
    ),
    Palette(
        name="Black bg - Orange text",
        bg_rgb=(28, 28, 28),        # Matte black
        text_rgb=(240, 108, 46),    # Vibrant orange
        grain_strength=9.0,
    ),
)


@dataclass(frozen=True)
class Settings:
    """Runtime settings loaded from environment variables."""

    signature: str
    image_width: int
    image_height: int
    font_path: Path
    ig_access_token: str
    ig_user_id: str
    imgbb_api_key: str
    cloudinary_cloud_name: str
    cloudinary_api_key: str
    cloudinary_api_secret: str
    dry_run: bool

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            signature=os.getenv("QUOTE_SIGNATURE", "-ff"),
            image_width=int(os.getenv("IMAGE_WIDTH", "1080")),
            image_height=int(os.getenv("IMAGE_HEIGHT", "1350")),
            font_path=Path(os.getenv("FONT_PATH", str(DEFAULT_FONT_PATH))),
            ig_access_token=os.getenv("IG_ACCESS_TOKEN", "").strip(),
            ig_user_id=os.getenv("IG_USER_ID", "").strip(),
            imgbb_api_key=os.getenv("IMGBB_API_KEY", "").strip(),
            cloudinary_cloud_name=os.getenv("CLOUDINARY_CLOUD_NAME", "").strip(),
            cloudinary_api_key=os.getenv("CLOUDINARY_API_KEY", "").strip(),
            cloudinary_api_secret=os.getenv("CLOUDINARY_API_SECRET", "").strip(),
            dry_run=os.getenv("DRY_RUN", "false").lower() in ("1", "true", "yes"),
        )
