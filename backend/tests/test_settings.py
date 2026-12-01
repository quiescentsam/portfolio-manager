from pathlib import Path

import pytest

from app.settings import Settings


def test_defaults_are_loopback_and_the_application_data_folder():
    from app.settings import default_data_dir

    s = Settings.from_env({})
    assert s.host == "127.0.0.1"
    assert s.port == 8000
    assert s.data_dir == default_data_dir({})
    assert s.data_dir.is_absolute()
    assert s.database_url == f"sqlite:///{s.data_dir.as_posix()}/portfolio.db"
    assert s.backup_dir == s.data_dir / "backups"
    assert s.scheduler_enabled is True


def test_non_loopback_host_is_refused():
    with pytest.raises(ValueError, match="127.0.0.1"):
        Settings.from_env({"HOST": "0.0.0.0"})


def test_localhost_name_is_refused_as_bind_address():
    # Bind address must be a literal loopback IP so nothing else can resolve to it.
    with pytest.raises(ValueError):
        Settings.from_env({"HOST": "localhost"})


def test_reads_data_dir_port_and_scheduler_from_env(tmp_path):
    s = Settings.from_env({"DATA_DIR": str(tmp_path), "PORT": "8123", "SCHEDULER_ENABLED": "false"})
    assert s.data_dir == tmp_path
    assert s.port == 8123
    assert s.scheduler_enabled is False
    assert s.database_url == f"sqlite:///{tmp_path}/portfolio.db"


def test_invalid_port_is_refused():
    with pytest.raises(ValueError, match="PORT"):
        Settings.from_env({"PORT": "99999"})
