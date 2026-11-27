"""FastAPI main application entrypoint - web dashboard backend and API endpoints."""
from fastapi import FastAPI, Depends, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from contextlib import asynccontextmanager
from typing import Optional
from pydantic import BaseModel

from app.core.database import init_db, close_db, get_db_session
from app.core.config import get_settings
from app.models import Topic, VideoMetadata, Comment, ScheduleConfig, PipelineRun
from app.services.topic_ideation import topic_ideation_service
from app.services.pipeline_runner import pipeline_runner_service
from app.services.analytics_fetcher import analytics_fetcher_service
from app.services.comment_responder import comment_responder_service

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle manager for FastAPI app."""
    # Initialize database
    await init_db()
    # Seed initial topics if empty
    async with get_db_session() as session:
        await topic_ideation_service.seed_initial_topics(session)
    yield
    # Shutdown
    await close_db()


app = FastAPI(
    title="Pip's Learning Adventures API",
    description="Automated YouTube Shorts & Instagram Reels pipeline for kids educational content",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS middleware for Next.js dashboard
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- API Models ---
class RunPipelineRequest(BaseModel):
    slot_name: str = "morning"


class TopicCreateRequest(BaseModel):
    title: str
    category: str
    keywords: Optional[str] = None


# --- Health & Status ---
@app.get("/")
async def root():
    return {
        "app": "Pip's Learning Adventures API",
        "status": "running",
        "character": "Pip the Penguin 🐧",
        "version": "1.0.0",
    }


@app.get("/api/health")
async def health_check():
    return {"status": "healthy"}


# --- Pipeline Endpoints ---
@app.post("/api/pipeline/run")
async def trigger_pipeline(request: RunPipelineRequest, background_tasks: BackgroundTasks):
    """Trigger the end-to-end video pipeline in the background."""
    background_tasks.add_task(pipeline_runner_service.run_daily_pipeline, request.slot_name)
    return {"status": "started", "slot": request.slot_name, "message": "Pipeline run started in background"}


# --- Topics Endpoints ---
@app.get("/api/topics")
async def list_topics(status: Optional[str] = None, limit: int = 50, session: AsyncSession = Depends(get_db_session)):
    """List topics with optional status filter."""
    stmt = select(Topic).order_by(Topic.created_at.desc()).limit(limit)
    if status:
        stmt = stmt.where(Topic.status == status)
    result = await session.execute(stmt)
    topics = result.scalars().all()
    return topics


@app.post("/api/topics")
async def create_topic(request: TopicCreateRequest, session: AsyncSession = Depends(get_db_session)):
    """Add a new custom topic."""
    topic = Topic(
        title=request.title,
        category=request.category,
        keywords=request.keywords or "",
        status="pending",
    )
    session.add(topic)
    await session.commit()
    await session.refresh(topic)
    return topic


# --- Analytics Endpoints ---
@app.get("/api/analytics/summary")
async def get_analytics_summary():
    """Get channel summary analytics."""
    summary = await analytics_fetcher_service.get_channel_summary()
    return summary


@app.post("/api/analytics/refresh")
async def refresh_analytics():
    """Manually fetch latest analytics from YouTube and Instagram."""
    result = await analytics_fetcher_service.fetch_all_analytics()
    return result


# --- Comments Endpoints ---
@app.get("/api/comments")
async def list_comments(limit: int = 50, session: AsyncSession = Depends(get_db_session)):
    """List recent comments and replies."""
    stmt = select(Comment).order_by(Comment.created_at.desc()).limit(limit)
    result = await session.execute(stmt)
    comments = result.scalars().all()
    return comments


@app.post("/api/comments/process")
async def process_comments():
    """Trigger comment moderation and auto-reply task."""
    result = await comment_responder_service.process_new_comments()
    return result


# --- Schedule Endpoints ---
@app.get("/api/schedule")
async def get_schedule(session: AsyncSession = Depends(get_db_session)):
    """Get schedule configuration."""
    result = await session.execute(select(ScheduleConfig).where(ScheduleConfig.id == 1))
    config = result.scalar_one_or_none()
    return config


# --- Pipeline Runs History ---
@app.get("/api/pipeline/runs")
async def list_pipeline_runs(limit: int = 20, session: AsyncSession = Depends(get_db_session)):
    """List recent pipeline execution runs."""
    stmt = select(PipelineRun).order_by(PipelineRun.started_at.desc()).limit(limit)
    result = await session.execute(stmt)
    runs = result.scalars().all()
    return runs
