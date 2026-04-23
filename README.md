# BotProof — Automated Content Pipeline

## Architecture

    ┌─────────────────────────────────────────────────────┐
    │                    CRON (daily 09:00)                │
    │                    start_all.py                      │
    └──────────────┬──────────────┬──────────────┬────────┘
                   │              │              │
                   v              v              v
            ┌──────────┐  ┌──────────────┐  ┌──────────────┐
            │ Step 1   │  │   Step 2     │  │   Step 3     │
            │ content_ │  │  shorts_     │  │  youtube_    │
            │generator │  │  maker.py    │  │  uploader.py │
            └────┬─────┘  └──────┬───────┘  └──────┬───────┘
                 │               │                 │
                 v               v                 v
         ┌───────────────┐ ┌──────────┐    ┌──────────────┐
         │ OpenAI GPT-4o │ │ TTS +    │    │ YouTube API  │
         │ + DALL-E 3    │ │ FFmpeg   │    │ (OAuth2)     │
         └───────┬───────┘ └────┬─────┘    └──────────────┘
                 │              │
                 v              v
         ┌───────────────┐ ┌──────────┐
         │  WordPress    │ │  Google  │
         │  REST API     │ │  Sheets  │
         │  + Rank Math  │ │ TopicMap │
         └───────────────┘ └──────────┘

## Pipeline Flow

### Step 1: content_generator.py
1. Reads next TODO topic from Google Sheets TopicMap tab
2. Fetches internal links from WordPress REST API for cross-linking
3. Generates SEO article (1500-2500 words) via OpenAI GPT-4o
4. Generates featured image via DALL-E 3
5. Publishes to WordPress via custom REST endpoint
6. Sets Rank Math SEO meta
7. Marks topic as DONE in TopicMap
8. Writes YouTube Shorts data to Google Sheets

### Step 2: shorts_maker.py
1. Reads NEW rows from Google Sheets
2. Generates voiceover via TTS
3. Creates video with subtitles using FFmpeg
4. Marks row as READY

### Step 3: youtube_uploader.py
1. Reads READY rows from Google Sheets
2. Uploads video to YouTube via API (OAuth2)
3. Marks row as UPLOADED

## Topic Strategy
- Category: AI for Business (WP Category ID: 16)
- Structure: Pillar + Cluster model
- Publishing: 1 article/day at 09:00 UTC

## Shared Infrastructure
- Same WordPress site: luminoxia.com (different category)
- Same Google Sheet: Jobhakai (different worksheet tab)
- Same TopicMap (filtered by NICHE env variable)
- Same content_generator.py (config-driven via .env)

## Server
- VPS: 2 CPU / 4 GB RAM, Ubuntu, Hostinger
