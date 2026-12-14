"""Publish images to Instagram using the official Meta Instagram Graph API."""

from __future__ import annotations

import time
import requests

FACEBOOK_GRAPH_BASE = "https://graph.facebook.com/v21.0"
INSTAGRAM_GRAPH_BASE = "https://graph.instagram.com/v21.0"


def _graph_base(access_token: str) -> str:
    """Use graph.instagram.com for Instagram Login tokens (IG...), else graph.facebook.com."""
    return INSTAGRAM_GRAPH_BASE if access_token.startswith("IG") else FACEBOOK_GRAPH_BASE


TRANSIENT_HTTP_STATUSES = {500, 502, 503, 504}


def _raise_for_meta_error(response: requests.Response, context: str) -> None:
    """Raise a clear RuntimeError with Meta's JSON error message and token expiry hints."""
    if response.ok:
        return
    hint = ""
    try:
        body = response.json()
        err = body.get("error", {})
        code = err.get("code")
        msg = err.get("message") or str(body)
        user_msg = err.get("error_user_msg")
        detail = f"{msg} ({user_msg})" if user_msg else msg
        if code == 190:
            hint = " — IG_ACCESS_TOKEN may be expired or invalid; regenerate and update GitHub Secret."
    except Exception:
        detail = response.text[:500]
    raise RuntimeError(f"{context} (HTTP {response.status_code}): {detail}{hint}")


def _post_with_retries(
    url: str,
    data: dict[str, str],
    context: str,
    max_attempts: int = 3,
    backoff_seconds: tuple[float, ...] = (5.0, 15.0),
) -> requests.Response:
    """POST to Meta Graph API, retrying transient 5xx/network errors."""
    for attempt in range(1, max_attempts + 1):
        try:
            response = requests.post(url, data=data, timeout=30)
        except requests.RequestException as exc:
            if attempt == max_attempts:
                raise RuntimeError(f"{context} (network error): {exc}") from exc
            delay = backoff_seconds[min(attempt - 1, len(backoff_seconds) - 1)]
            print(f"{context}: network error ({exc}); retrying in {delay:.0f}s...")
            time.sleep(delay)
            continue

        if response.status_code in TRANSIENT_HTTP_STATUSES and attempt < max_attempts:
            delay = backoff_seconds[min(attempt - 1, len(backoff_seconds) - 1)]
            print(
                f"{context}: Meta returned HTTP {response.status_code}; "
                f"retrying in {delay:.0f}s (attempt {attempt}/{max_attempts})..."
            )
            time.sleep(delay)
            continue

        _raise_for_meta_error(response, context)
        return response

    raise RuntimeError(f"{context}: exhausted {max_attempts} attempts")


def _wait_for_container(
    container_id: str,
    access_token: str,
    graph_base: str,
    timeout_seconds: int = 60,
    poll_interval: float = 3.0,
) -> None:
    """Poll container status until Meta finishes fetching and processing the image."""
    deadline = time.monotonic() + timeout_seconds
    url = f"{graph_base}/{container_id}"

    while time.monotonic() < deadline:
        try:
            response = requests.get(
                url,
                params={"fields": "status_code,status", "access_token": access_token},
                timeout=15,
            )
        except requests.RequestException:
            time.sleep(poll_interval)
            continue

        if response.status_code in TRANSIENT_HTTP_STATUSES:
            time.sleep(poll_interval)
            continue

        _raise_for_meta_error(response, "Instagram container status check failed")
        data = response.json()
        status = data.get("status_code")

        if status == "FINISHED":
            return
        if status in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram media container failed: {data}")

        time.sleep(poll_interval)

    raise TimeoutError(f"Timed out waiting for Instagram container {container_id}")


def _publish_container(
    ig_user_id: str,
    access_token: str,
    payload: dict[str, str],
    wait_timeout: int = 60,
) -> str:
    """Create a media container, wait for processing, and publish it."""
    if not ig_user_id or not access_token:
        raise ValueError("IG_USER_ID and IG_ACCESS_TOKEN are required to post.")

    graph_base = _graph_base(access_token)

    create_resp = _post_with_retries(
        f"{graph_base}/{ig_user_id}/media",
        data={**payload, "access_token": access_token},
        context="Instagram media container creation failed",
    )
    creation_id = create_resp.json().get("id")
    if not creation_id:
        raise RuntimeError(f"Failed to create media container: {create_resp.text}")

    _wait_for_container(creation_id, access_token, graph_base, timeout_seconds=wait_timeout)

    publish_resp = _post_with_retries(
        f"{graph_base}/{ig_user_id}/media_publish",
        data={
            "creation_id": creation_id,
            "access_token": access_token,
        },
        context="Instagram media publish failed",
    )
    media_id = publish_resp.json().get("id")
    if not media_id:
        raise RuntimeError(f"Failed to publish media container: {publish_resp.text}")
    return str(media_id)


def publish_photo(
    ig_user_id: str,
    access_token: str,
    image_url: str,
    caption: str,
) -> str:
    """Publish a photo post to Instagram."""
    return _publish_container(
        ig_user_id=ig_user_id,
        access_token=access_token,
        payload={"image_url": image_url, "caption": caption},
        wait_timeout=60,
    )


def publish_reel(
    ig_user_id: str,
    access_token: str,
    video_url: str,
    caption: str,
    share_to_feed: bool = True,
) -> str:
    """Publish a Reel video post to Instagram."""
    return _publish_container(
        ig_user_id=ig_user_id,
        access_token=access_token,
        payload={
            "media_type": "REELS",
            "video_url": video_url,
            "caption": caption,
            "share_to_feed": "true" if share_to_feed else "false",
        },
        wait_timeout=180,
    )
