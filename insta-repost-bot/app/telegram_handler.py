import logging
import os
import re
from dataclasses import dataclass
from typing import Optional

from telegram import Bot, Update

from .database import FirestoreService
from .downloader import DownloadError, ReelDownloader
from .instagram import InstagramPublishError, InstagramPublisher
from .storage import GCSStorageService, cleanup_file

logger = logging.getLogger(__name__)

REEL_URL_REGEX = re.compile(
    r"https?://(?:www\.)?instagram\.com/reel/[A-Za-z0-9_-]+/?(?:\?[^\s]*)?",
    re.IGNORECASE,
)


@dataclass
class Services:
    bot: Bot
    downloader: ReelDownloader
    storage: GCSStorageService
    instagram: InstagramPublisher
    database: FirestoreService


def build_services() -> Services:
    return Services(
        bot=Bot(token=os.environ["TELEGRAM_BOT_TOKEN"]),
        downloader=ReelDownloader(tmp_dir="/tmp", max_retries=2),
        storage=GCSStorageService(bucket_name=os.environ["GCS_BUCKET"]),
        instagram=InstagramPublisher(
            access_token=os.environ["INSTAGRAM_ACCESS_TOKEN"],
            ig_user_id=os.environ["INSTAGRAM_IG_ID"],
        ),
        database=FirestoreService(project_id=os.environ["GCP_PROJECT"]),
    )


def extract_reel_url(text: str) -> Optional[str]:
    if not text:
        return None
    match = REEL_URL_REGEX.search(text)
    return match.group(0) if match else None


async def _safe_send_message(bot: Bot, chat_id: int, text: str) -> None:
    try:
        await bot.send_message(chat_id=chat_id, text=text)
    except Exception:  # noqa: BLE001
        logger.exception("Failed to send Telegram message to chat_id=%s", chat_id)


async def _safe_save_metadata(
    database: FirestoreService,
    original_url: str,
    cloud_url: str,
    posted_id: Optional[str],
    status: str,
) -> None:
    try:
        await database.save_metadata(
            original_url=original_url,
            cloud_url=cloud_url,
            posted_id=posted_id,
            status=status,
        )
    except Exception:  # noqa: BLE001
        logger.exception("Failed to persist metadata with status=%s", status)


async def process_update(update_data: dict, services: Services) -> None:
    try:
        update = Update.de_json(update_data, services.bot)
    except Exception:  # noqa: BLE001
        logger.exception("Invalid Telegram update payload")
        return

    message = update.effective_message
    if not message or not message.text:
        return

    reel_url = extract_reel_url(message.text)
    if not reel_url:
        return

    chat_id = message.chat_id
    downloaded_path = ""
    cloud_url = ""

    try:
        await _safe_send_message(
            bot=services.bot,
            chat_id=chat_id,
            text="Processing your reel repost request...",
        )

        downloaded_path = await services.downloader.download_reel(reel_url)
        cloud_url = await services.storage.upload_public(downloaded_path)
        media_id = await services.instagram.publish_reel(video_url=cloud_url)

        await _safe_save_metadata(
            database=services.database,
            original_url=reel_url,
            cloud_url=cloud_url,
            posted_id=media_id,
            status="success",
        )

        await _safe_send_message(
            bot=services.bot,
            chat_id=chat_id,
            text=f"✅ Reel reposted successfully. Instagram media ID: {media_id}",
        )
    except DownloadError as exc:
        logger.exception("Download failed for URL: %s", reel_url)
        await _safe_save_metadata(
            database=services.database,
            original_url=reel_url,
            cloud_url=cloud_url,
            posted_id=None,
            status="download_failed",
        )
        await _safe_send_message(
            bot=services.bot,
            chat_id=chat_id,
            text=f"❌ Failed to download reel after retries: {exc}",
        )
    except InstagramPublishError as exc:
        logger.exception("Instagram publish failed for URL: %s", reel_url)
        await _safe_save_metadata(
            database=services.database,
            original_url=reel_url,
            cloud_url=cloud_url,
            posted_id=None,
            status="publish_failed",
        )
        await _safe_send_message(
            bot=services.bot,
            chat_id=chat_id,
            text=f"❌ Instagram publish failed: {exc}",
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("Unexpected failure while processing update")
        await _safe_save_metadata(
            database=services.database,
            original_url=reel_url,
            cloud_url=cloud_url,
            posted_id=None,
            status="failed",
        )
        await _safe_send_message(
            bot=services.bot,
            chat_id=chat_id,
            text=f"❌ Unexpected error: {exc}",
        )
    finally:
        if downloaded_path:
            await cleanup_file(downloaded_path)
