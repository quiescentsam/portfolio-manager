"""Configuration from environment variables. Defaults are safe for a single local user.

The bind address is fixed to the IPv4 loopback address. Any other value is refused
at startup, so the app cannot be reached from another machine by configuration mistake.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

LOOPBACK = "127.0.0.1"
REPO_ROOT = Path(__file__).resolve().parents[2]
APP_NAME = "PortfolioManager"


def default_data_dir(env: Mapping[str, str], system: str | None = None, home: str | Path | None = None) -> Path:
    """The per-user application-data folder for this operating system. Kept outside the repository."""
    system = sys.platform if system is None else system
    home = Path.home() if home is None else Path(home)
    if system == "darwin":
        return home / "Library" / "Application Support" / APP_NAME
    if system.startswith("win"):
        base = env.get("LOCALAPPDATA") or env.get("APPDATA") or str(home / "AppData" / "Local")
        return Path(base) / APP_NAME
    base = env.get("XDG_DATA_HOME") or str(home / ".local" / "share")
    return Path(base) / APP_NAME


def _absolute_path(value: str, name: str) -> Path:
    path = Path(value).expanduser()
    if not path.is_absolute():
        raise ValueError(f"{name} must be an absolute path (got {value!r})")
    return path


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
        return f"sqlite:///{self.data_dir.as_posix()}/portfolio.db"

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

        data_dir = (
            _absolute_path(env["DATA_DIR"].strip(), "DATA_DIR")
            if env.get("DATA_DIR", "").strip()
            else default_data_dir(env)
        )
        price_dir = (
            _absolute_path(env["PRICE_DATA_DIR"].strip(), "PRICE_DATA_DIR")
            if env.get("PRICE_DATA_DIR", "").strip()
            else data_dir / "prices"
        )

        return cls(
            host=host,
            port=port,
            data_dir=data_dir,
            price_data_dir=price_dir,
            decision_service_url=env.get("DECISION_SERVICE_URL", "").strip(),
            scheduler_enabled=env.get("SCHEDULER_ENABLED", "true").strip().lower() in ("true", "1", "yes"),
            scheduler_interval_seconds=int(env.get("SCHEDULER_INTERVAL_SECONDS", "3600")),
            frontend_dist=Path(env.get("FRONTEND_DIST", str(REPO_ROOT / "frontend" / "dist"))),
            demo_mode=env.get("DEMO_MODE", "false").strip().lower() in ("true", "1", "yes"),
        )
