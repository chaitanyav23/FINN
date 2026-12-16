"""FastAPI application assembly and health endpoint."""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.db import get_latest_snapshot_timestamp, read_db
from backend.routers.portfolio import router as portfolio_router
from backend.routers.push import router as push_router

app = FastAPI(
    title="FINN — Financial Investment Intelligence API",
    version="0.1.0",
    description="Modular monolith API powering FINN Push, Pull, and Network layers.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(portfolio_router)
app.include_router(push_router)

# Pull & Network routers registered dynamically as implemented in Milestones 3 & 4
try:
    from backend.routers.pull import router as pull_router

    app.include_router(pull_router)
except ImportError:
    pass

try:
    from backend.routers.network import router as network_router

    app.include_router(network_router)
except ImportError:
    pass


@app.get("/api/health")
def get_health() -> dict:
    """Operational and snapshot-freshness endpoint."""
    with read_db() as conn:
        snapshot_at = get_latest_snapshot_timestamp(conn)
        counts = {
            "companies": int(conn.execute("SELECT COUNT(*) FROM companies").fetchone()[0]),
            "portfolio_holdings": int(conn.execute("SELECT COUNT(*) FROM portfolio_holdings").fetchone()[0]),
            "market_observations": int(conn.execute("SELECT COUNT(*) FROM market_observations").fetchone()[0]),
            "announcements": int(conn.execute("SELECT COUNT(*) FROM announcements").fetchone()[0]),
            "financial_facts": int(conn.execute("SELECT COUNT(*) FROM financial_facts").fetchone()[0]),
            "management_commentary": int(conn.execute("SELECT COUNT(*) FROM management_commentary").fetchone()[0]),
            "synthetic_contacts": int(conn.execute("SELECT COUNT(*) FROM contacts WHERE is_synthetic = 1").fetchone()[0]),
        }
    return {
        "status": "ok",
        "db_mode": "sqlite_readonly_snapshot",
        "snapshot_at": snapshot_at,
        "counts": counts,
        "live_sources_hint": "Yahoo EOD + NSE official RSS best-effort with snapshot fallback.",
    }
