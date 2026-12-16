"""Pydantic response schemas for FINN APIs."""
from __future__ import annotations

from typing import Any
from pydantic import BaseModel, Field


class RefreshRequest(BaseModel):
    tickers: list[str] | None = Field(default=None, max_length=25)


class HealthResponse(BaseModel):
    status: str
    db_mode: str
    snapshot_at: str
    counts: dict[str, int]
    live_sources_hint: str
