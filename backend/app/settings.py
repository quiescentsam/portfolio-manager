"""Configuration from environment variables. Defaults are safe for a single local user.

The bind address is fixed to the IPv4 loopback address. Any other value is refused
at startup, so the app cannot be reached from another machine by configuration mistake.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

LOOPBACK = "127.0.0.1"
REPO_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    host: str
    port: int
    data_dir: Path
    price_data_dir: Path
    decision_service_url: str
    scheduler_enabled: bool
    scheduler_interval_seconds: int
    frontend_dist: Path
    demo_mode: bool = False

    @property
    def database_url(self) -> str:
        return f"sqlite:///{self.data_dir}/portfolio.db"

    @property
    def backup_dir(self) -> Path:
        return self.data_dir / "backups"

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Settings:
        env = os.environ if env is None else env

        host = env.get("HOST", LOOPBACK).strip()
        if host != LOOPBACK:
            raise ValueError(f"HOST must be {LOOPBACK}; other addresses are refused (got {host!r})")

        port_text = env.get("PORT", "8000").strip()
        try:
            port = int(port_text)
        except ValueError:
            raise ValueError(f"PORT must be a number between 1 and 65535 (got {port_text!r})") from None
        if not 1 <= port <= 65535:
            raise ValueError(f"PORT must be between 1 and 65535 (got {port})")

        return cls(
            host=host,
            port=port,
            data_dir=Path(env.get("DATA_DIR", "data")),
            price_data_dir=Path(env.get("PRICE_DATA_DIR", "data/prices")),
            decision_service_url=env.get("DECISION_SERVICE_URL", "").strip(),
            scheduler_enabled=env.get("SCHEDULER_ENABLED", "true").strip().lower() in ("true", "1", "yes"),
            scheduler_interval_seconds=int(env.get("SCHEDULER_INTERVAL_SECONDS", "3600")),
            frontend_dist=Path(env.get("FRONTEND_DIST", str(REPO_ROOT / "frontend" / "dist"))),
            demo_mode=env.get("DEMO_MODE", "false").strip().lower() in ("true", "1", "yes"),
        )
