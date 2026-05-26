# VideoCut

AI video editing automation agent MVP.

## Current Status

The project is in the first backend milestone.

Implemented:

- `uv` Python backend project configuration.
- FastAPI application skeleton.
- SQLite database setup.
- Local media storage layout.
- Health check API.
- Video asset upload API.
- Video asset list and detail APIs.
- Published video analysis API.
- FFmpeg-based media metadata, audio extraction, and keyframe extraction.
- Account style profile API.
- Raw footage clip analysis API.
- Candidate edit plan generation API.
- FFmpeg edit version rendering API.
- CSV/XLSX Douyin performance data import API.
- Optimization report generation API.

## Backend Runtime

- Python 3.13
- uv

## Frontend Runtime

- Node.js 24+
- npm 11+

## Start Backend

```bash
cd backend
uv sync
uv run python -m app.dev
```

`app.dev` reads `config/app.toml`, including `[server].port`.

Default API base URL when `port = 8000`:

```text
http://127.0.0.1:8000/api/v1
```

## Start Frontend

Start the frontend development server in another terminal:

```bash
cd frontend
npm install
npm run dev -- --port 5173
```

Default frontend URL:

```text
http://127.0.0.1:5173
```

During development, the Vite dev server proxies `/api` requests to:

```text
http://127.0.0.1:8000
```

If `config/app.toml` uses another backend port, set `VITE_API_TARGET` before starting the frontend:

```powershell
$env:VITE_API_TARGET = "http://127.0.0.1:8001"
npm run dev -- --port 5173
```

So the usual local development startup order is:

```bash
# terminal 1
cd backend
uv run python -m app.dev

# terminal 2
cd frontend
npm run dev -- --port 5173
```

## Runtime Diagnostics

Check which configuration the running backend process actually loaded:

```bash
curl http://127.0.0.1:8000/api/v1/runtime/config
```

If the backend is running on another port, replace `8000`.

Run a one-off LLM connectivity check:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/runtime/llm-check
```

This endpoint does not return the API key.

## Health Check

```bash
curl http://127.0.0.1:8000/api/v1/health
```

Expected response:

```json
{
  "status": "ok"
}
```

## Upload Video Asset

Upload a historical published video:

```bash
curl -X POST "http://127.0.0.1:8000/api/v1/assets?asset_type=published" \
  -F "file=@/path/to/video.mp4"
```

Upload raw creator footage:

```bash
curl -X POST "http://127.0.0.1:8000/api/v1/assets?asset_type=raw" \
  -F "file=@/path/to/video.mp4"
```

## List Video Assets

```bash
curl http://127.0.0.1:8000/api/v1/assets
```

Filter by asset type:

```bash
curl "http://127.0.0.1:8000/api/v1/assets?asset_type=published"
```

## Analyze Published Video

Analyze a historical published video after upload:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/analysis/published/{asset_id}
```

List analysis records:

```bash
curl http://127.0.0.1:8000/api/v1/analysis
```

Analysis artifacts are saved under:

```text
storage/derived/audio
storage/derived/keyframes
storage/derived/analysis
```

## Create Style Profile

Create an account style profile from analyzed historical videos:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/style-profiles \
  -H "Content-Type: application/json" \
  -d "{\"video_asset_ids\":[\"{asset_id}\"]}"
```

List style profiles:

```bash
curl http://127.0.0.1:8000/api/v1/style-profiles
```

## Analyze Raw Footage

Analyze raw creator footage into clip segments:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/clips/raw/{asset_id}
```

List clip segments:

```bash
curl http://127.0.0.1:8000/api/v1/clips
```

## Generate Edit Plans

Generate three candidate edit plans:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/edit-versions \
  -H "Content-Type: application/json" \
  -d "{\"style_profile_id\":\"{profile_id}\",\"raw_video_asset_id\":\"{asset_id}\",\"goal\":\"带货\"}"
```

List edit versions:

```bash
curl http://127.0.0.1:8000/api/v1/edit-versions
```

Render an edit version:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/edit-versions/{version_id}/render
```

## Import Performance Data

CSV/XLSX imports require these fields:

```text
video_id,version_id,publish_time,views,likes,comments,shares,avg_watch_duration,completion_rate
```

Import a performance file:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/performance/import \
  -F "file=@/path/to/performance.csv"
```

List imported performance records:

```bash
curl http://127.0.0.1:8000/api/v1/performance
```

## Generate Optimization Report

Generate an optimization report for a style profile:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/optimization-reports \
  -H "Content-Type: application/json" \
  -d "{\"style_profile_id\":\"{profile_id}\"}"
```

List optimization reports:

```bash
curl http://127.0.0.1:8000/api/v1/optimization-reports
```

## Download Files

Download original uploaded video:

```bash
curl -OJ http://127.0.0.1:8000/api/v1/assets/{asset_id}/download
```

Download analysis artifacts:

```bash
curl -OJ http://127.0.0.1:8000/api/v1/analysis/{analysis_id}/artifact
curl -OJ http://127.0.0.1:8000/api/v1/analysis/{analysis_id}/audio
curl -OJ http://127.0.0.1:8000/api/v1/analysis/{analysis_id}/keyframes
```

Download generated JSON and rendered videos:

```bash
curl -OJ http://127.0.0.1:8000/api/v1/style-profiles/{profile_id}/download
curl -OJ http://127.0.0.1:8000/api/v1/edit-versions/{version_id}/plan
curl -OJ http://127.0.0.1:8000/api/v1/edit-versions/{version_id}/download
curl -OJ http://127.0.0.1:8000/api/v1/optimization-reports/{report_id}/download
```

## Project Rules

See [AGENTS.MD](AGENTS.MD) for coding and architecture rules.

## Windows EXE Package

Build a standalone Windows package:

```powershell
.\scripts\package_windows.ps1
```

The package is written to:

```text
release/VideoCut.zip
```

Package layout:

```text
VideoCut/
  VideoCut.exe
  config/app.toml
  frontend_dist/
  tools/ffmpeg/bin/ffmpeg.exe
  tools/ffmpeg/bin/ffprobe.exe
  storage/
```

Change startup port in `config/app.toml`:

```toml
[server]
port = 8000
```

Transcription and scene detection are implemented as optional adapters:

```toml
[ai]
enable_transcription = false
enable_scene_detection = false
enable_visual_analysis = false
transcription_model = "small"
```

The package includes the Python dependencies needed for transcription and scene detection.
Whisper models may still be downloaded by `faster-whisper` the first time a configured model is used.

## LLM Style Analysis and Edit Planning

LLM integration currently covers:

- Historical video style profile generation.
- Raw clip scoring.
- Candidate edit plan generation.

Enable it in `config/app.toml`:

```toml
[llm]
enabled = true
api_key = "your-api-key"
base_url = "https://api.openai.com/v1"
model = "gpt-4.1-mini"
timeout_seconds = 60
max_retries = 2
```

Behavior:

- The app calls an OpenAI-compatible `/chat/completions` API.
- The model must return structured JSON for style profiles, clip scores, and edit plans.
- Output is validated before rendering.
- If the style profile LLM call fails, the system falls back to the current statistical style profile.
- If the clip scoring LLM call fails, the system falls back to the current rule-based clip scores.
- If the edit planning LLM call fails, the system falls back to the current rule-based edit planner.
