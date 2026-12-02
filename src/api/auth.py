"""Explicit demo accounts; expiring JWTs and server-side role checks."""

import hmac
import os
from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

bearer = HTTPBearer(auto_error=False)


class Identity(BaseModel):
    username: str
    role: str


def secret() -> str:
    value = os.getenv("JWT_SECRET", "local-demo-secret-change-before-public-deployment")
    if os.getenv("DEMO_MODE", "true").lower() != "true" and len(value) < 32:
        raise RuntimeError("JWT_SECRET must have at least 32 characters")
    if os.getenv("DEMO_MODE", "true").lower() != "true" and value.startswith("local-demo"):
        raise RuntimeError("Set a private JWT_SECRET outside demo mode")
    return value


def login(username: str, password: str) -> str:
    expected = (
        os.getenv(f"{username.upper()}_PASSWORD", "pressline-demo")
        if username in {"viewer", "maintenance", "admin"}
        else "invalid-user-no-login"
    )
    if username not in {"viewer", "maintenance", "admin"} or not hmac.compare_digest(
        password.encode(), expected.encode()
    ):
        raise HTTPException(401, "Invalid credentials")
    return jwt.encode(
        {
            "sub": username,
            "role": username,
            "iss": "pressline-monitor",
            "exp": datetime.now(UTC) + timedelta(hours=2),
        },
        secret(),
        algorithm="HS256",
    )


def identity(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> Identity:
    try:
        if credentials is None:
            raise ValueError("Missing token")
        data = jwt.decode(
            credentials.credentials,
            secret(),
            algorithms=["HS256"],
            issuer="pressline-monitor",
            options={"require": ["exp", "sub", "role"]},
        )
        if data["role"] not in {"viewer", "maintenance", "admin"}:
            raise ValueError("Unknown role")
        return Identity(username=data["sub"], role=data["role"])
    except (jwt.InvalidTokenError, ValueError) as exc:
        raise HTTPException(
            401, "Invalid or expired token", headers={"WWW-Authenticate": "Bearer"}
        ) from exc
