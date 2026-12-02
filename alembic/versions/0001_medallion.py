"""Create medallion and application tables and dashboard views."""
from alembic import op
from sqlalchemy import text

from src.storage import metadata

revision = "0001"
down_revision = None


def upgrade():
    conn = op.get_bind()
    postgres = conn.dialect.name == "postgresql"
    if postgres:
        for schema in ("bronze", "silver", "gold", "app"):
            conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {schema}"))
    metadata.create_all(conn)
    for view, schema, name in (
        ("v_oee", "gold", "line_shift"), ("v_pareto", "gold", "pareto"),
        ("v_dies", "gold", "dies"), ("v_events", "silver", "events"),
        ("v_rejects", "silver", "rejects"), ("v_work_orders", "app", "work_orders"),
        ("v_audit", "app", "audit_log"), ("v_alerts", "app", "wear_alerts"),
    ):
        target = f"app.{view}" if postgres else view
        source = f"{schema}.{name}"
        prefix = "CREATE OR REPLACE VIEW" if postgres else "CREATE TEMP VIEW IF NOT EXISTS"
        conn.execute(text(f"{prefix} {target} AS SELECT * FROM {source}"))


def downgrade():
    raise RuntimeError("Destructive downgrade requires an explicit backup and migration plan")
