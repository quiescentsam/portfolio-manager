from pathlib import Path

import pytest

from app.settings import Settings, default_data_dir


def test_macos_uses_application_support():
    assert default_data_dir({}, system="darwin", home="/Users/alex") == Path(
        "/Users/alex/Library/Application Support/PortfolioManager"
    )


def test_linux_uses_xdg_data_home_or_local_share():
    assert default_data_dir({}, system="linux", home="/home/alex") == Path("/home/alex/.local/share/PortfolioManager")
    assert default_data_dir({"XDG_DATA_HOME": "/srv/data"}, system="linux", home="/home/alex") == Path(
        "/srv/data/PortfolioManager"
    )


def test_windows_uses_local_app_data():
    env = {"LOCALAPPDATA": r"C:\Users\alex\AppData\Local"}
    assert (
        default_data_dir(env, system="win32", home=r"C:\Users\alex")
        == Path(r"C:\Users\alex\AppData\Local") / "PortfolioManager"
    )


def test_the_database_and_backups_sit_inside_the_data_folder(tmp_path):
    s = Settings.from_env({"DATA_DIR": str(tmp_path)})
    assert s.data_dir == tmp_path
    assert s.database_url == f"sqlite:///{tmp_path.as_posix()}/portfolio.db"
    assert s.backup_dir == tmp_path / "backups"
    assert s.price_data_dir == tmp_path / "prices"


def test_the_default_location_does_not_depend_on_the_working_folder(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    a = Settings.from_env({})
    monkeypatch.chdir(Path(tmp_path).parent)
    b = Settings.from_env({})
    assert a.data_dir == b.data_dir
    assert a.data_dir.is_absolute()


def test_a_relative_data_dir_is_refused():
    with pytest.raises(ValueError, match="absolute"):
        Settings.from_env({"DATA_DIR": "data"})


def test_a_home_shortcut_is_expanded():
    s = Settings.from_env({"DATA_DIR": "~/PortfolioData"})
    assert s.data_dir == Path.home() / "PortfolioData"
