import asyncio
import os
import uuid
from pathlib import Path
from typing import Optional

import yt_dlp


class DownloadError(Exception):
    pass


class ReelDownloader:
    def __init__(self, tmp_dir: str = "/tmp", max_retries: int = 2) -> None:
        self.tmp_dir = Path(tmp_dir)
        self.tmp_dir.mkdir(parents=True, exist_ok=True)
        self.max_retries = max_retries

    async def download_reel(self, url: str) -> str:
        last_error: Optional[Exception] = None

        for attempt in range(self.max_retries + 1):
            output_template = str(self.tmp_dir / f"reel_{uuid.uuid4()}_%(id)s.%(ext)s")
            try:
                return await asyncio.to_thread(self._download, url, output_template)
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                if attempt >= self.max_retries:
                    break

        raise DownloadError(f"Failed to download reel after retries: {last_error}")

    @staticmethod
    def _download(url: str, output_template: str) -> str:
        ydl_opts = {
            "format": "bestvideo+bestaudio/best",
            "outtmpl": output_template,
            "merge_output_format": "mp4",
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
            "restrictfilenames": True,
        }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            filename = ydl.prepare_filename(info)

        if not filename.endswith(".mp4"):
            base = os.path.splitext(filename)[0]
            mp4_candidate = f"{base}.mp4"
            if os.path.exists(mp4_candidate):
                filename = mp4_candidate

        if not os.path.exists(filename):
            raise FileNotFoundError(f"Downloaded file not found: {filename}")

        return filename
