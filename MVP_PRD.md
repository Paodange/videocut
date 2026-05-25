# AI Video Editing Agent MVP PRD

## 1. Goal

Build an MVP for an AI-assisted short-video production agent.

The agent should learn the style of already published videos, use that style to edit new creator-shot raw footage, and connect performance data back into future editing recommendations.

## 2. MVP Scope

### In Scope

- Import already published videos for style analysis.
- Generate an account-level style profile.
- Import raw video clips shot by the host or creator.
- Analyze raw clips and identify usable moments.
- Generate multiple edited short-video versions.
- Support manual import of Douyin performance data by CSV or Excel.
- Link each generated video version with its later performance data.
- Produce optimization suggestions for the next editing batch.

### Out of Scope for MVP

- Fully automatic publishing to Douyin.
- Fully automatic Douyin data sync as the first implementation step.
- Non-official Douyin scraping as a production dependency.
- Perfect viral-video prediction.
- Real-time video editing preview.
- Multi-account agency dashboard.

## 3. Core User Flow

1. User uploads 20 to 50 already published videos.
2. System analyzes the videos and creates a style profile.
3. User uploads a batch of raw creator-shot clips.
4. System transcribes and analyzes the raw clips.
5. System generates 3 edited video versions.
6. User reviews and exports selected videos.
7. User manually imports Douyin performance data after publishing.
8. System compares video features with performance.
9. System recommends edits for the next batch.

## 4. Modules

### 4.1 Published Video Analyzer

Input:

- Published video files.
- Optional metadata: title, publish time, topic, product, campaign.

Output:

- Style profile.

Capabilities:

- Extract transcript.
- Detect scene changes.
- Estimate average shot length.
- Analyze opening hook structure.
- Detect subtitle style.
- Detect BGM and sound-effect patterns where possible.
- Estimate pacing and visual density.
- Identify recurring video structure.

Example style profile fields:

- `opening_hook_types`
- `average_video_length`
- `average_shot_length`
- `subtitle_position`
- `subtitle_density`
- `common_transition_types`
- `bgm_usage`
- `cta_patterns`
- `topic_patterns`
- `visual_style_notes`

### 4.2 Raw Clip Analyzer

Input:

- Raw creator-shot video clips.

Output:

- Structured clip inventory.

Capabilities:

- Speech-to-text transcription.
- Detect pauses, repeated sentences, filler words, and obvious mistakes.
- Score clips by clarity, energy, topic relevance, and editability.
- Identify quotable moments and possible hooks.
- Mark unusable segments.

Example clip fields:

- `clip_id`
- `start_time`
- `end_time`
- `transcript`
- `speaker_energy_score`
- `clarity_score`
- `topic_tags`
- `hook_potential_score`
- `recommended_usage`

### 4.3 Editing Planner

Input:

- Style profile.
- Raw clip inventory.
- User goal for this batch.

Output:

- 3 candidate edit plans.

Capabilities:

- Select clips.
- Arrange narrative order.
- Generate opening hook variants.
- Decide target duration.
- Plan subtitles, BGM, transitions, and emphasis moments.
- Produce an editable JSON timeline.

Example edit plan fields:

- `version_id`
- `target_duration`
- `hook_text`
- `clip_sequence`
- `subtitle_style`
- `bgm_style`
- `transition_style`
- `cover_text`
- `title_suggestion`
- `reasoning_summary`

### 4.4 Video Renderer

Input:

- Edit plan JSON.
- Source clips.
- Style profile.

Output:

- Exported vertical short-video file.

Capabilities:

- Cut and merge clips.
- Generate 9:16 output.
- Add subtitles.
- Add simple transitions and emphasis effects.
- Add BGM if provided.
- Export reviewable video files.

Preferred implementation options:

- FFmpeg for core media processing.
- Remotion for template-driven rendering if stronger visual control is needed.

### 4.5 Performance Data Import

Input:

- CSV or Excel exported manually from Douyin or maintained by the operator.

Required fields:

- `video_id`
- `version_id`
- `publish_time`
- `views`
- `likes`
- `comments`
- `shares`
- `avg_watch_duration`
- `completion_rate`

Optional fields:

- `followers_gained`
- `profile_visits`
- `product_clicks`
- `conversion_count`
- `notes`

Output:

- Normalized performance records linked to generated videos.

### 4.6 Optimization Engine

Input:

- Video feature records.
- Performance records.

Output:

- Next-batch recommendations.

Capabilities:

- Compare performance by hook type.
- Compare performance by duration band.
- Compare performance by subtitle style.
- Compare performance by topic.
- Compare performance by posting time.
- Recommend what to repeat, avoid, or test next.

Example output:

- Best-performing hook pattern.
- Suggested duration range.
- Topics to prioritize.
- Editing elements to keep.
- Elements to A/B test.

## 5. MVP Data Model

### VideoAsset

- `id`
- `type`: `published` or `raw`
- `file_path`
- `duration`
- `created_at`
- `metadata`

### StyleProfile

- `id`
- `source_video_ids`
- `profile_json`
- `created_at`
- `updated_at`

### ClipSegment

- `id`
- `video_asset_id`
- `start_time`
- `end_time`
- `transcript`
- `scores_json`
- `tags`

### EditVersion

- `id`
- `style_profile_id`
- `source_clip_ids`
- `edit_plan_json`
- `output_file_path`
- `status`
- `created_at`

### PerformanceRecord

- `id`
- `edit_version_id`
- `platform`
- `platform_video_id`
- `publish_time`
- `views`
- `likes`
- `comments`
- `shares`
- `avg_watch_duration`
- `completion_rate`
- `raw_data_json`

### OptimizationReport

- `id`
- `style_profile_id`
- `performance_record_ids`
- `recommendations_json`
- `created_at`

## 6. Success Criteria

The MVP is successful if it can:

- Analyze at least 20 historical videos into a reusable style profile.
- Generate at least 3 edited versions from a raw-footage batch.
- Export videos that are usable enough for human review and posting.
- Import performance data manually.
- Produce concrete next-batch recommendations based on imported data.

## 7. Recommended Technical Stack

### Video Processing

- FFmpeg
- PySceneDetect
- MoviePy or direct FFmpeg command generation

### Transcription

- Whisper or faster-whisper
- Optional later upgrade: WhisperX for alignment

### Vision and Multimodal Analysis

- Keyframe extraction with FFmpeg.
- Multimodal model for visual style and frame-level analysis.

### Rendering

- FFmpeg for MVP simplicity.
- Remotion if template quality becomes more important.

### Backend

- Python for media pipeline.
- FastAPI for service layer.
- SQLite for local MVP, PostgreSQL for production.

### Frontend

- Simple upload, review, and report UI.
- Keep editing controls minimal in MVP.

## 8. Implementation Phases

### Phase 1: Offline Pipeline

- Upload historical videos.
- Run transcription and scene analysis.
- Generate style profile JSON.
- Upload raw clips.
- Generate edit plans.

### Phase 2: Rendered Output

- Convert edit plans into real video exports.
- Add subtitles.
- Generate 3 versions per batch.

### Phase 3: Data Feedback

- Import CSV or Excel performance data.
- Link performance data to generated versions.
- Generate optimization report.

### Phase 4: Douyin API Integration

- Apply for Douyin Open Platform permissions.
- Implement OAuth authorization.
- Pull authorized video interaction data.
- Replace or supplement manual imports.

## 9. Key Product Decisions

- The first data-ingestion method is manual CSV or Excel import.
- The product architecture should still reserve a Douyin API connector.
- The first editing output should be reviewable and adjustable by humans.
- The agent should explain why it made each editing choice.
- Performance optimization should start with simple statistical comparison before attempting complex prediction.

