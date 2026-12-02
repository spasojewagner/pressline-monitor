"""Ordered validation: each rejected row receives its first failing rule."""

import json
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError

from src.settings import plant
from src.simulator.engine import DEFECTS, REASONS


class BaseEvent(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    message_id: str = Field(min_length=1)
    timestamp: str
    line: str


class Stroke(BaseEvent):
    kind: Literal["stroke"]
    die_id: str
    part_no: str
    stroke_counter: int
    strokes_since_sharpening: int
    episode: int
    stroke_count: int
    tonnage_kN: float
    cycle_time_s: float
    vibration_mm_s: float


class State(BaseEvent):
    kind: Literal["state"]
    state: Literal["RUNNING", "IDLE", "DOWN"]
    reason: str | None


class Quality(BaseEvent):
    kind: Literal["quality"]
    die_id: str
    part_no: str
    good_count: int
    scrap_count: int
    defect_code: str | None


event_type: Any = Stroke | State | Quality
adapter: TypeAdapter[Stroke | State | Quality] = TypeAdapter(
    event_type, config=ConfigDict(strict=True)
)


def validate(raw: bytes, now: datetime | None = None) -> tuple[dict[str, Any] | None, str, str]:
    try:
        obj = adapter.validate_python(json.loads(raw))
    except (ValueError, ValidationError, UnicodeDecodeError) as exc:
        return None, "R01", str(exc)[:300]
    event = obj.model_dump()
    if isinstance(obj, Stroke):
        if not (
            0 < obj.tonnage_kN <= 20000
            and 0 < obj.cycle_time_s <= 300
            and 0 <= obj.vibration_mm_s <= 50
            and obj.stroke_count > 0
            and obj.stroke_counter >= obj.stroke_count
            and obj.strokes_since_sharpening >= obj.stroke_count
            and obj.episode >= 0
        ):
            return None, "R02", "Stroke value outside physical range"
    if isinstance(obj, Quality):
        if (
            obj.good_count < 0
            or obj.scrap_count < 0
            or obj.good_count + obj.scrap_count <= 0
            or (obj.scrap_count > 0 and obj.defect_code not in DEFECTS)
            or (obj.scrap_count == 0 and obj.defect_code is not None)
        ):
            return None, "R02", "Invalid quality counts or defect"
    if isinstance(obj, State):
        if (obj.state == "RUNNING" and obj.reason is not None) or (
            obj.state != "RUNNING" and obj.reason not in REASONS
        ):
            return None, "R02", "Invalid state/reason combination"
    lines = {line["id"]: line for line in plant()["lines"]}
    parts = {p["part_no"]: p for p in plant()["parts"]}
    if obj.line not in lines:
        return None, "R03", "Unknown line"
    if isinstance(obj, Stroke | Quality):
        if (
            obj.part_no not in lines[obj.line]["parts"]
            or obj.part_no not in parts
            or parts[obj.part_no]["die_id"] != obj.die_id
        ):
            return None, "R03", "Unknown or mismatched die/part/line"
    try:
        ts = datetime.fromisoformat(obj.timestamp)
        if ts.tzinfo is None or not (
            datetime(2020, 1, 1, tzinfo=UTC)
            <= ts
            <= (now or datetime.now(UTC)) + timedelta(minutes=5)
        ):
            raise ValueError("Timestamp outside accepted window")
        event["timestamp"] = ts.astimezone(UTC).isoformat()
    except ValueError as exc:
        return None, "R04", str(exc)
    return event, "", ""
