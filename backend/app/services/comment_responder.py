"""Comment responder service - automated comment moderation and kid-friendly replying."""
import asyncio
from datetime import datetime
from typing import Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import AsyncSessionLocal
from app.models import Comment, VideoMetadata, Topic
from app.services.instagram_uploader import instagram_uploader_service
from app.services.youtube_uploader import youtube_uploader_service
from app.core.config import get_settings

settings = get_settings()

# Kid-friendly prompt / response templates for Pip
PIP_REPLY_TEMPLATES = [
    "Waddle-tastic thought! 🐧✨ Thanks for watching!",
    "Pip loves that you're curious! Keep exploring! 🎒🚀",
    "Flippers up for that amazing comment! 🙌🐧",
    "You got it! Pip is smiling big right now! 😄🌟",
    "That's so cool! What should Pip discover next? 🕵️‍♂️🐧",
]

TOXIC_KEYWORDS = [
    "hate", "stupid", "ugly", "shut up", "idiot", "kill", "die", "bad",
    "worst", "dumb", "spam", "subscribe to my", "check out my channel"
]


class CommentResponderService:
    """Service for comment moderation, auto-replying in Pip's voice, and spam filtering."""

    def __init__(self):
        self.settings = settings

    async def process_new_comments(self) -> dict:
        """Fetch new comments from YouTube and Instagram, moderate, and reply."""
        async with AsyncSessionLocal() as session:
            # Get uploaded videos
            stmt = select(VideoMetadata).where(VideoMetadata.topic_id.isnot(None))
            result = await session.execute(stmt)
            metadata_list = result.scalars().all()

            processed_count = 0
            replied_count = 0
            hidden_count = 0

            for metadata in metadata_list:
                # Process YouTube comments
                if metadata.youtube_video_id:
                    yt_comments = await self._fetch_youtube_comments(metadata.youtube_video_id)
                    for c_data in yt_comments:
                        res = await self._handle_comment_item(
                            session=session,
                            video_metadata_id=metadata.id,
                            platform="youtube",
                            platform_comment_id=c_data["id"],
                            platform_video_id=metadata.youtube_video_id,
                            author=c_data["author"],
                            text=c_data["text"],
                        )
                        if res["processed"]:
                            processed_count += 1
                        if res["replied"]:
                            replied_count += 1
                        if res["hidden"]:
                            hidden_count += 1

                # Process Instagram comments
                if metadata.instagram_media_id:
                    ig_comments = await self._fetch_instagram_comments(metadata.instagram_media_id)
                    for c_data in ig_comments:
                        res = await self._handle_comment_item(
                            session=session,
                            video_metadata_id=metadata.id,
                            platform="instagram",
                            platform_comment_id=c_data["id"],
                            platform_video_id=metadata.instagram_media_id,
                            author=c_data["author"],
                            text=c_data["text"],
                        )
                        if res["processed"]:
                            processed_count += 1
                        if res["replied"]:
                            replied_count += 1
                        if res["hidden"]:
                            hidden_count += 1

            await session.commit()
            return {
                "status": "success",
                "processed": processed_count,
                "replied": replied_count,
                "hidden": hidden_count,
            }

    async def _fetch_youtube_comments(self, video_id: str) -> list[dict]:
        """Fetch comments for a YouTube video."""
        try:
            youtube = youtube_uploader_service._get_youtube_service()
            response = youtube.commentThreads().list(
                part="snippet",
                videoId=video_id,
                maxResults=20,
                textFormat="plainText",
            ).execute()

            comments = []
            for item in response.get("items", []):
                snippet = item["snippet"]["topLevelComment"]["snippet"]
                comments.append({
                    "id": item["id"],
                    "author": snippet["authorDisplayName"],
                    "text": snippet["textDisplay"],
                })
            return comments
        except Exception as e:
            print(f"Failed to fetch YouTube comments for {video_id}: {e}")
            return []

    async def _fetch_instagram_comments(self, media_id: str) -> list[dict]:
        """Fetch comments for an Instagram Reel."""
        try:
            access_token, _ = instagram_uploader_service._get_credentials()
            import httpx
            url = f"https://graph.facebook.com/v19.0/{media_id}/comments"

            async with httpx.AsyncClient() as client:
                response = await client.get(url, params={"access_token": access_token})
                if response.status_code != 200:
                    return []

                data = response.json()
                comments = []
                for item in data.get("data", []):
                    comments.append({
                        "id": item["id"],
                        "author": item.get("username", "Viewer"),
                        "text": item.get("text", ""),
                    })
                return comments
        except Exception as e:
            print(f"Failed to fetch Instagram comments for {media_id}: {e}")
            return []

    async def _handle_comment_item(
        self,
        session: AsyncSession,
        video_metadata_id: int,
        platform: str,
        platform_comment_id: str,
        platform_video_id: str,
        author: str,
        text: str,
    ) -> dict:
        """Check if comment exists in DB, moderate, reply if needed."""
        # Check if already processed
        stmt = select(Comment).where(Comment.platform_comment_id == platform_comment_id)
        result = await session.execute(stmt)
        existing = result.scalar_one_or_none()

        if existing:
            return {"processed": False, "replied": False, "hidden": False}

        # Moderate comment
        is_toxic, flag_reason = self._moderate_text(text)

        comment = Comment(
            video_metadata_id=video_metadata_id,
            platform=platform,
            platform_comment_id=platform_comment_id,
            author=author,
            text=text,
            moderation_flag=is_toxic,
            flag_reason=flag_reason,
            replied=False,
        )
        session.add(comment)

        hidden = False
        replied = False

        if is_toxic:
            # Hide toxic/spam comment
            if platform == "instagram":
                hidden = await instagram_uploader_service.hide_comment(platform_comment_id)
            elif platform == "youtube":
                # YouTube hiding can be done via moderation
                pass
            comment.hidden = hidden
        else:
            # Generate and post kid-friendly reply in Pip's voice
            reply_text = self._generate_pip_reply(text)

            if platform == "instagram":
                success = await instagram_uploader_service.reply_to_comment(
                    media_id=platform_video_id,
                    comment_id=platform_comment_id,
                    message=reply_text,
                )
                if success:
                    comment.replied = True
                    comment.reply_text = reply_text
                    replied = True
            elif platform == "youtube":
                # YouTube reply implementation
                try:
                    youtube = youtube_uploader_service._get_youtube_service()
                    youtube.comments().insert(
                        part="snippet",
                        body={
                            "snippet": {
                                "parentId": platform_comment_id,
                                "textOriginal": reply_text,
                            }
                        }
                    ).execute()
                    comment.replied = True
                    comment.reply_text = reply_text
                    replied = True
                except Exception as e:
                    print(f"Failed to reply to YouTube comment: {e}")

        return {"processed": True, "replied": replied, "hidden": hidden}

    def _moderate_text(self, text: str) -> tuple[bool, Optional[str]]:
        """Check if text contains toxic or spam keywords."""
        text_lower = text.lower()
        for word in TOXIC_KEYWORDS:
            if word in text_lower:
                return True, f"Contains restricted keyword: {word}"
        return False, None

    def _generate_pip_reply(self, comment_text: str) -> str:
        """Generate a cheerful, kid-safe reply in Pip's voice."""
        import random
        # Select random enthusiastic Pip template
        return random.choice(PIP_REPLY_TEMPLATES)


# Singleton instance
comment_responder_service = CommentResponderService()