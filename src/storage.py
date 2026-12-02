"""SQLAlchemy Core tables with real PostgreSQL medallion schemas.

SQLite attached databases are a local/testing convenience only. Production and
Compose use PostgreSQL; migrations own schema creation there.
"""

from functools import lru_cache
from pathlib import Path
from sqlite3 import Connection as SQLiteConnection
from typing import Any

from sqlalchemy import (
    JSON,
    Column,
    Float,
    Integer,
    LargeBinary,
    MetaData,
    String,
    Table,
    UniqueConstraint,
    create_engine,
    event,
    inspect,
    text,
)
from sqlalchemy.engine import Engine

from src.settings import database_url

metadata = MetaData()


def table(name: str, schema: str, *columns: Any, **kwargs: Any) -> Table:
    return Table(name, metadata, *columns, schema=schema, **kwargs)


bronze = table(
    "events",
    "bronze",
    Column("id", Integer, primary_key=True),
    Column("topic", String, nullable=False),
    Column("payload", LargeBinary, nullable=False),
    Column("received_at", String, nullable=False),
    Column("lake_written", Integer, nullable=False, default=0),
)
silver = table(
    "events",
    "silver",
    Column("id", Integer, primary_key=True),
    Column("bronze_id", Integer, unique=True),
    Column("message_id", String),
    Column("line", String, index=True),
    Column("timestamp", String, index=True),
    Column("kind", String),
    Column("payload", JSON),
    UniqueConstraint("message_id", "line", "timestamp"),
)
rejects = table(
    "rejects",
    "silver",
    Column("id", Integer, primary_key=True),
    Column("bronze_id", Integer, unique=True),
    Column("line", String),
    Column("day", String),
    Column("rule_id", String),
    Column("detail", String),
)
watermarks = table(
    "watermarks",
    "app",
    Column("name", String, primary_key=True),
    Column("value", Integer, nullable=False),
)
metrics = table(
    "line_shift",
    "gold",
    Column("id", Integer, primary_key=True),
    Column("line", String, index=True),
    Column("day", String, index=True),
    Column("shift", String),
    Column("planned_s", Float),
    Column("run_s", Float),
    Column("ideal_s", Float),
    Column("good", Integer),
    Column("scrap", Integer),
    Column("availability", Float),
    Column("performance", Float),
    Column("quality", Float),
    Column("oee", Float),
    Column("breakdowns", Integer),
    Column("repair_s", Float),
    Column("mtbf_s", Float),
    Column("mttr_s", Float),
    UniqueConstraint("line", "day", "shift"),
)
pareto = table(
    "pareto",
    "gold",
    Column("id", Integer, primary_key=True),
    Column("line", String),
    Column("day", String),
    Column("kind", String),
    Column("reason", String),
    Column("value", Float),
)
dies = table(
    "dies",
    "gold",
    Column("die_id", String, primary_key=True),
    Column("part_no", String),
    Column("line", String),
    Column("stroke_limit", Integer),
    Column("total_strokes", Integer),
    Column("since_maintenance", Integer),
    Column("remaining_pct", Float),
    Column("forecast_at", String),
    Column("wear_alert", Integer),
    Column("last_seen", String),
)
alerts = table(
    "wear_alerts",
    "app",
    Column("id", Integer, primary_key=True),
    Column("die_id", String),
    Column("episode", Integer),
    Column("timestamp", String),
    Column("stroke_counter", Integer),
    Column("score", Float),
    UniqueConstraint("die_id", "episode"),
)
orders = table(
    "work_orders",
    "app",
    Column("id", Integer, primary_key=True),
    Column("die_id", String),
    Column("trigger_key", String, unique=True),
    Column("reason", String),
    Column("status", String),
    Column("created_at", String),
    Column("updated_at", String),
    Column("closed_counter", Integer),
)
audit = table(
    "audit_log",
    "app",
    Column("id", Integer, primary_key=True),
    Column("order_id", Integer),
    Column("actor", String),
    Column("from_status", String),
    Column("to_status", String),
    Column("timestamp", String),
)


VIEW_SOURCES = (
    ("v_oee", "gold", "line_shift"),
    ("v_pareto", "gold", "pareto"),
    ("v_dies", "gold", "dies"),
    ("v_events", "silver", "events"),
    ("v_rejects", "silver", "rejects"),
    ("v_work_orders", "app", "work_orders"),
    ("v_audit", "app", "audit_log"),
    ("v_alerts", "app", "wear_alerts"),
)


@lru_cache
def engine() -> Engine:
    url = database_url()
    if url.startswith("sqlite"):
        result = create_engine(url, connect_args={"check_same_thread": False})
        directory = Path(str(result.url.database)).parent

        @event.listens_for(result, "connect")
        def attach(connection: SQLiteConnection, record: Any) -> None:
            for schema in ("bronze", "silver", "gold", "app"):
                filename = str(directory / f"{Path(str(result.url.database)).stem}-{schema}.db")
                connection.execute(f"ATTACH DATABASE ? AS {schema}", (filename,))
            for view, schema, name in VIEW_SOURCES:
                connection.execute(f"CREATE TEMP VIEW {view} AS SELECT * FROM {schema}.{name}")

        return result
    return create_engine(url, pool_pre_ping=True)


def qualified(schema: str, name: str) -> str:
    if engine().dialect.name == "sqlite" and name.startswith("v_"):
        return name
    return f"{schema}.{name}"


def initialize() -> None:
    with engine().begin() as conn:
        if engine().dialect.name == "postgresql":
            for schema in ("bronze", "silver", "gold", "app"):
                conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {schema}"))
        metadata.create_all(conn)
        # Dashboard and assistant queries use these views only.
        for view, schema, name in (
            ("v_oee", "gold", "line_shift"),
            ("v_pareto", "gold", "pareto"),
            ("v_dies", "gold", "dies"),
            ("v_events", "silver", "events"),
            ("v_rejects", "silver", "rejects"),
            ("v_work_orders", "app", "work_orders"),
            ("v_audit", "app", "audit_log"),
            ("v_alerts", "app", "wear_alerts"),
        ):
            target = qualified("app", view)
            source = qualified(schema, name)
            if engine().dialect.name == "postgresql" and inspect(conn).has_table(
                view, schema="app"
            ):
                continue
            prefix = (
                "CREATE TEMP VIEW IF NOT EXISTS"
                if engine().dialect.name == "sqlite"
                else "CREATE OR REPLACE VIEW"
            )
            conn.execute(text(f"{prefix} {target} AS SELECT * FROM {source}"))
