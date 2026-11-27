"""YouTube uploader service - uploads videos to YouTube Shorts via YouTube Data API v3."""
import os
import asyncio
from pathlib import Path
from typing import Optional
from dataclasses import dataclass
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from google.auth.transport.requests import Request
import json
from app.core.config import get_settings

settings = get_settings()

# YouTube API scopes
YOUTUBE_SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/youtube.force-ssl",
]

# Category ID for Education
YOUTUBE_CATEGORY_ID = "27"

# Privacy statuses
PRIVACY_STATUSES = ["private", "public", "unlisted"]


@dataclass
class YouTubeUploadResult:
    """Result of YouTube upload."""
    video_id: str
    video_url: str
    title: str
    privacy_status: str
    upload_time: str


class YouTubeUploaderService:
    """Service for uploading videos to YouTube as Shorts."""

    def __init__(self):
        self.settings = settings
        self._youtube = None
        self._credentials = None

    def _get_credentials(self) -> Credentials:
        """Get OAuth2 credentials for YouTube API."""
        token_path = self.settings.BASE_DIR / "config" / "youtube_token.json"
        credentials_path = self.settings.BASE_DIR / "config" / "youtube_client_secrets.json"

        creds = None

        # Load existing token
        if token_path.exists():
            creds = Credentials.from_authorized_user_file(str(token_path), YOUTUBE_SCOPES)

        # Refresh or get new credentials
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                if not credentials_path.exists():
                    raise FileNotFoundError(
                        f"YouTube client secrets not found at {credentials_path}. "
                        "Download from Google Cloud Console and save as config/youtube_client_secrets.json"
                    )

                flow = InstalledAppFlow.from_client_secrets_file(
                    str(credentials_path), YOUTUBE_SCOPES
                )
                creds = flow.run_local_server(port=0)

            # Save token for next run
            token_path.parent.mkdir(parents=True, exist_ok=True)
            with open(token_path, "w") as token_file:
                token_file.write(creds.to_json())

        return creds

    def _get_youtube_service(self):
        """Get authenticated YouTube API service."""
        if self._youtube is None:
            creds = self._get_credentials()
            self._youtube = build("youtube", "v3", credentials=creds)
        return self._youtube

    async def upload_video(
        self,
        video_path: Path,
        title: str,
        description: str,
        tags: list[str],
        category_id: str = YOUTUBE_CATEGORY_ID,
        privacy_status: str = "public",
        is_short: bool = True,
        thumbnail_path: Optional[Path] = None,
        playlist_id: Optional[str] = None,
        notify_subscribers: bool = True,
    ) -> YouTubeUploadResult:
        """
        Upload video to YouTube.

        For Shorts: video must be < 60s, vertical (9:16), and have #Shorts in title/tags.
        """
        youtube = self._get_youtube_service()

        # Validate video specs for Shorts
        if is_short:
            await self._validate_shorts_specs(video_path)

        # Build video metadata
        body = {
            "snippet": {
                "title": title[:100],  # YouTube max 100 chars
                "description": description[:5000],
                "tags": tags[:30],  # Max 30 tags, 500 chars total
                "categoryId": category_id,
                "defaultLanguage": "en",
                "defaultAudioLanguage": "en",
            },
            "status": {
                "privacyStatus": privacy_status,
                "selfDeclaredMadeForKids": True,  # COPPA compliance
                "notifySubscribers": notify_subscribers,
            },
        }

        # Create media upload
        media = MediaFileUpload(
            str(video_path),
            chunksize=1024 * 1024,  # 1MB chunks
            resumable=True,
            mimetype="video/mp4",
        )

        # Execute upload
        request = youtube.videos().insert(
            part=",".join(body.keys()),
            body=body,
            media_body=media,
        )

        # Upload with progress tracking
        response = None
        error = None
        retry = 0
        max_retries = 3

        while response is None and retry < max_retries:
            try:
                status, response = request.next_chunk()
                if status:
                    progress = int(status.progress() * 100)
                    print(f"Upload progress: {progress}%")
            except Exception as e:
                error = e
                retry += 1
                print(f"Upload error (attempt {retry}/{max_retries}): {e}")
                await asyncio.sleep(2 ** retry)  # Exponential backoff

        if response is None:
            raise Exception(f"Upload failed after {max_retries} retries: {error}")

        video_id = response["id"]
        video_url = f"https://www.youtube.com/watch?v={video_id}"
        shorts_url = f"https://www.youtube.com/shorts/{video_id}"

        # Add to playlist if specified
        if playlist_id:
            await self._add_to_playlist(video_id, playlist_id)

        # Upload thumbnail if provided
        if thumbnail_path and thumbnail_path.exists():
            await self._upload_thumbnail(video_id, thumbnail_path)

        # Set video as Short (add #Shorts tag if not present)
        if is_short and "#Shorts" not in title and "#Shorts" not in " ".join(tags):
            await self._add_shorts_tag(video_id, youtube)

        return YouTubeUploadResult(
            video_id=video_id,
            video_url=shorts_url,
            title=title,
            privacy_status=privacy_status,
            upload_time=asyncio.get_event_loop().time().__str__(),
        )

    async def _validate_shorts_specs(self, video_path: Path) -> None:
        """Validate video meets YouTube Shorts requirements."""
        import ffmpeg

        probe = ffmpeg.probe(str(video_path))
        video_stream = next(s for s in probe['streams'] if s['codec_type'] == 'video')

        width = int(video_stream['width'])
        height = int(video_stream['height'])
        duration = float(probe['format']['duration'])

        if width != 1080 or height != 1920:
            print(f"Warning: Video is {width}x{height}, Shorts requires 1080x1920")

        if duration > 60:
            print(f"Warning: Video is {duration:.1f}s, Shorts max is 60s")

        if duration < 1:
            raise ValueError(f"Video too short: {duration:.1f}s")

    async def _add_to_playlist(self, video_id: str, playlist_id: str) -> None:
        """Add video to a playlist."""
        youtube = self._get_youtube_service()

        try:
            youtube.playlistItems().insert(
                part="snippet",
                body={
                    "snippet": {
                        "playlistId": playlist_id,
                        "resourceId": {
                            "kind": "youtube#video",
                            "videoId": video_id,
                        },
                    },
                },
            ).execute()
        except Exception as e:
            print(f"Failed to add to playlist: {e}")

    async def _upload_thumbnail(self, video_id: str, thumbnail_path: Path) -> None:
        """Upload custom thumbnail."""
        youtube = self._get_youtube_service()

        try:
            media = MediaFileUpload(str(thumbnail_path), mimetype="image/png")
            youtube.thumbnails().set(
                videoId=video_id,
                media_body=media,
            ).execute()
        except Exception as e:
            print(f"Failed to upload thumbnail: {e}")

    async def _add_shorts_tag(self, video_id: str, youtube) -> None:
        """Add #Shorts tag to video."""
        try:
            # Get current tags
            response = youtube.videos().list(
                part="snippet",
                id=video_id,
            ).execute()

            if not response["items"]:
                return

            snippet = response["items"][0]["snippet"]
            tags = snippet.get("tags", [])
            tags.append("#Shorts")

            # Update with new tags
            youtube.videos().update(
                part="snippet",
                body={
                    "id": video_id,
                    "snippet": {
                        **snippet,
                        "tags": tags[:30],
                    },
                },
            ).execute()
        except Exception as e:
            print(f"Failed to add Shorts tag: {e}")

    async def get_video_analytics(self, video_id: str) -> dict:
        """Get analytics for a video."""
        youtube = self._get_youtube_service()

        # Get basic stats
        response = youtube.videos().list(
            part="statistics,snippet,contentDetails",
            id=video_id,
        ).execute()

        if not response["items"]:
            return {}

        item = response["items"][0]
        stats = item["statistics"]
        snippet = item["snippet"]

        return {
            "video_id": video_id,
            "title": snippet["title"],
            "published_at": snippet["publishedAt"],
            "view_count": int(stats.get("viewCount", 0)),
            "like_count": int(stats.get("likeCount", 0)),
            "comment_count": int(stats.get("commentCount", 0)),
            "duration": item["contentDetails"]["duration"],
        }

    async def list_channel_videos(self, max_results: int = 50) -> list[dict]:
        """List recent videos from the authenticated channel."""
        youtube = self._get_youtube_service()

        # Get channel ID
        channels = youtube.channels().list(
            part="contentDetails",
            mine=True,
        ).execute()

        if not channels["items"]:
            return []

        uploads_playlist = channels["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]

        # Get videos from uploads playlist
        videos = []
        next_page_token = None

        while len(videos) < max_results:
            response = youtube.playlistItems().list(
                part="snippet,contentDetails",
                playlistId=uploads_playlist,
                maxResults=min(50, max_results - len(videos)),
                pageToken=next_page_token,
            ).execute()

            for item in response["items"]:
                videos.append({
                    "video_id": item["contentDetails"]["videoId"],
                    "title": item["snippet"]["title"],
                    "published_at": item["snippet"]["publishedAt"],
                    "description": item["snippet"]["description"],
                    "thumbnails": item["snippet"]["thumbnails"],
                })

            next_page_token = response.get("nextPageToken")
            if not next_page_token:
                break

        return videos


# Singleton instance
youtube_uploader_service = YouTubeUploaderService()