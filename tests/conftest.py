import os

import pytest
from sqlalchemy import text

from src.storage import engine, initialize, metadata


@pytest.fixture
def db(tmp_path, monkeypatch):
    test_url = os.getenv("TEST_POSTGRES_URL")
    if test_url and not test_url.split("?")[0].endswith("_test"):
        raise RuntimeError("TEST_POSTGRES_URL must name a dedicated database ending in _test")
    monkeypatch.setenv("DATABASE_URL", test_url or f"sqlite:///{tmp_path / 'test.db'}")
    monkeypatch.setenv("LAKE_DIR", str(tmp_path / "lake"))
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    engine.cache_clear()
    initialize()
    if test_url:
        names = ", ".join(f"{table.schema}.{table.name}" for table in metadata.sorted_tables)
        with engine().begin() as conn:
            conn.execute(text(f"TRUNCATE {names} RESTART IDENTITY CASCADE"))
    yield
    engine().dispose()
    engine.cache_clear()
