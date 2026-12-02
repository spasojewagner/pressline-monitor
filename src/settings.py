"""Environment and immutable plant configuration."""

import os
from functools import lru_cache
from importlib.resources import files
from pathlib import Path
from typing import Any

import yaml


@lru_cache
def plant() -> dict[str, Any]:
    return dict(yaml.safe_load(files("config").joinpath("plant.yaml").read_text()))


def data_dir() -> Path:
    path = Path(os.getenv("DATA_DIR", "data"))
    path.mkdir(parents=True, exist_ok=True)
    return path


def database_url() -> str:
    return os.getenv("DATABASE_URL", f"sqlite:///{data_dir() / 'pressline.db'}")
