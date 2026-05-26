"""Development server entrypoint that respects the external TOML config."""

import uvicorn

from app.core.config import settings


def main() -> None:
    """Start the reload-enabled development server on the configured host and port."""
    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=True,
        log_level="info",
    )


if __name__ == "__main__":
    main()
