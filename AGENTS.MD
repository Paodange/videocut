# Project Agent Instructions

## 1. Project Context

This project is an AI video editing automation agent.

The MVP goal is to build a local-first pipeline that can:

- Analyze already published short videos.
- Generate an account-level video style profile.
- Analyze raw creator-shot footage.
- Generate structured edit plans.
- Render short-video candidates.
- Import Douyin performance data manually.
- Produce optimization recommendations for future videos.

## 2. Backend Runtime

- Use Python `3.13`.
- Use `uv` to manage the backend Python environment, dependencies, scripts, and lockfile.
- Prefer `pyproject.toml` as the single source of truth for Python project metadata.
- Do not introduce `requirements.txt` unless there is a clear compatibility reason.
- Do not mix multiple Python dependency managers in the same backend project.

## 3. Python Code Style

- All Python code must use type annotations.
- Public classes must have docstrings.
- Public methods and functions must have docstrings.
- Function and method parameters should be documented in the docstring when the method is not trivial.
- Return values should be documented when the output is not obvious from the function name.
- Prefer explicit types over broad `Any`.
- Use `typing` and modern Python 3.13 type syntax where appropriate.
- Keep functions small and focused.
- Avoid hidden global state.
- Avoid side effects during module import.

## 4. Comments and Documentation

- Use comments to explain non-obvious decisions, external tool behavior, or media-processing edge cases.
- Do not add comments that merely repeat what the code says.
- Keep docstrings concise but useful.
- For classes, describe the role of the class in the pipeline.
- For services, document input assumptions and output format.

## 5. Backend Architecture

- Use FastAPI for the backend API service.
- Keep API routes thin.
- Put business logic in service classes.
- Put database models in a dedicated models module.
- Put request and response schemas in a dedicated schemas module.
- Keep file-system path construction centralized.
- Keep long-running media tasks separate from request handlers where practical.
- Design services so they can be used from both API routes and offline scripts.

## 6. Data and Storage

- MVP database: SQLite.
- Future production database: PostgreSQL.
- Store uploaded and generated media under the project `storage/` directory.
- Do not hard-code absolute paths for project storage.
- Use stable IDs for database records and generated files.
- Keep derived artifacts inspectable as JSON where possible.

Expected storage layout:

```text
storage/
  uploads/
    published/
    raw/
  derived/
    audio/
    keyframes/
    transcripts/
    analysis/
  exports/
```

## 7. Video Processing

- Use FFmpeg for core media operations.
- Use PySceneDetect for scene detection when available.
- Use faster-whisper for transcription when available.
- Do not let an LLM directly modify video files.
- Let LLMs produce structured JSON plans, then execute those plans with deterministic code.
- Keep intermediate artifacts, such as transcripts and edit plans, so results can be reviewed and debugged.

## 8. LLM Usage

- LLM outputs must be validated before being used by downstream code.
- Prefer structured JSON outputs for style profiles, clip inventories, edit plans, and optimization reports.
- Save prompts or prompt versions when they materially affect generated artifacts.
- The agent should explain why it generated each edit plan.

## 9. API Design

- Use clear REST-style endpoints.
- Return typed response schemas.
- Return actionable error messages.
- Do not expose local absolute file paths unless needed for local development.
- Prefer IDs and download/view endpoints for frontend use.

## 10. Testing and Verification

- Add focused tests for non-trivial parsing, validation, path handling, and data analysis logic.
- Prefer deterministic tests for services.
- Do not require large video fixtures for normal unit tests.
- Use small sample media only when integration testing media-processing behavior.
- Before considering a feature complete, verify at least the happy path manually or with tests.

## 11. Frontend Direction

- Frontend MVP should be a practical tool UI, not a marketing landing page.
- Use React + Vite when the frontend is introduced.
- Keep the first UI focused on upload, status, preview, export, data import, and report review.
- Do not build a complex timeline editor in the first MVP unless explicitly requested.

## 12. Dependency Policy

- Prefer stable, well-maintained open-source libraries.
- Avoid adding heavy frameworks unless they clearly reduce implementation risk.
- Keep video and AI dependencies isolated enough that they can be replaced later.
- Document why a major dependency is introduced.

## 13. Git and File Safety

- Do not revert user changes unless explicitly requested.
- Keep edits scoped to the current task.
- Do not perform destructive git operations.
- Prefer small, understandable commits or changesets.
- Keep generated large media files out of version control unless explicitly needed.

## 14. Development Priority

Build in this order unless the user changes priorities:

1. Backend project skeleton with `uv` and Python 3.13.
2. Database models and local storage layout.
3. Video upload and asset management.
4. Historical video analysis.
5. Style profile generation.
6. Raw footage analysis.
7. Edit plan generation.
8. FFmpeg rendering.
9. Performance data import.
10. Optimization report.
11. Simple frontend.

