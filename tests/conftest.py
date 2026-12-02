import pytest

from src.storage import engine, initialize


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")
    monkeypatch.setenv("LAKE_DIR", str(tmp_path / "lake"))
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    engine.cache_clear()
    initialize()
    yield
    engine().dispose()
    engine.cache_clear()
