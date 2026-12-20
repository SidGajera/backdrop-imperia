from collections.abc import Generator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine


@pytest.fixture()
def temp_sqlite_url(tmp_path: Path) -> str:
    db_file = tmp_path / "test_backdrop.db"
    return f"sqlite:///{db_file.as_posix()}"


@pytest.fixture()
def sqlite_engine(temp_sqlite_url: str) -> Generator[Engine, None, None]:
    engine = create_engine(temp_sqlite_url, future=True)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture()
def alembic_config(temp_sqlite_url: str) -> Config:
    api_dir = Path(__file__).resolve().parent.parent
    cfg = Config(str(api_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(api_dir / "alembic"))
    cfg.set_main_option("sqlalchemy.url", temp_sqlite_url)
    return cfg


def run_upgrade_head(alembic_config: Config) -> None:
    command.upgrade(alembic_config, "head")
