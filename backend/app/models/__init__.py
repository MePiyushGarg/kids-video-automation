"""Database models for the Kids Video Automation System."""
from sqlalchemy import (
    Column, String, Integer, DateTime, Text, Boolean, ForeignKey, Index, JSON
)
from sqlalchemy.dialects.sqlite import JSON as SQLiteJSON
from sqlalchemy.orm import relationship, declarative_base
from datetime import datetime
import uuid

Base = declarative_base()


def generate_uuid() -> str:
    return str(uuid.uuid4())


class Topic(Base):
    """Topic/Video idea queue."""
    __tablename__ = "topics"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    title = Column(String(200), nullable=False, index=True)
    category = Column(String(50), nullable=False, index=True)  # space, animals, science, phonics, math, habits, stories
    subcategory = Column(String(50), nullable=True, index=True)
    target_keywords = Column(SQLiteJSON, nullable=True)  # JSON array
    status = Column(String(20), default="pending", index=True)  # pending, generating, ready, scheduled, uploaded, failed
    priority = Column(Integer, default=0)
    script_json = Column(SQLiteJSON, nullable=True)  # Full script with scenes
    video_path = Column(String(500), nullable=True)
    thumbnail_path = Column(String(500), nullable=True)
    youtube_video_id = Column(String(50), nullable=True)
    instagram_media_id = Column(String(50), nullable=True)
    scheduled_time = Column(DateTime, nullable=True, index=True)
    uploaded_at = Column(DateTime, nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    video_metadata = relationship("VideoMetadata", back_populates="topic", uselist=False)

    def __repr__(self):
        return f"<Topic(id={self.id}, title='{self.title}', status={self.status})>"


class VideoMetadata(Base):
    """Per-video SEO and platform metadata."""
    __tablename__ = "videos"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    topic_id = Column(String(36), ForeignKey("topics.id"), unique=True, index=True)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    tags = Column(SQLiteJSON, nullable=True)  # JSON array
    hashtags = Column(SQLiteJSON, nullable=True)  # JSON array
    duration_seconds = Column(Integer, nullable=True)
    file_size_bytes = Column(Integer, nullable=True)
    youtube_status = Column(String(20), default="pending", index=True)  # pending, uploading, uploaded, failed
    instagram_status = Column(String(20), default="pending", index=True)
    youtube_url = Column(String(500), nullable=True)
    instagram_url = Column(String(500), nullable=True)
    peak_time_slot = Column(String(20), nullable=True)  # "morning" | "afternoon"
    analytics_snapshot = Column(SQLiteJSON, nullable=True)  # JSON: views, likes, comments at 24h
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    topic = relationship("Topic", back_populates="video_metadata")
    comments = relationship("Comment", back_populates="video")

    def __repr__(self):
        return f"<VideoMetadata(id={self.id}, topic_id={self.topic_id}, youtube_status={self.youtube_status})>"


class Comment(Base):
    """Comment tracking for automation."""
    __tablename__ = "comments"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    video_id = Column(String(36), ForeignKey("videos.id"), index=True)
    platform = Column(String(20), nullable=False, index=True)  # youtube, instagram
    platform_comment_id = Column(String(100), nullable=False, index=True)
    author_name = Column(String(100), nullable=True)
    author_channel_id = Column(String(100), nullable=True)
    text = Column(Text, nullable=False)
    is_replied = Column(Boolean, default=False, index=True)
    reply_text = Column(Text, nullable=True)
    replied_at = Column(DateTime, nullable=True)
    moderation_flag = Column(String(20), nullable=True)  # spam, inappropriate, link, safe
    fetched_at = Column(DateTime, default=datetime.utcnow, index=True)

    # Relationships
    video = relationship("VideoMetadata", back_populates="comments")

    # Unique constraint per platform per comment
    __table_args__ = (
        Index('ix_comment_platform_id', 'platform', 'platform_comment_id', unique=True),
    )

    def __repr__(self):
        return f"<Comment(id={self.id}, platform={self.platform}, replied={self.is_replied})>"


class ScheduleConfig(Base):
    """Dynamic schedule configuration."""
    __tablename__ = "schedule_config"

    id = Column(Integer, primary_key=True, default=1)  # Singleton
    morning_slot = Column(String(5), default="08:30")
    afternoon_slot = Column(String(5), default="16:00")
    timezone = Column(String(50), default="America/New_York")
    last_updated = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    data_points = Column(Integer, default=0)
    confidence = Column(String(20), default="low")  # low, medium, high
    morning_engagement_score = Column(JSON, nullable=True)
    afternoon_engagement_score = Column(JSON, nullable=True)

    def __repr__(self):
        return f"<ScheduleConfig(morning={self.morning_slot}, afternoon={self.afternoon_slot}, confidence={self.confidence})>"


class PipelineRun(Base):
    """Pipeline execution tracking."""
    __tablename__ = "pipeline_runs"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    run_type = Column(String(30), nullable=False, index=True)  # daily_video, peak_optimizer, comment_responder
    status = Column(String(20), default="running", index=True)  # running, completed, failed, partial
    topics_processed = Column(Integer, default=0)
    videos_generated = Column(Integer, default=0)
    videos_uploaded = Column(Integer, default=0)
    comments_replied = Column(Integer, default=0)
    error_details = Column(Text, nullable=True)
    started_at = Column(DateTime, default=datetime.utcnow, index=True)
    completed_at = Column(DateTime, nullable=True)
    duration_seconds = Column(Integer, nullable=True)

    def __repr__(self):
        return f"<PipelineRun(id={self.id}, type={self.run_type}, status={self.status})>"