import pytest
from sqlalchemy import insert

from src.api.assistant import answer, execute_tool
from src.storage import dies, engine, metrics, pareto


@pytest.fixture
def assistant_data(db, monkeypatch):
    monkeypatch.setenv("ASSISTANT_PROVIDER", "mock")
    with engine().begin() as conn:
        for line, good in [("L1", 90), ("L2", 50), ("L3", 80)]:
            conn.execute(
                insert(metrics).values(
                    line=line,
                    day="2026-11-30",
                    shift="A",
                    planned_s=100,
                    run_s=100,
                    ideal_s=100,
                    good=good,
                    scrap=100 - good,
                    breakdowns=1,
                    repair_s=10,
                    oee=good / 100,
                )
            )
        conn.execute(
            insert(pareto).values(
                line="L2", day="2026-11-30", kind="downtime", reason="MATERIAL_SHORTAGE", value=42
            )
        )
        conn.execute(
            insert(dies),
            [
                {"die_id": "D100", "forecast_at": "2026-12-02T00:00:00Z", "wear_alert": 0},
                {"die_id": "D200", "forecast_at": "2026-12-10T00:00:00Z", "wear_alert": 0},
                {"die_id": "D300", "forecast_at": "2026-12-10T00:00:00Z", "wear_alert": 1},
            ],
        )


def test_lowest_oee_is_grounded(assistant_data):
    result = answer("Which line had the lowest OEE last week and why?")
    assert result["tools"][0]["name"] == "lowest_oee"
    data = result["tools"][0]["result"]
    assert data["lowest"]["line"] == "L2"
    assert data["lowest"]["oee"] == 0.5
    assert "50.0%" in result["answer"]
    assert "material shortage" in result["answer"]
    assert data["downtime_seconds"][0]["value"] == 42


def test_due_dies_use_observation_date(assistant_data):
    result = answer("Which dies need maintenance in the next 3 days?")
    data = result["tools"][0]["result"]
    assert data["horizon"] == "2026-12-03"
    assert {d["die_id"] for d in data["dies"]} == {"D100", "D300"}
    assert "D200" not in result["answer"]


def test_no_arbitrary_sql_tool(assistant_data):
    with pytest.raises(ValueError, match="allow-listed"):
        execute_tool("DROP TABLE app.work_orders")


def test_quality_tool_is_read_only(assistant_data):
    result = answer("Explain data quality rejects")
    assert result["tools"][0]["name"] == "data_quality"
    assert result["tools"][0]["result"]["as_of"] == "2026-11-30"
