# Instagram Reel Auto-Repost Bot

Production-ready Python backend service that receives Instagram Reel links from Telegram and reposts them using the official authenticated Instagram Graph API.

---

## What this bot does

1. Telegram user sends an Instagram reel URL.
2. FastAPI webhook receives Telegram update.
3. Bot validates URL (`instagram.com/reel/...` only).
4. `yt-dlp` downloads highest-quality reel to `/tmp`.
5. Video uploads to Google Cloud Storage and becomes public.
6. Bot creates Instagram Reel media container.
7. Bot waits for container to become `FINISHED`.
8. Bot publishes reel.
9. Metadata is saved to Firestore.
10. Telegram user gets confirmation/error.

---

## Environment variables (exactly what to update)

Create a `.env` file from `.env.example`.

```bash
cp .env.example .env
```

Update all values:

- `TELEGRAM_BOT_TOKEN`
  - From BotFather.
  - Used for Telegram bot API calls.

- `TELEGRAM_WEBHOOK_SECRET`
  - Any strong random secret.
  - Used to validate Telegram webhook header `X-Telegram-Bot-Api-Secret-Token`.

- `INSTAGRAM_ACCESS_TOKEN`
  - Long-lived Meta Graph API access token.
  - Used as Bearer token in authenticated Instagram Graph API requests.

- `INSTAGRAM_IG_ID`
  - Instagram Business account ID.
  - Used in `/media` and `/media_publish` endpoints.

- `GCP_PROJECT`
  - Google Cloud project ID.
  - Used by Firestore client.

- `GCS_BUCKET`
  - Bucket name where reels are uploaded.
  - Used by Cloud Storage uploader.

---

## Phase-by-phase process (Phase 0 to Final)

## Phase 0 — Accounts and prerequisites

Complete this before writing/deploying anything:

- Telegram account + create bot in BotFather.
- Meta developer account.
- Instagram Business (or Creator) account linked to Facebook Page.
- Google Cloud project with billing enabled.

---

## Phase 1 — Instagram Graph API setup (authenticated and production-safe)

1. Create a Meta app in developers.facebook.com.
2. Add Instagram Graph API product.
3. Ensure these permissions are available for your app:
   - `instagram_content_publish`
   - `instagram_basic`
   - `pages_show_list`
4. Link Instagram Business account to Facebook Page.
5. Generate access token and exchange for long-lived token.
6. Fetch and confirm `INSTAGRAM_IG_ID`.
7. Move app toward production mode with required review/roles.

> Important: only use official Graph API publishing flow. Do not use unofficial posting APIs.

---

## Phase 2 — Google Cloud setup

1. Enable APIs:
   - Cloud Firestore API
   - Cloud Storage API
2. Create Firestore database (Native mode).
3. Create GCS bucket.
4. Grant runtime service account access:
   - Storage Object Admin (or least-privilege equivalent)
   - Firestore User (or least-privilege equivalent)
5. If using Cloud Run, bind service account to Cloud Run service.

---

## Phase 3 — Telegram webhook setup

1. Deploy app to a public HTTPS URL (Cloud Run URL is fine).
2. Set Telegram webhook to:
   - `https://<your-domain>/webhook/telegram`
3. Set webhook secret token to same value as `TELEGRAM_WEBHOOK_SECRET`.
4. Verify Telegram webhook is healthy.

---

## Phase 4 — Repository and GitHub

After pushing to GitHub:

1. Keep source in GitHub repository.
2. Add CI checks (optional but recommended):
   - syntax/compile checks
   - linting
3. Store secrets in deployment platform secret manager (not hardcoded in repo).
4. Do **not** commit `.env`.

---

## Phase 5 — Deploy to Cloud Run

From project root (`insta-repost-bot/`):

```bash
gcloud run deploy insta-repost-bot \
  --source . \
  --region <region> \
  --platform managed \
  --allow-unauthenticated \
  --set-env-vars TELEGRAM_BOT_TOKEN=...,TELEGRAM_WEBHOOK_SECRET=...,INSTAGRAM_ACCESS_TOKEN=...,INSTAGRAM_IG_ID=...,GCP_PROJECT=...,GCS_BUCKET=...
```

Then:

1. Copy Cloud Run URL.
2. Configure Telegram webhook to `https://<cloud-run-url>/webhook/telegram`.
3. Test with one reel link.

---

## Phase 6 — End-to-end validation

Perform this in order:

1. Check health:

```bash
curl https://<your-domain>/health
```

2. Send reel URL in Telegram chat to bot.
3. Confirm bot sends “Processing…”.
4. Confirm reel file appears in GCS.
5. Confirm post appears on Instagram.
6. Confirm Firestore document saved in `reel_posts`.
7. Confirm success message in Telegram.

---

## Final Phase — Production operations

To keep it running smoothly and avoid breakage:

- Rotate and refresh Instagram tokens before expiry.
- Monitor Cloud Run logs for API failures/timeouts.
- Monitor Firestore `status` values for failure trends.
- Add alerting for repeated `publish_failed` and `download_failed`.
- Keep dependency versions updated regularly.
- Use posting frequency limits and content variation to reduce account risk.
- Ensure repost rights/compliance for all content.

---

## Local run (optional)

```bash
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8080
```

Health check:

```bash
curl http://localhost:8080/health
```

---

## Docker run (optional)

```bash
docker build -t insta-repost-bot .
docker run --rm -p 8080:8080 --env-file .env insta-repost-bot
```

---

## Firestore metadata schema

Collection: `reel_posts`

Fields:

- `original_url`
- `cloud_url`
- `posted_id`
- `timestamp`
- `status`

Status values:

- `success`
- `download_failed`
- `publish_failed`
- `failed`
