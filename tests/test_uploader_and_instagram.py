"""Tests for Cloudinary cleanup and Meta error formatting."""

from __future__ import annotations

from unittest.mock import MagicMock, patch
import pytest

from src.config import Settings
from src.instagram import _raise_for_meta_error
from src.uploader import UploadedMedia, delete_cloudinary_media


def _test_settings() -> Settings:
    return Settings(
        signature="-ff",
        image_width=1080,
        image_height=1920,
        font_path=Settings.from_env().font_path,
        ig_access_token="EAAtest",
        ig_user_id="123",
        imgbb_api_key="",
        cloudinary_cloud_name="demo",
        cloudinary_api_key="key123",
        cloudinary_api_secret="secret123",
        dry_run=False,
    )


def test_delete_cloudinary_media_calls_destroy() -> None:
    media = UploadedMedia(
        url="https://res.cloudinary.com/demo/video/upload/quote_posts/abc.mp4",
        cloudinary_public_id="quote_posts/abc",
        resource_type="video",
    )
    mock_resp = MagicMock(ok=True)
    mock_resp.json.return_value = {"result": "ok"}

    with patch("src.uploader.requests.post", return_value=mock_resp) as mock_post:
        deleted = delete_cloudinary_media(media, _test_settings())

    assert deleted is True
    mock_post.assert_called_once()
    call_url = mock_post.call_args.args[0]
    assert call_url == "https://api.cloudinary.com/v1_1/demo/video/destroy"
    assert mock_post.call_args.kwargs["data"]["public_id"] == "quote_posts/abc"


def test_raise_for_meta_error_includes_token_hint() -> None:
    resp = MagicMock(ok=False, status_code=400)
    resp.json.return_value = {
        "error": {
            "code": 190,
            "message": "Error validating access token: Session has expired.",
        }
    }

    with pytest.raises(RuntimeError, match="IG_ACCESS_TOKEN may be expired"):
        _raise_for_meta_error(resp, "Instagram media container creation failed")
