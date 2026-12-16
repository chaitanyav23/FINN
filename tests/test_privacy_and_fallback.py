"""Tests for owner_id tenant isolation, private data boundaries, and graceful upstream failure fallback."""
from unittest.mock import patch

from fastapi.testclient import TestClient

from api.index import app
from backend.db import read_db
from backend.network.graph_service import query_network

tc = TestClient(app)


def test_owner_id_isolation_on_network_tables():
    with read_db() as conn:
        owner_res = query_network(conn, owner_id="investor_demo_01", mode="company", target="HDFCBANK")
        assert owner_res["match_count"] >= 1

        other_res = query_network(conn, owner_id="unauthorized_other_owner", mode="company", target="HDFCBANK")
        assert other_res["match_count"] == 0
        assert other_res["rejected_collisions"] == []


def test_public_endpoints_do_not_expose_private_contacts():
    port = tc.get("/api/portfolio").json()
    assert "contacts" not in port
    anom = tc.get("/api/push/anomalies").json()
    assert "contacts" not in anom


def test_graceful_fallback_when_live_sources_fail():
    with (
        patch("backend.routers.push.fetch_nse_official_rss", side_effect=RuntimeError("Simulated 403")),
        patch("backend.routers.push.fetch_yahoo_eod_bars", side_effect=TimeoutError("Simulated timeout")),
    ):
        r = tc.post("/api/push/refresh", json={"tickers": ["HDFCBANK"]})
        assert r.status_code == 200
        body = r.json()
        assert body["used_cached_fallback"] is True
        assert "snapshot" in body["status_message"].lower()

    # Core Push & Pull remain 100% functional
    assert tc.get("/api/push/digest?window=48h").status_code == 200
    assert tc.get("/api/pull/SUNPHARMA").status_code == 200
