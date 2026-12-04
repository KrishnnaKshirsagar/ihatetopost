"""Quote fetching, deduplication, and caption formatting."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import random
import requests

from src.config import HISTORY_FILE, QUOTES_BANK_FILE

ZENQUOTES_BATCH_URL = "https://zenquotes.io/api/quotes"
DUMMYJSON_QUOTES_URL = "https://dummyjson.com/quotes/random/15"
STOIC_QUOTE_URL = "https://stoic.tekloon.net/stoic-quote"
MAX_QUOTE_CHARS = 240
MIN_QUOTE_CHARS = 20
MAX_POSTED_HISTORY = 500

FALLBACK_QUOTES: list[tuple[str, str]] = [
    (
        "The quieter you become, the more you are able to hear.",
        "Rumi",
    ),
    (
        "Do not wait for the storms of life to pass. Learn to dance in the rain.",
        "Vivian Greene",
    ),
    (
        "You do not have to be great to start, but you have to start to be great.",
        "Zig Ziglar",
    ),
    (
        "In the middle of difficulty lies opportunity.",
        "Albert Einstein",
    ),
]


@dataclass(frozen=True)
class Quote:
    """A single quote and its attribution."""

    text: str
    author: str

    @property
    def digest(self) -> str:
        normalized = " ".join(self.text.lower().split())
        return hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:16]


def load_history(history_path: Path = HISTORY_FILE) -> dict:
    """Load posted quote digests and recent selections from JSON."""
    if not history_path.exists():
        return {
            "posted": [],
            "last_palette": None,
            "recent_palettes": [],
            "recent_ctas": [],
            "last_hashtags": [],
            "recent_music": [],
            "next_reel_at": None,
        }
    with history_path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    recent = list(data.get("recent_palettes", []))
    last_palette = data.get("last_palette")
    if not recent and last_palette:
        recent = [last_palette]
    return {
        "posted": list(data.get("posted", [])),
        "last_palette": last_palette,
        "recent_palettes": recent,
        "recent_ctas": list(data.get("recent_ctas", [])),
        "last_hashtags": list(data.get("last_hashtags", [])),
        "recent_music": list(data.get("recent_music", [])),
        "next_reel_at": data.get("next_reel_at"),
    }


def save_history(
    quote: Quote,
    palette_name: str,
    history_path: Path = HISTORY_FILE,
    cta: str | None = None,
    hashtags: list[str] | None = None,
    music_name: str | None = None,
    next_reel_at: str | None = None,
) -> None:
    """Record posted quote digest, palette, CTA, hashtags, music track, and next Reel window."""
    history = load_history(history_path)
    if quote.digest not in history["posted"]:
        history["posted"].append(quote.digest)
    history["posted"] = history["posted"][-MAX_POSTED_HISTORY:]

    recent_palettes = list(history.get("recent_palettes", []))
    recent_palettes.append(palette_name)
    history["recent_palettes"] = recent_palettes[-4:]
    history["last_palette"] = palette_name

    if cta:
        recent_ctas = list(history.get("recent_ctas", []))
        recent_ctas.append(cta)
        history["recent_ctas"] = recent_ctas[-5:]

    if hashtags is not None:
        history["last_hashtags"] = list(hashtags)

    if music_name:
        recent_music = list(history.get("recent_music", []))
        recent_music.append(music_name)
        history["recent_music"] = recent_music[-3:]

    if next_reel_at is not None:
        history["next_reel_at"] = next_reel_at

    history_path.parent.mkdir(parents=True, exist_ok=True)
    with history_path.open("w", encoding="utf-8") as fh:
        json.dump(history, fh, indent=2)
        fh.write("\n")


def prune_posted_quotes(
    quotes_path: Path = QUOTES_BANK_FILE,
    history_path: Path = HISTORY_FILE,
) -> int:
    """Remove already-posted quotes from data/quotes.json; return number removed."""
    if not quotes_path.exists():
        return 0
    raw_items = json.loads(quotes_path.read_text(encoding="utf-8"))
    seen = set(load_history(history_path)["posted"])

    remaining: list[dict[str, str]] = []
    removed = 0
    for item in raw_items:
        text = str(item.get("text", "")).strip()
        author = str(item.get("author", "")).strip()
        if not text:
            removed += 1
            continue
        if Quote(text=text, author=author).digest in seen:
            removed += 1
            continue
        remaining.append({"text": text, "author": author})

    if removed:
        quotes_path.write_text(json.dumps(remaining, indent=2) + "\n", encoding="utf-8")
    return removed


def fetch_zenquotes(timeout: int = 15) -> list[Quote]:
    """Fetch a batch of quotes from ZenQuotes API."""
    response = requests.get(ZENQUOTES_BATCH_URL, timeout=timeout)
    response.raise_for_status()
    payload = response.json()
    quotes: list[Quote] = []
    for item in payload:
        text = str(item.get("q", "")).strip()
        author = str(item.get("a", "Unknown")).strip()
        if not text or author.lower() == "zenquotes.io":
            continue
        if MIN_QUOTE_CHARS <= len(text) <= MAX_QUOTE_CHARS:
            quotes.append(Quote(text=text, author=author))
    return quotes


def fetch_dummyjson_quotes(timeout: int = 15) -> list[Quote]:
    """Fetch random quotes from DummyJSON Quotes API."""
    response = requests.get(DUMMYJSON_QUOTES_URL, timeout=timeout)
    response.raise_for_status()
    payload = response.json()
    quotes: list[Quote] = []
    for item in payload:
        text = str(item.get("quote", "")).strip()
        author = str(item.get("author", "Unknown")).strip()
        if text and MIN_QUOTE_CHARS <= len(text) <= MAX_QUOTE_CHARS:
            quotes.append(Quote(text=text, author=author))
    return quotes


def fetch_stoic_quote(timeout: int = 15) -> list[Quote]:
    """Fetch a quote from the Stoic Quotes API."""
    response = requests.get(STOIC_QUOTE_URL, timeout=timeout)
    response.raise_for_status()
    data = response.json().get("data", {})
    text = str(data.get("quote", "")).strip()
    author = str(data.get("author", "Unknown")).strip()
    if text and MIN_QUOTE_CHARS <= len(text) <= MAX_QUOTE_CHARS:
        return [Quote(text=text, author=author)]
    return []


def fetch_online_quotes() -> list[Quote]:
    """Fetch quotes across multiple free online quote APIs."""
    quotes: list[Quote] = []
    for fetcher in (fetch_zenquotes, fetch_dummyjson_quotes, fetch_stoic_quote):
        try:
            quotes.extend(fetcher())
        except Exception:
            continue
    return quotes


def load_curated_quotes(quotes_path: Path = QUOTES_BANK_FILE) -> list[Quote]:
    """Load curated quotes from data/quotes.json if present."""
    if not quotes_path.exists():
        return []
    with quotes_path.open("r", encoding="utf-8") as fh:
        items = json.load(fh)
    quotes: list[Quote] = []
    for item in items:
        text = str(item.get("text", "")).strip()
        author = str(item.get("author", "")).strip()
        if text:
            quotes.append(Quote(text=text, author=author))
    return quotes


def pick_next_quote(
    history_path: Path = HISTORY_FILE,
    quotes_path: Path = QUOTES_BANK_FILE,
) -> Quote:
    """First check data/quotes.json for an unposted quote; otherwise fetch online."""
    history = load_history(history_path)
    seen = set(history["posted"])

    unseen_curated = [q for q in load_curated_quotes(quotes_path) if q.digest not in seen]
    if unseen_curated:
        return unseen_curated[0]

    api_candidates = fetch_online_quotes()
    unseen_api = [q for q in api_candidates if q.digest not in seen]
    if unseen_api:
        return random.choice(unseen_api)

    fallback = [Quote(text=t, author=a) for t, a in FALLBACK_QUOTES]
    unseen_fallback = [q for q in fallback if q.digest not in seen]
    if unseen_fallback:
        return random.choice(unseen_fallback)

    return random.choice(api_candidates or load_curated_quotes(quotes_path) or fallback)


CAPTION_CTAS: tuple[str, ...] = (
    "Save this for later.",
    "Read that again.",
    "A gentle reminder for today.",
    "Share this with someone who needs it.",
    "Double tap if this resonated.",
    "Keep this close today.",
    "Let this sink in.",
    "Send this to a friend.",
)

BRAND_HASHTAG = "#fabledframe"

HASHTAG_POOL: tuple[str, ...] = (
    "#quotes",
    "#dailyquotes",
    "#mindset",
    "#wisdom",
    "#reflection",
    "#dailyreminders",
    "#wordsofwisdom",
    "#thoughtoftheday",
    "#calm",
    "#quietthoughts",
    "#selfgrowth",
    "#quotesdaily",
    "#peaceofmind",
    "#mindfulness",
    "#lifequotes",
    "#healing",
    "#positivevibes",
    "#perspective",
    "#quotestoliveby",
    "#innerpeace",
    "#goodenergy",
    "#selfcare",
    "#deepthoughts",
    "#wordstoliveby",
    "#slowliving",
    "#clarity",
    "#growthmindset",
    "#kindness",
    "#mentalpeace",
    "#positivethinking",
)


def pick_cta(recent_ctas: list[str] | None = None) -> str:
    """Select a CTA not used in recent_ctas."""
    excluded = set(recent_ctas or [])
    choices = [c for c in CAPTION_CTAS if c not in excluded]
    if not choices and recent_ctas:
        choices = [c for c in CAPTION_CTAS if c != recent_ctas[-1]]
    return random.choice(choices or list(CAPTION_CTAS))


def pick_hashtags(last_hashtags: list[str] | None = None, count: int = 4) -> list[str]:
    """Select unique hashtags avoiding all tags used in the previous post."""
    excluded = set(last_hashtags or [])
    candidates = [tag for tag in HASHTAG_POOL if tag not in excluded]
    if len(candidates) < count:
        candidates = list(HASHTAG_POOL)
    return [BRAND_HASHTAG, *random.sample(candidates, k=count)]


def format_caption(
    quote: Quote,
    cta: str | None = None,
    hashtags: list[str] | None = None,
) -> str:
    """Build an Instagram caption with a non-repeating CTA and unique hashtags."""
    author = quote.author.strip()
    chosen_cta = cta or pick_cta()
    chosen_tags = " ".join(hashtags if hashtags is not None else pick_hashtags())
    if author and author.lower() != "unknown":
        return f'"{quote.text}"\n— {author}\n\n{chosen_cta}\n\n{chosen_tags}'
    return f'"{quote.text}"\n\n{chosen_cta}\n\n{chosen_tags}'
