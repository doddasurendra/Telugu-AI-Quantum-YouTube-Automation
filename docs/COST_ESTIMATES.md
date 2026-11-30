# Realistic Cost Estimates & Provider Pricing Breakdown

Based on Slide 19 ("Less than you think") and actual vendor API pricing for 2026:

| Service / Layer | Provider | Usage per Video | Cost per Video (USD) | Monthly Cost (30 Videos) |
|---|---|---|---|---|
| **Brain / LLM Scripting** | Claude 3.5 Sonnet / Gemini 1.5 Pro | ~40,000 tokens (research + Telugu script) | $0.15 | $4.50 |
| **Voice Synthesis** | ElevenLabs Cloned Telugu Voice | ~1,200 words (~7,000 characters) | $0.35 | $10.50 |
| **Avatar Lip Sync** | HeyGen v2 API (Presenter Scenes) | ~2.5 minutes talking head (mixed with B-roll) | $1.20 | $36.00 |
| **Video Factory Rendering** | Remotion + FFmpeg (Local / Cloud Worker) | Local GPU execution | $0.00 | $0.00 |
| **Storage & Delivery** | Google Drive + Notion | Standard tier | $0.00 | $0.00 |
| **YouTube API v3** | Google Cloud Console | 1,600 upload quota units | $0.00 (within free 10,000 daily quota) | $0.00 |
| **Total Estimated Cost** | | | **$1.70 / Video** | **$51.00 / Month** |

*Per-video budget limit configured in system: $12.00 max cap. Monthly cap: $300.00 max.*
