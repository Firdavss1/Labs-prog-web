"""JWT для gateway."""

from __future__ import annotations

import os
import time

import jwt

SECRET = os.environ.get("JWT_SECRET", "lab10-secret-change-me")
ALG = "HS256"


def create_token(student_id: str, role: str = "student") -> str:
    return jwt.encode(
        {
            "sub": student_id,
            "role": role,
            "exp": int(time.time()) + 3600,
        },
        SECRET,
        algorithm=ALG,
    )


def decode_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, SECRET, algorithms=[ALG])
    except jwt.PyJWTError:
        return None
