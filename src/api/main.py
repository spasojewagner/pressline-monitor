"""Pressline Monitor REST API."""

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date
from typing import Annotated, Any

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import text

from src.api import queries
from src.api.assistant import answer
from src.api.auth import Identity, identity, login, secret
from src.maintenance.service import transition
from src.settings import plant
from src.storage import engine, initialize


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    secret()
    initialize()
    yield


app = FastAPI(title="Pressline Monitor", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173,http://localhost:8080").split(
        ","
    ),
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)
User = Annotated[Identity, Depends(identity)]


class Credentials(BaseModel):
    username: str = Field(max_length=100)
    password: str = Field(max_length=200)


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=1000)


def dates(start: date, end: date) -> None:
    if start > end or (end - start).days > 366:
        raise HTTPException(422, "Use an ordered date range of at most 366 days")


@app.get("/health")
def health() -> dict[str, str]:
    with engine().connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok"}


@app.post("/auth/token")
def token(body: Credentials) -> dict[str, str]:
    return {"access_token": login(body.username, body.password), "token_type": "bearer"}


@app.get("/lines")
def lines(user: User) -> list[dict[str, Any]]:
    return queries.lines()


@app.get("/lines/{line_id}/oee")
def line_oee(
    line_id: str,
    user: User,
    start: Annotated[date, Query(alias="from")] = date(2020, 1, 1),
    end: Annotated[date, Query(alias="to")] = date(2030, 1, 1),
) -> dict[str, Any]:
    if line_id not in {line["id"] for line in plant()["lines"]}:
        raise HTTPException(404, "Line not found")
    if start != date(2020, 1, 1) or end != date(2030, 1, 1):
        dates(start, end)
    rows = queries.read(
        "v_oee",
        "WHERE line = :line AND day BETWEEN :start AND :end ORDER BY day, shift",
        line=line_id,
        start=str(start),
        end=str(end),
    )
    return {"line": line_id, "summary": queries.summarize(rows), "trend": rows}


@app.get("/downtime/pareto")
def downtime(
    user: User,
    line: str | None = None,
    start: Annotated[date, Query(alias="from")] = date(2020, 1, 1),
    end: Annotated[date, Query(alias="to")] = date(2030, 1, 1),
) -> list[dict[str, Any]]:
    return queries.pareto_rows("downtime", line, str(start), str(end))


@app.get("/scrap/pareto")
def scrap(
    user: User,
    line: str | None = None,
    start: Annotated[date, Query(alias="from")] = date(2020, 1, 1),
    end: Annotated[date, Query(alias="to")] = date(2030, 1, 1),
) -> list[dict[str, Any]]:
    return queries.pareto_rows("scrap", line, str(start), str(end))


@app.get("/dies")
def dies(user: User) -> list[dict[str, Any]]:
    return queries.read("v_dies", "ORDER BY die_id")


@app.get("/dies/{die_id}/history")
def die_history(die_id: str, user: User) -> dict[str, Any]:
    import json

    if die_id not in {p["die_id"] for p in plant()["parts"]}:
        raise HTTPException(404, "Die not found")
    # Fixed JSON access differs by dialect; parse bounded stroke result on the server.
    rows = queries.read("v_events", "WHERE kind = :kind ORDER BY timestamp", kind="stroke")
    events = [
        json.loads(r["payload"]) if isinstance(r["payload"], str) else r["payload"] for r in rows
    ]
    matching = [e for e in events if e.get("die_id") == die_id]
    stride = max(1, len(matching) // 500)
    return {
        "die_id": die_id,
        "samples": matching[::stride][-500:],
        "alerts": queries.read("v_alerts", "WHERE die_id = :die ORDER BY timestamp", die=die_id),
    }


@app.get("/work-orders")
def work_orders(user: User) -> list[dict[str, Any]]:
    return queries.read("v_work_orders", "ORDER BY created_at DESC, id DESC")


@app.get("/work-orders/{order_id}/audit")
def order_audit(order_id: int, user: User) -> list[dict[str, Any]]:
    return queries.read("v_audit", "WHERE order_id = :id ORDER BY id", id=order_id)


@app.post("/work-orders/{order_id}/{action}")
def order_action(order_id: int, action: str, user: User) -> dict[str, Any]:
    try:
        return transition(order_id, action, user.username, user.role)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@app.get("/data-quality")
def data_quality(
    user: User,
    start: Annotated[date, Query(alias="from")] = date(2020, 1, 1),
    end: Annotated[date, Query(alias="to")] = date(2030, 1, 1),
) -> list[dict[str, Any]]:
    return queries.data_quality(str(start), str(end))


@app.post("/assistant")
def assistant(body: Question, user: User) -> dict[str, Any]:
    try:
        return answer(body.question)
    except (ValueError, KeyError, RuntimeError) as exc:
        raise HTTPException(502, "Assistant provider returned an unusable tool call") from exc
