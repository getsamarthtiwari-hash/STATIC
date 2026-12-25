"""Run STATIC using validated loopback-only settings."""

import uvicorn

from static_core.config import get_settings


def main() -> None:
    settings = get_settings()
    uvicorn.run(
        "static_core.api:app",
        host=settings.host,
        port=settings.port,
        log_level=settings.log_level.lower(),
        reload=settings.environment == "development",
    )


if __name__ == "__main__":
    main()
