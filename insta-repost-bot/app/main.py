import logging
import os

from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException, Request

from .telegram_handler import build_services, process_update

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

REQUIRED_ENV_VARS = [
    "TELEGRAM_BOT_TOKEN",
    "INSTAGRAM_ACCESS_TOKEN",
    "INSTAGRAM_IG_ID",
    "GCP_PROJECT",
    "GCS_BUCKET",
]


def _validate_env() -> None:
    missing = [key for key in REQUIRED_ENV_VARS if not os.getenv(key)]
    if missing:
        raise RuntimeError(f"Missing required environment variables: {', '.join(missing)}")


_validate_env()
services = build_services()
app = FastAPI(title="Instagram Reel Auto-Repost Bot", version="1.1.0")


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.post("/webhook/telegram")
async def telegram_webhook(
    request: Request,
    x_telegram_bot_api_secret_token: str | None = Header(default=None),
) -> dict:
    expected_secret = os.getenv("TELEGRAM_WEBHOOK_SECRET")
    if expected_secret and x_telegram_bot_api_secret_token != expected_secret:
        raise HTTPException(status_code=401, detail="Invalid Telegram webhook secret")

    try:
        payload = await request.json()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"Invalid JSON payload: {exc}") from exc

    await process_update(payload, services)
    return {"status": "received"}
