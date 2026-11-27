# Pip's Learning Adventures Backend

Automated YouTube Shorts & Instagram Reels pipeline for kids' educational content.

## Setup
1. `cd backend`
2. `pip install -r requirements.txt`
3. `cp .env.example .env`
4. Configure all API keys and secrets in `.env`.
5. Run `uvicorn app.main:app --reload` to start the dashboard API.

## Features
- End-to-end video pipeline: Ideation → Script → Audio → Visuals → Assembly → Publish.
- Consistent character consistency engine using IP-Adapter/Flux.
- Automated SEO and comment moderation.
- FastAPI backend with async SQLAlchemy.

## Development
- API Docs available at `http://localhost:8000/docs`
- Use GitHub Actions for cron execution (check `.github/workflows/`).
