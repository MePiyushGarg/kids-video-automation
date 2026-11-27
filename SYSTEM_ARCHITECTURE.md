# Kids Video Automation System — Complete Architecture

## High-Level Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         GITHUB ACTIONS ORCHESTRATION                        │
├─────────────────────────────────────────────────────────────────────────────┤
│  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────────────┐  │
│  │ daily_video_     │  │ peak_time_       │  │ comment_responder.yml    │  │
│  │ pipeline.yml     │  │ optimizer.yml    │  │ (every 4 hours)          │  │
│  │ (2x daily cron)  │  │ (daily 2 AM)     │  │                          │  │
│  └────────┬─────────┘  └────────┬─────────┘  └────────────┬────────────┘  │
│           │                     │                         │               │
│           ▼                     ▼                         ▼               │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                    PYTHON WORKER CONTAINER                          │   │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐  │   │
│  │  │ Topic    │ │ Script   │ │ Voice    │ │ Visual   │ │ Video    │  │   │
│  │  │ Ideation │ │ Writer   │ │ Over TTS │ │ Generator│ │ Assembly │  │   │
│  │  └──────────┘ └──────────┘ └──────────┘ └──────────┘ └──────────┘  │   │
│  │       │           │           │           │           │             │   │
│  │       └───────────┴───────────┴───────────┴───────────┘             │   │
│  │                           │                                         │   │
│  │              ┌────────────▼────────────┐                            │   │
│  │              │   Data Layer (JSON/SQLite)                            │   │
│  │              │  topics.db  ·  videos.db  ·  comments.db  ·  config   │   │
│  │              └────────────┬────────────┘                            │   │
│  └───────────────────────────│─────────────────────────────────────────┘   │
│                              │                                             │
│           ┌──────────────────┼──────────────────┐                         │
│           ▼                  ▼                  ▼                         │
│  ┌──────────────┐   ┌──────────────┐   ┌──────────────┐                  │
│  │  YouTube     │   │  Instagram   │   │  Web         │                  │
│  │  Data API v3 │   │  Graph API   │   │  Dashboard   │                  │
│  │  (Upload)    │   │  (Upload)    │   │  (Next.js)   │                  │
│  └──────────────┘   └──────────────┘   └──────────────┘                  │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Repository Structure

```
kids-video-automation/
├── .github/
│   └── workflows/
│       ├── daily_video_pipeline.yml      # Main pipeline (2x daily)
│       ├── peak_time_optimizer.yml       # Analytics → schedule update
│       └── comment_responder.yml         # Comment reply automation
├── backend/
│   ├── app/
│   │   ├── api/                          # Internal API (for dashboard)
│   │   ├── core/                         # Config, security, database
│   │   ├── models/                       # SQLAlchemy models
│   │   ├── schemas/                      # Pydantic schemas
│   │   ├── services/                     # Business logic
│   │   │   ├── topic_ideation.py
│   │   │   ├── script_writer.py
│   │   │   ├── tts_service.py
│   │   │   ├── visual_generator.py
│   │   │   ├── video_assembler.py
│   │   │   ├── youtube_uploader.py
│   │   │   ├── instagram_uploader.py
│   │   │   ├── analytics_fetcher.py
│   │   │   └── comment_responder.py
│   │   ├── workers/                      # Pipeline orchestrator
│   │   │   └── pipeline_runner.py
│   │   └── utils/                        # Helpers
│   ├── tests/
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   │   ├── dashboard/                # Main dashboard page
│   │   │   ├── topics/                   # Topics queue management
│   │   │   ├── analytics/                # Peak time & performance
│   │   │   ├── comments/                 # Comment automation log
│   │   │   └── settings/                 # Configuration UI
│   │   ├── components/
│   │   │   ├── ui/                       # Reusable UI components
│   │   │   ├── charts/                   # Analytics visualizations
│   │   │   ├── tables/                   # Data tables
│   │   │   └── forms/                    # Form components
│   │   ├── lib/                          # API client, utils
│   │   ├── hooks/                        # Custom React hooks
│   │   └── types/                        # TypeScript types
│   ├── package.json
│   ├── tailwind.config.ts
│   ├── tsconfig.json
│   └── next.config.js
├── scripts/
│   ├── generate_character_ref.py         # Character reference generator
│   └── validate_consistency.py           # Visual QA script
├── character_assets/                     # Reference sheet, seeds, embeddings
├── config/
│   ├── topics_seed.json                  # Initial topic pool
│   ├── pipeline_config.yaml              # Runtime config
│   └── schedule_config.json              # Dynamic schedule (updated daily)
├── docs/
│   ├── API_REFERENCE.md
│   ├── DEPLOYMENT.md
│   └── TROUBLESHOOTING.md
├── .env.example
├── docker-compose.yml
├── README.md
└── LICENSE
```

---

## Data Models

### Topic (topics.db / SQLite)
```sql
CREATE TABLE topics (
    id TEXT PRIMARY KEY,                    -- UUID
    title TEXT NOT NULL,                    -- "Why Do Stars Twinkle?"
    category TEXT NOT NULL,                 -- space, animals, science, phonics, math, habits, stories
    subcategory TEXT,                       -- "astronomy", "mammals", etc.
    target_keywords TEXT,                   -- JSON array: ["stars", "twinkle", "space"]
    status TEXT DEFAULT 'pending',          -- pending, generating, ready, scheduled, uploaded, failed
    priority INTEGER DEFAULT 0,             -- For manual boost
    script_json TEXT,                       -- Full script with scenes
    video_path TEXT,                        -- Local path to final .mp4
    thumbnail_path TEXT,
    youtube_video_id TEXT,
    instagram_media_id TEXT,
    scheduled_time TIMESTAMP,               -- When to upload (dynamic)
    uploaded_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### Video Metadata (videos.db)
```sql
CREATE TABLE videos (
    id TEXT PRIMARY KEY,
    topic_id TEXT REFERENCES topics(id),
    title TEXT NOT NULL,
    description TEXT,
    tags TEXT,                              -- JSON array
    hashtags TEXT,                          -- JSON array
    duration_seconds INTEGER,
    file_size_bytes INTEGER,
    youtube_status TEXT,                    -- pending, uploading, uploaded, failed
    instagram_status TEXT,
    youtube_url TEXT,
    instagram_url TEXT,
    peak_time_slot TEXT,                    -- "morning" | "afternoon"
    analytics_snapshot TEXT,                -- JSON: views, likes, comments at 24h
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### Comments (comments.db)
```sql
CREATE TABLE comments (
    id TEXT PRIMARY KEY,
    video_id TEXT REFERENCES videos(id),
    platform TEXT NOT NULL,                 -- youtube, instagram
    platform_comment_id TEXT NOT NULL,
    author_name TEXT,
    author_channel_id TEXT,
    text TEXT NOT NULL,
    is_replied BOOLEAN DEFAULT FALSE,
    reply_text TEXT,
    replied_at TIMESTAMP,
    moderation_flag TEXT,                   -- spam, inappropriate, link, safe
    fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### Schedule Config (schedule_config.json)
```json
{
  "morning_slot": "08:30",
  "afternoon_slot": "16:00",
  "timezone": "America/New_York",
  "last_updated": "2026-11-27T02:00:00Z",
  "data_points": 14,
  "confidence": "high"
}
```

---

## Pipeline Flow (Daily Video Pipeline)

```
CRON: 0 5,11 * * * (EST)  →  5:00 AM & 11:00 AM EST = 8:30 AM & 4:00 PM upload slots
                                (allows 3.5h generation buffer)

1. TOPIC IDEATION
   ├─ Load unused topics from queue (or generate new via LLM)
   ├─ Select 2 distinct categories (avoid same-day repetition)
   ├─ Mark topics as "generating"
   └─ Save to topics.db

2. SCRIPT WRITING (per topic)
   ├─ LLM prompt with: category, character profile, SEO keywords
   ├─ Output: 6-8 scenes with {visual_prompt, voiceover, duration, character_action}
   ├─ Validate: kid-safe, educational, hook in scene 1, CTA in last scene
   └─ Save script_json to topic

3. VOICEOVER GENERATION (per topic)
   ├─ For each scene: call ElevenLabs/OpenAI TTS with Pip voice config
   ├─ Normalize audio: -16 LUFS, trim silence, add 0.1s crossfade
   ├─ Combine scenes → single .wav
   └─ Save audio path

4. VISUAL GENERATION (per topic)
   ├─ For each scene: call Replicate/Flux/Ideogram with:
   │   ├─ Character reference (IP-Adapter / image-to-image)
   │   ├─ Scene-specific prompt (from script)
   │   ├─ Locked seed + pose controlnet
   │   └─ Negative prompts for consistency
   ├─ Validate each frame (color histogram, face landmarks, outfit check)
   ├─ Apply Ken Burns motion (zoom/pan) via FFmpeg filter
   └─ Save frame sequence

5. VIDEO ASSEMBLY (per topic)
   ├─ FFmpeg filter_complex:
   │   ├─ Visuals: concat frames with Ken Burns, 30fps, 1080x1920
   │   ├─ Audio: voiceover + background music (auto-duck -18dB under VO)
   │   ├─ Captions: word-by-word ASS subtitles, bouncy animation, Pip brand colors
   │   └─ Outro: 2s logo + subscribe animation
   ├─ Encode: H.264, CRF 20, faststart, 9:16
   ├─ Generate thumbnail (scene 1 frame + title overlay)
   └─ Save final .mp4 + thumbnail

6. SEO GENERATION (per topic)
   ├─ YouTube: title (<60 chars), description, 20 tags, 5 hashtags
   ├─ Instagram: caption + CTA question, 30 hashtags (tiered)
   └─ Save to video metadata

7. SCHEDULING (per topic)
   ├─ Read schedule_config.json for today's slots
   ├─ Assign topic 1 → morning, topic 2 → afternoon
   ├─ Queue upload jobs with `at` time = slot - 15 min
   └─ Update topic status = "scheduled"

8. UPLOAD (separate GitHub Actions jobs triggered by schedule)
   ├─ YouTube: resumable upload, set Shorts shelf, add tags, playlist
   ├─ Instagram: container creation → publish, add location "USA"
   └─ On success: update topic status = "uploaded", save platform IDs
```

---

## Peak Time Optimizer Flow

```
CRON: 0 2 * * * (EST)  →  2:00 AM daily

1. FETCH ANALYTICS
   ├─ YouTube Analytics API: hourly views/engagement for last 14 days
   ├─ Instagram Insights API: hourly reach/engagement for last 14 days
   └─ Combine → weighted hourly score (YouTube 60%, Instagram 40%)

2. CALCULATE PEAKS
   ├─ Aggregate by hour-of-day (EST)
   ├─ Find top 2 hours with highest engagement
   ├─ Apply smoothing (3-hour rolling average)
   └─ Adjust ±30 min for "pre-peak" upload

3. FALLBACK LOGIC
   ├─ If < 7 days data: use defaults (8:30 AM, 4:00 PM EST)
   ├─ If confidence low: blend 50% historical + 50% default
   └─ Never shift more than ±60 min from previous day

4. UPDATE CONFIG
   ├─ Write new schedule_config.json
   ├─ Commit & push to repo (triggers next pipeline run)
   └─ Log decision for dashboard
```

---

## Comment Responder Flow

```
CRON: 0 */4 * * *  →  Every 4 hours

1. FETCH NEW COMMENTS
   ├─ YouTube: commentThreads.list (videoId, maxResults=100, filter=unreplied)
   ├─ Instagram: media comments (since last fetch timestamp)
   └─ Deduplicate by platform_comment_id

2. MODERATION FILTER
   ├─ Regex: URLs, emails, phone numbers → FLAG "link"
   ├─ Profanity list (kid-safe) → FLAG "inappropriate"
   ├─ Repetitive/spam patterns → FLAG "spam"
   ├─ Length > 500 chars → FLAG "spam"
   └─ Only "safe" comments proceed

3. LLM REPLY GENERATION
   ├─ Prompt: character voice (Pip), context (video topic), comment text
   ├─ Rules: warm, encouraging, answers question if asked, asks back
   ├─ Max 2 sentences, includes emoji, no external links
   └─ Validate: kid-safe, on-brand, under platform char limit

4. POST REPLY
   ├─ YouTube: comments.insert (parentId=comment_id)
   ├─ Instagram: POST /{comment_id}/replies
   ├─ Update comments.db: is_replied=true, reply_text, replied_at
   └─ Log for dashboard

5. ERROR HANDLING
   ├─ Comments disabled → skip, log
   ├─ Rate limit → exponential backoff, retry next cycle
   ├─ API error → alert in dashboard, don't mark replied
```

---

## API Keys Required (GitHub Secrets)

```yaml
# AI Services
ELEVENLABS_API_KEY: "sk_..."           # TTS (primary)
OPENAI_API_KEY: "sk-..."               # TTS fallback + LLM script/seo
ANTHROPIC_API_KEY: "sk-ant-..."        # LLM alternative
REPLICATE_API_TOKEN: "r8_..."          # Visual generation (Flux/Ideogram)

# YouTube
GOOGLE_CLIENT_ID: "..."
GOOGLE_CLIENT_SECRET: "..."
YOUTUBE_REFRESH_TOKEN: "..."           # Long-lived OAuth token
YOUTUBE_CHANNEL_ID: "UC..."

# Instagram (Meta)
META_APP_ID: "..."
META_APP_SECRET: "..."
INSTAGRAM_BUSINESS_ACCOUNT_ID: "1784..."
INSTAGRAM_ACCESS_TOKEN: "..."          # Long-lived (60-day refresh)

# Database (if using managed)
DATABASE_URL: "postgresql://..."       # Or use local SQLite in container
REDIS_URL: "redis://..."               # For job queue (optional)

# Dashboard (Vercel/Netlify deploy)
NEXT_PUBLIC_API_URL: "https://api.yourdomain.com"
```

---

## Deployment Architecture

### GitHub Actions (Primary Runtime)
- **No persistent servers needed** — everything runs in Actions runners
- **Artifacts** pass data between jobs (scripts, audio, video, metadata)
- **Self-hosted runner option** for GPU (visual generation) or longer timeouts

### Web Dashboard (Vercel/Netlify)
- **Static export** from Next.js → GitHub Pages or Vercel
- **API routes** → deploy as separate FastAPI on Railway/Render/Fly.io
- **Real-time** → Supabase Realtime or Pusher (optional)

### Storage
- **Development**: Local filesystem (mounted in container)
- **Production**: 
  - Video assets → Cloudflare R2 / AWS S3 / GCS
  - Database → SQLite (GitHub Actions) or managed Postgres (dashboard)
  - Character assets → Git LFS or R2

---

## Security Considerations

1. **No secrets in code** — all via GitHub Secrets / env
2. **OAuth tokens** — refresh automatically, store encrypted
3. **API rate limits** — built-in backoff, quota tracking
4. **Content safety** — double LLM validation (script + comment replies)
5. **Comment moderation** — strict filters before LLM sees comment
6. **Least privilege** — YouTube: upload only; Instagram: content_publish only

---

## Monitoring & Alerting

| Metric | Alert Threshold | Channel |
|--------|-----------------|---------|
| Pipeline failure | Any run fails | GitHub Actions email + Slack webhook |
| Upload failure | > 1 in 24h | Dashboard badge + email |
| Comment reply rate | < 80% of safe comments | Dashboard |
| Peak time confidence | "low" for > 7 days | Dashboard |
| Visual consistency score | < 0.85 | Fail pipeline step |
| Disk space (runner) | < 2GB free | GitHub Actions |