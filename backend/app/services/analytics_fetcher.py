"""Analytics fetcher service - fetches and aggregates analytics from YouTube and Instagram."""
import asyncio
from datetime import datetime, timedelta
from typing import Optional
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import AsyncSessionLocal
from app.models import Topic, VideoMetadata
from app.services.youtube_uploader import youtube_uploader_service
from app.services.instagram_uploader import instagram_uploader_service
from app.core.config import get_settings

settings = get_settings()


class AnalyticsFetcherService:
    """Service for fetching, aggregating, and syncing video analytics."""

    def __init__(self):
        self.settings = settings

    async def fetch_all_analytics(self) -> dict:
        """Fetch analytics for all published videos from YouTube and Instagram."""
        async with AsyncSessionLocal() as session:
            # Get all uploaded topics
            stmt = select(Topic).where(Topic.status == "uploaded")
            result = await session.execute(stmt)
            topics = result.scalars().all()

            updated_count = 0
            for topic in topics:
                metadata_stmt = select(VideoMetadata).where(VideoMetadata.topic_id == topic.id)
                meta_result = await session.execute(metadata_stmt)
                metadata = meta_result.scalar_one_or_none()

                if not metadata:
                    continue

                # Fetch YouTube analytics
                if metadata.youtube_video_id:
                    try:
                        yt_stats = await youtube_uploader_service.get_video_analytics(metadata.youtube_video_id)
                        metadata.youtube_views = yt_stats.get("view_count", metadata.youtube_views)
                        metadata.youtube_likes = yt_stats.get("like_count", metadata.youtube_likes)
                        metadata.youtube_comments = yt_stats.get("comment_count", metadata.youtube_comments)
                    except Exception as e:
                        print(f"Failed to fetch YouTube analytics for {metadata.youtube_video_id}: {e}")

                # Fetch Instagram analytics
                if metadata.instagram_media_id:
                    try:
                        ig_stats = await instagram_uploader_service.get_media_insights(metadata.instagram_media_id)
                        metadata.instagram_plays = ig_stats.get("plays", metadata.instagram_plays)
                        metadata.instagram_likes = ig_stats.get("likes", metadata.instagram_likes)
                        metadata.instagram_comments = ig_stats.get("comments", metadata.instagram_comments)
                        metadata.instagram_shares = ig_stats.get("shares", metadata.instagram_shares)
                    except Exception as e:
                        print(f"Failed to fetch Instagram analytics for {metadata.instagram_media_id}: {e}")

                metadata.updated_at = datetime.utcnow()
                updated_count += 1

            await session.commit()
            return {"status": "success", "updated_videos": updated_count}

    async def get_channel_summary(self) -> dict:
        """Get aggregate channel performance summary."""
        async with AsyncSessionLocal() as session:
            stmt = select(VideoMetadata)
            result = await session.execute(stmt)
            all_metadata = result.scalars().all()

            total_yt_views = sum(m.youtube_views or 0 for m in all_metadata)
            total_yt_likes = sum(m.youtube_likes or 0 for m in all_metadata)
            total_yt_comments = sum(m.youtube_comments or 0 for m in all_metadata)

            total_ig_plays = sum(m.instagram_plays or 0 for m in all_metadata)
            total_ig_likes = sum(m.instagram_likes or 0 for m in all_metadata)
            total_ig_comments = sum(m.instagram_comments or 0 for m in all_metadata)
            total_ig_shares = sum(m.instagram_shares or 0 for m in all_metadata)

            total_videos = len(all_metadata)

            return {
                "total_videos": total_videos,
                "youtube": {
                    "total_views": total_yt_views,
                    "total_likes": total_yt_likes,
                    "total_comments": total_yt_comments,
                },
                "instagram": {
                    "total_plays": total_ig_plays,
                    "total_likes": total_ig_likes,
                    "total_comments": total_ig_comments,
                    "total_shares": total_ig_shares,
                },
                "combined": {
                    "total_reach": total_yt_views + total_ig_plays,
                    "total_engagement": total_yt_likes + total_yt_comments + total_ig_likes + total_ig_comments + total_ig_shares,
                }
            }


# Singleton instance
analytics_fetcher_service = AnalyticsFetcherService()