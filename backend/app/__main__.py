"""Start the app: python -m app (from the backend folder).

Loads .env from the repository root if it exists, then starts uvicorn on 127.0.0.1.
"""

from pathlib import Path

import uvicorn

from app.settings import Settings


def main() -> None:
    env_file = Path(__file__).resolve().parents[2] / ".env"
    if env_file.exists():
        from dotenv import load_dotenv

        load_dotenv(env_file)
    settings = Settings.from_env()
    uvicorn.run(
        "app.main:create_default_app",
        factory=True,
        host=settings.host,
        port=settings.port,
        log_level="info",
    )


if __name__ == "__main__":
    main()
