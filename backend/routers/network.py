"""Owner-scoped Network intelligence API endpoints."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query

from backend.config import DEFAULT_OWNER_ID
from backend.db import read_db
from backend.network.graph_service import get_network_overview, query_network

router = APIRouter(prefix="/api/network", tags=["network"])


@router.get("/overview")
def network_overview() -> dict[str, Any]:
    """Return sector expertise map, warm reconnect triggers, and entity-resolution audit log."""
    with read_db() as conn:
        return get_network_overview(conn, owner_id=DEFAULT_OWNER_ID)


@router.get("/query")
def network_query(
    mode: str = Query(default="company", pattern="^(company|competitor|executive|sector|search)$"),
    target: str = Query(default="", max_length=100),
) -> dict[str, Any]:
    """Run relationship intelligence queries across company, competitor, executive, sector, or free-text."""
    with read_db() as conn:
        return query_network(conn, owner_id=DEFAULT_OWNER_ID, mode=mode, target=target)
