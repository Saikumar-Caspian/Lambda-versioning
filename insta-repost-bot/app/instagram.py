import asyncio
import time
from typing import Any, Dict, Optional

import requests


class InstagramPublishError(Exception):
    pass


class InstagramPublisher:
    BASE_URL = "https://graph.facebook.com/v20.0"

    def __init__(self, access_token: str, ig_user_id: str) -> None:
        self.access_token = access_token
        self.ig_user_id = ig_user_id

    @property
    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.access_token}",
        }

    @staticmethod
    def _json_or_raise(response: requests.Response) -> Dict[str, Any]:
        try:
            payload = response.json()
        except Exception as exc:  # noqa: BLE001
            raise InstagramPublishError(
                f"Instagram API returned non-JSON response: status={response.status_code}"
            ) from exc
        if not isinstance(payload, dict):
            raise InstagramPublishError(f"Unexpected Instagram API response format: {payload}")
        return payload

    async def publish_reel(self, video_url: str, caption: Optional[str] = None) -> str:
        creation_id = await asyncio.to_thread(self._create_media_container, video_url, caption)
        await asyncio.to_thread(self._wait_until_container_ready, creation_id)
        media_id = await asyncio.to_thread(self._publish_media, creation_id)
        return media_id

    def _create_media_container(self, video_url: str, caption: Optional[str]) -> str:
        endpoint = f"{self.BASE_URL}/{self.ig_user_id}/media"
        payload: Dict[str, Any] = {
            "media_type": "REELS",
            "video_url": video_url,
        }
        if caption:
            payload["caption"] = caption

        response = requests.post(endpoint, data=payload, headers=self._headers, timeout=60)
        data = self._json_or_raise(response)
        if not response.ok or "id" not in data:
            raise InstagramPublishError(f"Media container creation failed: {data}")

        return str(data["id"])

    def _wait_until_container_ready(self, creation_id: str, max_checks: int = 20, delay_s: int = 3) -> None:
        endpoint = f"{self.BASE_URL}/{creation_id}"
        params = {"fields": "status_code,status"}

        for _ in range(max_checks):
            response = requests.get(endpoint, params=params, headers=self._headers, timeout=30)
            data = self._json_or_raise(response)
            if not response.ok:
                raise InstagramPublishError(f"Container status check failed: {data}")

            status_code = str(data.get("status_code", "")).upper()
            status = str(data.get("status", "")).upper()

            if status_code == "FINISHED" or status == "FINISHED":
                return

            if status_code in {"ERROR", "EXPIRED"} or status in {"ERROR", "EXPIRED"}:
                raise InstagramPublishError(f"Container processing failed: {data}")

            time.sleep(delay_s)

        raise InstagramPublishError("Timed out waiting for Instagram media container to be ready")

    def _publish_media(self, creation_id: str) -> str:
        endpoint = f"{self.BASE_URL}/{self.ig_user_id}/media_publish"
        payload = {
            "creation_id": creation_id,
        }

        response = requests.post(endpoint, data=payload, headers=self._headers, timeout=60)
        data = self._json_or_raise(response)
        if not response.ok or "id" not in data:
            raise InstagramPublishError(f"Media publish failed: {data}")

        return str(data["id"])
