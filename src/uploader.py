"""Upload generated quote media to a public URL and clean up temporary assets."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
from pathlib import Path
import time
import requests

from src.config import Settings

IMGBB_UPLOAD_URL = "https://api.imgbb.com/1/upload"


@dataclass(frozen=True)
class UploadedMedia:
    """Public URL and optional Cloudinary metadata for cleanup after publishing."""

    url: str
    cloudinary_public_id: str | None = None
    resource_type: str = "image"


def _raise_for_http_error(response: requests.Response, context: str) -> None:
    if response.ok:
        return
    try:
        detail = response.json()
    except Exception:
        detail = response.text[:500]
    raise RuntimeError(f"{context} (HTTP {response.status_code}): {detail}")


def _upload_to_imgbb(image_path: Path, api_key: str, expiration_seconds: int = 600) -> str:
    """Upload image to ImgBB with short expiration and return its direct URL."""
    with image_path.open("rb") as fh:
        response = requests.post(
            IMGBB_UPLOAD_URL,
            params={"key": api_key, "expiration": expiration_seconds},
            files={"image": fh},
            timeout=30,
        )
    _raise_for_http_error(response, "ImgBB upload failed")
    data = response.json()
    if not data.get("success"):
        raise RuntimeError(f"ImgBB upload failed: {data}")
    return str(data["data"]["url"])


def _upload_to_cloudinary(
    media_path: Path,
    cloud_name: str,
    api_key: str,
    api_secret: str,
    resource_type: str = "image",
) -> UploadedMedia:
    """Upload image or video to Cloudinary using signed upload."""
    timestamp = int(time.time())
    folder = "quote_posts"
    to_sign = f"folder={folder}&timestamp={timestamp}{api_secret}"
    signature = hashlib.sha1(to_sign.encode("utf-8")).hexdigest()

    url = f"https://api.cloudinary.com/v1_1/{cloud_name}/{resource_type}/upload"
    with media_path.open("rb") as fh:
        response = requests.post(
            url,
            data={
                "api_key": api_key,
                "timestamp": timestamp,
                "folder": folder,
                "signature": signature,
            },
            files={"file": fh},
            timeout=60,
        )
    _raise_for_http_error(response, "Cloudinary upload failed")
    data = response.json()
    if "secure_url" not in data:
        raise RuntimeError(f"Cloudinary upload failed: {data}")
    return UploadedMedia(
        url=str(data["secure_url"]),
        cloudinary_public_id=data.get("public_id"),
        resource_type=resource_type,
    )


def delete_cloudinary_media(media: UploadedMedia, settings: Settings) -> bool:
    """Delete a temporary asset from Cloudinary; returns True if deleted."""
    if not media.cloudinary_public_id:
        return False
    if not (
        settings.cloudinary_cloud_name
        and settings.cloudinary_api_key
        and settings.cloudinary_api_secret
    ):
        return False

    timestamp = int(time.time())
    to_sign = (
        f"public_id={media.cloudinary_public_id}&timestamp={timestamp}"
        f"{settings.cloudinary_api_secret}"
    )
    signature = hashlib.sha1(to_sign.encode("utf-8")).hexdigest()

    url = (
        f"https://api.cloudinary.com/v1_1/{settings.cloudinary_cloud_name}/"
        f"{media.resource_type}/destroy"
    )
    response = requests.post(
        url,
        data={
            "public_id": media.cloudinary_public_id,
            "api_key": settings.cloudinary_api_key,
            "timestamp": timestamp,
            "signature": signature,
        },
        timeout=30,
    )
    _raise_for_http_error(response, "Cloudinary cleanup failed")
    return response.json().get("result") == "ok"


def upload_image_media(image_path: Path, settings: Settings) -> UploadedMedia:
    """Upload image to the configured host (ImgBB or Cloudinary)."""
    if settings.imgbb_api_key:
        url = _upload_to_imgbb(image_path, settings.imgbb_api_key)
        return UploadedMedia(url=url)

    if (
        settings.cloudinary_cloud_name
        and settings.cloudinary_api_key
        and settings.cloudinary_api_secret
    ):
        return _upload_to_cloudinary(
            media_path=image_path,
            cloud_name=settings.cloudinary_cloud_name,
            api_key=settings.cloudinary_api_key,
            api_secret=settings.cloudinary_api_secret,
            resource_type="image",
        )

    raise RuntimeError(
        "No image host configured. Set IMGBB_API_KEY or "
        "CLOUDINARY_CLOUD_NAME + CLOUDINARY_API_KEY + CLOUDINARY_API_SECRET."
    )


def upload_video_media(video_path: Path, settings: Settings) -> UploadedMedia:
    """Upload MP4 Reel video to Cloudinary."""
    if (
        settings.cloudinary_cloud_name
        and settings.cloudinary_api_key
        and settings.cloudinary_api_secret
    ):
        return _upload_to_cloudinary(
            media_path=video_path,
            cloud_name=settings.cloudinary_cloud_name,
            api_key=settings.cloudinary_api_key,
            api_secret=settings.cloudinary_api_secret,
            resource_type="video",
        )

    raise RuntimeError(
        "Cloudinary is required for Reel video uploads. Set "
        "CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY, and CLOUDINARY_API_SECRET."
    )


def upload_image(image_path: Path, settings: Settings) -> str:
    """Upload image and return its public HTTPS URL."""
    return upload_image_media(image_path, settings).url


def upload_video(video_path: Path, settings: Settings) -> str:
    """Upload MP4 Reel video and return its public HTTPS URL."""
    return upload_video_media(video_path, settings).url
