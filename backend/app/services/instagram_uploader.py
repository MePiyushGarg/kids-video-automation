"""Instagram uploader service - uploads videos to Instagram Reels via Instagram Graph API."""
import os
import asyncio
import httpx
from pathlib import Path
from typing import Optional
from dataclasses import dataclass
import json
from app.core.config import get_settings

settings = get_settings()


@dataclass
class InstagramUploadResult:
    """Result of Instagram Reels upload."""
    media_id: str
    media_url: str
    permalink: str
    caption: str
    upload_time: str


class InstagramUploaderService:
    """Service for uploading videos to Instagram as Reels."""

    def __init__(self):
        self.settings = settings
        self._access_token = None
        self._user_id = None
        self._base_url = "https://graph.facebook.com/v19.0"

    def _get_credentials(self) -> tuple[str, str]:
        """Get Instagram access token and user ID."""
        if self._access_token and self._user_id:
            return self._access_token, self._user_id

        # Try to load from config
        config_path = self.settings.BASE_DIR / "config" / "instagram_token.json"
        if config_path.exists():
            with open(config_path) as f:
                data = json.load(f)
                self._access_token = data.get("access_token")
                self._user_id = data.get("user_id")
                return self._access_token, self._user_id

        # Try environment variables
        self._access_token = self.settings.INSTAGRAM_ACCESS_TOKEN
        self._user_id = self.settings.INSTAGRAM_USER_ID

        if not self._access_token or not self._user_id:
            raise ValueError(
                "Instagram credentials not found. Set INSTAGRAM_ACCESS_TOKEN and "
                "INSTAGRAM_USER_ID in environment or config/instagram_token.json"
            )

        return self._access_token, self._user_id

    async def upload_reel(
        self,
        video_path: Path,
        caption: str,
        thumbnail_path: Optional[Path] = None,
        share_to_feed: bool = True,
        collaborators: Optional[list[str]] = None,
    ) -> InstagramUploadResult:
        """
        Upload video as Instagram Reel.

        Process:
        1. Create media container (async upload)
        2. Poll for processing status
        3. Publish the media
        """
        access_token, user_id = self._get_credentials()

        # Step 1: Upload video to get media container ID
        container_id = await self._create_media_container(
            video_path, caption, access_token, user_id
        )

        # Step 2: Poll for processing completion
        await self._wait_for_processing(container_id, access_token)

        # Step 3: Publish the Reel
        media_id = await self._publish_media(container_id, access_token, user_id)

        # Step 4: Get permalink
        permalink = await self._get_permalink(media_id, access_token)

        return InstagramUploadResult(
            media_id=media_id,
            media_url=f"https://www.instagram.com/reel/{media_id}/",
            permalink=permalink,
            caption=caption,
            upload_time=asyncio.get_event_loop().time().__str__(),
        )

    async def _create_media_container(
        self,
        video_path: Path,
        caption: str,
        access_token: str,
        user_id: str,
    ) -> str:
        """Create media container for video upload."""
        url = f"{self._base_url}/{user_id}/media"

        # For Reels, we need to upload video first to get a URL
        # Option 1: Use a publicly accessible URL (e.g., S3, GCS)
        # Option 2: Upload to Facebook's servers via resumable upload

        # For this implementation, we'll use a placeholder that expects
        # the video to be hosted at a public URL
        video_url = await self._get_video_public_url(video_path)

        if not video_url:
            raise ValueError(
                "Video must be accessible via public URL for Instagram API. "
                "Configure video hosting (S3, GCS, CDN) and implement _get_video_public_url"
            )

        data = {
            "media_type": "REELS",
            "video_url": video_url,
            "caption": caption[:2200],  # Instagram caption limit
            "share_to_feed": "true",
        }

        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                url,
                params={"access_token": access_token},
                data=data,
            )

            if response.status_code != 200:
                raise Exception(f"Failed to create media container: {response.text}")

            result = response.json()
            return result["id"]

    async def _get_video_public_url(self, video_path: Path) -> Optional[str]:
        """
        Get public URL for video.

        In production, this would upload to S3/GCS/CDN and return a signed/public URL.
        For now, return None to indicate this needs configuration.
        """
        # TODO: Implement video hosting
        # Example for S3:
        # import boto3
        # s3 = boto3.client('s3')
        # key = f"reels/{video_path.name}"
        # s3.upload_file(str(video_path), self.settings.S3_BUCKET, key)
        # return f"https://{self.settings.S3_BUCKET}.s3.amazonaws.com/{key}"

        # Placeholder - return None to signal configuration needed
        return None

    async def _wait_for_processing(self, container_id: str, access_token: str, max_wait: int = 300) -> None:
        """Poll media container until processing is complete."""
        url = f"{self._base_url}/{container_id}"

        waited = 0
        interval = 5

        while waited < max_wait:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    url,
                    params={
                        "access_token": access_token,
                        "fields": "status_code",
                    },
                )

                if response.status_code != 200:
                    raise Exception(f"Failed to check status: {response.text}")

                data = response.json()
                status = data.get("status_code")

                if status == "FINISHED":
                    return
                elif status == "ERROR":
                    raise Exception(f"Media processing failed: {data.get('status_message', 'Unknown error')}")
                elif status in ["IN_PROGRESS", "PUBLISHED"]:
                    await asyncio.sleep(interval)
                    waited += interval
                else:
                    await asyncio.sleep(interval)
                    waited += interval

        raise TimeoutError(f"Media processing timed out after {max_wait}s")

    async def _publish_media(self, container_id: str, access_token: str, user_id: str) -> str:
        """Publish the media container."""
        url = f"{self._base_url}/{user_id}/media_publish"

        data = {
            "creation_id": container_id,
        }

        async with httpx.AsyncClient() as client:
            response = await client.post(
                url,
                params={"access_token": access_token},
                data=data,
            )

            if response.status_code != 200:
                raise Exception(f"Failed to publish media: {response.text}")

            result = response.json()
            return result["id"]

    async def _get_permalink(self, media_id: str, access_token: str) -> str:
        """Get permalink for published media."""
        url = f"{self._base_url}/{media_id}"

        async with httpx.AsyncClient() as client:
            response = await client.get(
                url,
                params={
                    "access_token": access_token,
                    "fields": "permalink",
                },
            )

            if response.status_code != 200:
                return f"https://www.instagram.com/reel/{media_id}/"

            data = response.json()
            return data.get("permalink", f"https://www.instagram.com/reel/{media_id}/")

    async def get_media_insights(self, media_id: str) -> dict:
        """Get insights for a Reel."""
        access_token, user_id = self._get_credentials()

        url = f"{self._base_url}/{media_id}/insights"

        async with httpx.AsyncClient() as client:
            response = await client.get(
                url,
                params={
                    "access_token": access_token,
                    "metric": "plays,likes,comments,shares,saves,reach,total_interactions",
                },
            )

            if response.status_code != 200:
                return {}

            data = response.json()
            insights = {}

            for item in data.get("data", []):
                insights[item["name"]] = item["values"][0]["value"] if item["values"] else 0

            return insights

    async def get_user_media(self, limit: int = 25) -> list[dict]:
        """Get recent media for the user."""
        access_token, user_id = self._get_credentials()

        url = f"{self._base_url}/{user_id}/media"

        async with httpx.AsyncClient() as client:
            response = await client.get(
                url,
                params={
                    "access_token": access_token,
                    "fields": "id,caption,media_type,media_url,permalink,timestamp,like_count,comments_count",
                    "limit": limit,
                },
            )

            if response.status_code != 200:
                return []

            data = response.json()
            return data.get("data", [])

    async def reply_to_comment(self, media_id: str, comment_id: str, message: str) -> bool:
        """Reply to a comment on a Reel."""
        access_token, _ = self._get_credentials()

        url = f"{self._base_url}/{comment_id}/replies"

        data = {
            "message": message[:1000],  # Comment limit
        }

        async with httpx.AsyncClient() as client:
            response = await client.post(
                url,
                params={"access_token": access_token},
                data=data,
            )

            return response.status_code == 200

    async def hide_comment(self, comment_id: str) -> bool:
        """Hide a comment (mark as spam/hide)."""
        access_token, _ = self._get_credentials()

        url = f"{self._base_url}/{comment_id}"

        async with httpx.AsyncClient() as client:
            response = await client.delete(
                url,
                params={"access_token": access_token},
            )

            return response.status_code == 200

    def get_long_lived_token(self, short_lived_token: str) -> dict:
        """
        Exchange short-lived token for long-lived token (60 days).
        This should be run manually during setup.
        """
        url = "https://graph.facebook.com/v19.0/oauth/access_token"

        params = {
            "grant_type": "fb_exchange_token",
            "client_id": self.settings.INSTAGRAM_APP_ID,
            "client_secret": self.settings.INSTAGRAM_APP_SECRET,
            "fb_exchange_token": short_lived_token,
        }

        import requests
        response = requests.get(url, params=params)
        return response.json()


# Singleton instance
instagram_uploader_service = InstagramUploaderService()