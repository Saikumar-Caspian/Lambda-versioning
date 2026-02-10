import asyncio
import os
import uuid
from pathlib import Path

from google.cloud import storage


class GCSStorageService:
    def __init__(self, bucket_name: str) -> None:
        self.client = storage.Client()
        self.bucket = self.client.bucket(bucket_name)

    async def upload_public(self, file_path: str) -> str:
        return await asyncio.to_thread(self._upload_public_sync, file_path)

    def _upload_public_sync(self, file_path: str) -> str:
        ext = Path(file_path).suffix or ".mp4"
        blob_name = f"reels/{uuid.uuid4()}{ext}"
        blob = self.bucket.blob(blob_name)

        blob.upload_from_filename(file_path, content_type="video/mp4")
        blob.make_public()

        return blob.public_url


async def cleanup_file(file_path: str) -> None:
    if file_path and os.path.exists(file_path):
        await asyncio.to_thread(os.remove, file_path)
