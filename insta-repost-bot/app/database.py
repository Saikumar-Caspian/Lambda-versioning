import asyncio
from datetime import datetime, timezone
from typing import Dict, Optional

from google.cloud import firestore


class FirestoreService:
    def __init__(self, project_id: str, collection_name: str = "reel_posts") -> None:
        self.client = firestore.Client(project=project_id)
        self.collection = self.client.collection(collection_name)

    async def save_metadata(
        self,
        original_url: str,
        cloud_url: str,
        posted_id: Optional[str],
        status: str,
    ) -> None:
        payload: Dict[str, object] = {
            "original_url": original_url,
            "cloud_url": cloud_url,
            "posted_id": posted_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": status,
        }
        await asyncio.to_thread(self.collection.add, payload)
