# VideoCut Backend

FastAPI backend for the AI video editing automation agent.

## Runtime

- Python 3.13
- uv

## Local Development

```bash
uv sync
uv run uvicorn app.main:app --reload
```

The API will be available at:

```text
http://127.0.0.1:8000
```

## MVP Scope

The first backend milestone includes:

- Health check API.
- SQLite database initialization.
- Local storage directory initialization.
- Video asset upload.
- Video asset listing and detail APIs.

