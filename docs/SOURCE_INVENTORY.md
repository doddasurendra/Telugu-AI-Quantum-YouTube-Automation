# Source Inventory & Verbatim Transcription Appendix
**Telugu AI & Quantum YouTube Automation System**
*Specification Version 1.0 | Date: 30 November 2026*

> ⚠️ **UNVERIFIED (flagged at Milestone 1, 2 Dec 2026).** This file says it transcribes the 20-slide deck (`YouTube_Automation_Complete_20_Slides.pptx`) and the architecture screenshots verbatim. Neither source is in the repository, so that claim **cannot be checked**. Until the originals are added to `docs/sources/`, the Part B10 slide-checklist text in the master prompt is the authoritative slide source. Treat anything below that is not in the prompt text as unverified. See `docs/AUDIT.md` §8.

---

## 1. Document Overview
This document records every source element from:
1. **Master Build Prompt Part A** (Product Objective, Stages 0–6, Human Gates 1–3, Dashboard, Architecture, Data Model, Reliability, Testing, Milestones 1–7)
2. **Master Build Prompt Part B** (20-Slide Complete Presentation: B1–B12, Slides 1–20)
3. **Master Build Prompt Part C** (Unified Execution Order, State Machine, Non-Negotiables)

---

## 2. Verbatim Source Transcription & Itemized Inventory

### PART A: Full-Stack Requirements
- **SRC-A01**: Target language: Telugu spoken narration with English on-screen technical terms retained naturally.
- **SRC-A02**: Primary channel: Owner's YouTube channel via official YouTube Data API v3 and OAuth 2.0.
- **SRC-A03**: Content pillars: Artificial Intelligence, Generative AI, LLMs, GPT, AI Agents; Quantum Computing (QAOA/QUBO, hardware, algorithms); AI + Quantum applications; Robotics, Automation, Semiconductors, 5G/6G.
- **SRC-A04**: Reference channel styling: Study pacing, clarity, engagement from Frontline Media, AliAIAutomation, Cynohub, SSKTechy, Supriya TechTalks. Original channel branding.
- **SRC-A05 [Stage 0]**: Daily trend scouting on Asia/Kolkata timezone schedule. Reputable news, lab announcements, arXiv papers, Google Trends, YouTube signals. Exactly 3 distinct candidate topics per day.
- **SRC-A06 [Stage 0 Scoring]**: Transparent scoring weights: Recency 25%, Source Credibility 25%, Audience Relevance 20%, Novelty 15%, Telugu Explainability 10%, Channel Fit 5%.
- **SRC-A07 [Human Gate 1]**: Topic Selection with 3 cards (Title, Summary, Score, Evidence, Links, Video Length). Actions: Select, Refresh 3 new, Edit, Reject, Toggle Auto-Select. Timeout auto-selects top candidate ONLY if enabled.
- **SRC-A08 [Stage 1]**: Deep research & Source Ledger (URL, Title, Publisher, Date, Source Type, Claims, Credibility). Atomic factual claims verification: Verified, Partially Supported, Disputed, Opinion/Analysis, Unverified. Disagreements highlighted.
- **SRC-A09 [Stage 2]**: Telugu Script Generation. Conversational Telugu, English technical words, hook, step-by-step problem-solution, analogies with limits declared, scene duration, visual direction, B-roll suggestions. Long-form (16:9) + Shorts (9:16) versions. Telugu + English subtitle tracks. Editable pronunciation dictionary.
- **SRC-A10 [Human Gate 2]**: Script Approval. Shows Telugu script, scene plan, fact check, pronunciation. Actions: Approve, Edit, Regenerate paragraph, Regenerate all, Reject, Back to research. Locks versioned artifact.
- **SRC-A11 [Stage 3]**: Voice, Avatar, Visuals & Production. User photo/video/voice consent. Provider adapter (HeyGen/ElevenLabs/TTS). Authorized voice clone + Telugu voice fallback. Lip-sync synchronization. Mix talking head with B-roll, diagrams, motion graphics, code windows, circuits. Remotion / FFmpeg code-driven rendering. 3 thumbnail variants with readable Telugu.
- **SRC-A12 [Stage 4]**: Automated Quality Control (QC). File integrity, duration, resolution, audio loudness/clipping/silence, STT vs script comparison (transcript deviation), lip-sync sanity, subtitle alignment, claim ledger re-verification, license checks, black frame detection. Status: PASS / WARNING / BLOCKED.
- **SRC-A13 [Human Gate 3]**: Final Video Approval. Full video preview, thumbnail selector, metadata editor, QC report. Approved against exact video SHA-256 hash.
- **SRC-A14 [Stage 5]**: YouTube Publishing. OAuth2, Private/Unlisted review mode default, Title, Description with source links/disclosures, Chapters, Tags, Playlist, Thumbnail upload, Resumable upload, idempotency to avoid duplicates.
- **SRC-A15 [Stage 6]**: Analytics & Feedback. Channel analytics ingestion (views, retention, CTR, watch time), performance comparison by pillar, feedback loop into topic scoring.
- **SRC-A16**: Dashboard Requirements: Overview, Topic Inbox, Research Workspace, Script Studio, Avatar/Voice Settings, Video Studio, Approval Center, Publishing Center, Analytics, Settings.
- **SRC-A17**: Reliability & Security: Role-based access, environment secrets, asset retention/deletion, audit logging, idempotency, budget caps per video and monthly.

---

### PART B: 20-Slide PPTX Deck & Behavioral Blueprint
- **SRC-B01 [Job 1: BRAIN]**: Daily morning research helper running in Asia/Kolkata while user sleeps. Discovers and ranks 3 topics, writes scripts in Claude Code, enforces editorial rules.
- **SRC-B02 [Job 2: FACE + VOICE]**: Authorized digital presenter using user's voice and photos. Voice identity preserved across Look 1, Look 2, Looks 3–5. One-time calibration PASS/FAIL check.
- **SRC-B03 [Job 3: FACTORY]**: Video-from-code driven by structured JSON plan file. 34 reusable visual parts. Deterministic Remotion/FFmpeg rendering. Easing motion rules and audio mixing.
- **SRC-B04 [Job 4: DELIVERY]**: Content delivery package identified by unique project short code (e.g. `ASTRA-001`). Packages video, thumbnail, captions, pinned comment, and free gift/Notion guide.
- **SRC-B05 [Slide 1 - Every Morning: Three Topics]**: Morning scout runs on schedule, reads news, generates Topic 1, Topic 2, Topic 3 with hooks and viewer value.
- **SRC-B06 [Slide 2 - Four Kinds of Story]**: 
  1. Free tools & free resources viewers don't know about.
  2. AI & job news in India with real traceable numbers.
  3. AI replacing whole team workflows with documented case evidence.
  4. Telugu & regional tech angles not widely covered.
  Includes comment giveaway resource for each.
- **SRC-B07 [Slide 3 - Claude Code Writes the Script]**: Two language layers: Spoken voice in natural Telugu, on-screen text/headings in English.
- **SRC-B08 [Slide 4 - Human Script Review & Lock]**: User reviews, marks 2–3 specific edits, system regenerates, user locks approved version.
- **SRC-B09 [Slide 5 - Natural Spoken Telugu Style]**: Natural conversational Telugu, short sentences, technical English terms left intact, no mechanical literal translations.
- **SRC-B10 [Slide 6 - Digital Presenter Multiple Looks]**: 1 approved voice profile + multiple visual looks (Look 1: Studio, Look 2: Casual Tech, Look 3: Keynote, Look 4: Split-screen desk, Look 5: Podcast setup).
- **SRC-B11 [Slide 7 - Calibration Sample Review]**: 1-time check for: (a) mouth/lip sync, (b) face framing/position, (c) lively energetic presenter appearance. PASS continues pipeline, FAIL stops for regeneration.
- **SRC-B12 [Slide 8 - Video as Code, Not an Edit]**: Video generated deterministically from JSON plan file, no manual timeline dragging.
- **SRC-B13 [Slide 9 - The Plan File]**: Structured JSON schema with scene breakdown:
  - 0.0–2.0s: Hook with prominent keyword
  - 2.0–5.5s: Face talking
  - 5.5–9.0s: Screenshot zoom with callout
  - 9.0–12.0s: Number counter (3 metrics)
  - 12.0–15.0s: "Comment FREE" call to action
- **SRC-B14 [Slide 10 - 34 Reusable Visual Parts]**:
  1. Animated Headline / Flying Words
  2. Screenshot with Callout Arrow
  3. Metric Counter / Number Ticker
  4. Phone / Mobile Device Frame
  5. Step-by-Step Flow with Arrows
  6. Before / After Split Screen
  7. Grid of Options / Cards
  8. Quantum Circuit Diagram
  9. Qubit State Visualizer
  10. AI Agent Workflow Chart
  11. Code Editor / Terminal Window
  12. Browser Mockup
  13. Tool / Product Card
  14. Quote Callout Box
  15. Feature Comparison Table
  16. India / Regional Tech Map
  17. System Architecture Diagram
  18. Lower Thirds Banner
  19. Chapter Header Card
  20. Smooth Stinger Transition
  21. Dynamic Bar Chart
  22. Neural Network Topology
  23. Chipset / Semiconductor Graphic
  24. 5G/6G Latency Comparison
  25. Key Takeaways Checklist
  26. FAQ Accordion Graphic
  27. Pros & Cons Split
  28. Warning / Limitation Alert
  29. Free Resource / Giveaway Preview
  30. "Comment FREE" CTA Overlay
  31. Like / Subscribe Motion Graphic
  32. Audio Waveform Spectrum
  33. Video Background Motion Particles
  34. End Screen with Recommended Videos
- **SRC-B15 [Slide 11 - Premium Motion & Visual Hierarchy]**: Natural spring easing, staggered entrances, subtle breathing motion, multi-layer depth backgrounds.
- **SRC-B16 [Slide 12 - Sound Design & Quality Checks]**: Background music ducked under dialogue (-18dB to -24dB), SFX at transitions, EBU R128 loudness (-14 LUFS for YouTube), pacing verification.
- **SRC-B17 [Slide 13 - Short Project Code]**: Configurable prefix + sequential ID (e.g., `ASTRA-2026-001`) tying all project assets together.
- **SRC-B18 [Slide 14 - Three Delivery Assets]**:
  1. YouTube Description & Timestamps
  2. Pinned First Comment
  3. Free Gift Link or Notion Guide
- **SRC-B19 [Slide 15 - Compliant "Comment FREE" Lead Funnel]**: Safe, opt-in lead capture workflow complying with YouTube community guidelines.
- **SRC-B20 [Slide 16 - Multi-Platform Distribution Pipeline]**: YouTube Data API v3 primary, optional Instagram Reels secondary via verified connector.
- **SRC-B21 [Slide 17 - Cloud Storage & Team Hand-off]**: Notion (guides), Google Drive (video renders & packages), GitHub (codebase & components).
- **SRC-B22 [Slide 18 - Technology Stack]**: Claude Code manager + skills, HeyGen/adapter avatar, Remotion/FFmpeg factory, YouTube/Drive/Notion delivery.
- **SRC-B23 [Slide 19 - Cost & Budget Controls]**: Realistic tracking of API costs, render credits, per-video budget caps.
- **SRC-B24 [Slide 20 - End-to-End Automated Publishing Flow]**: Unified state machine orchestrating from topic scouting to published video with human safety checkpoints.

---

### PART C: State Machine States
- `PENDING_RESEARCH`
- `TOPICS_READY`
- `TOPIC_SELECTED`
- `SCRIPT_DRAFT`
- `SCRIPT_REVIEW`
- `SCRIPT_APPROVED`
- `AVATAR_RENDERING`
- `AVATAR_REVIEW`
- `VIDEO_RENDERING`
- `QC_BLOCKED`
- `QC_PASSED`
- `FINAL_REVIEW`
- `APPROVED_TO_PUBLISH`
- `UPLOADING`
- `PUBLISHED`
- `ARCHIVED`
- `FAILED`
