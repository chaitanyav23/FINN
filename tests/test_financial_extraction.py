"""Tests for Pull basis isolation, QoQ/YoY deltas, banking EBITDA N/A, and primary PDF provenance."""
from fastapi.testclient import TestClient

from api.index import app

tc = TestClient(app)


def test_kaynes_four_quarters_cash_quality_and_evidence():
    res = tc.get("/api/pull/KAYNES?basis=Consolidated")
    assert res.status_code == 200
    data = res.json()
    assert data["coverage_tier"] == "deep_verified"
    assert data["selected_basis"] == "Consolidated"
    assert len(data["quarterly_series"]) >= 4
    snap = data["snapshot_metrics"]
    assert snap["period_label"] == "Q2 FY27"
    assert snap["revenue"] == 9525.0
    assert snap["ebitda"] == 1256.0
    assert snap["pat"] == 398.0
    # Deterministic QoQ & YoY
    assert snap["revenue_yoy_pct"] == 4.4
    assert snap["revenue_qoq_pct"] == 0.7
    # Cash quality H1 FY27 negative OCF
    assert data["cash_quality"]["ocf"] == -2784.0
    assert data["cash_quality"]["cash_conversion_pct"] < 0
    # Evidence provenance check
    rev_fid = snap["fact_ids"]["revenue"]
    ev = tc.get(f"/api/pull/KAYNES/evidence/{rev_fid}?kind=fact")
    assert ev.status_code == 200
    ev_json = ev.json()
    assert ev_json["page_number"] == 23
    assert ev_json["original_pdf_url"].startswith("https://")
    assert "#page=23" in ev_json["original_pdf_url"]


def test_hdfcbank_banking_ebitda_na_and_basis_isolation():
    standalone = tc.get("/api/pull/HDFCBANK?basis=Standalone")
    assert standalone.status_code == 200
    s_data = standalone.json()
    assert s_data["ebitda_rule"]["status"] == "not_applicable"
    assert s_data["snapshot_metrics"]["nii"] == 346.2
    assert "ebitda" not in s_data["snapshot_metrics"]

    # Consolidated must NEVER silently mix in Standalone numbers
    consolidated = tc.get("/api/pull/HDFCBANK?basis=Consolidated")
    assert consolidated.status_code == 200
    c_data = consolidated.json()
    assert c_data["quarterly_series"] == []
    assert any("Consolidated" in n for n in c_data["missing_data_notes"])


def test_clean_science_basis_separation():
    cons = tc.get("/api/pull/CLEAN?basis=Consolidated").json()
    stnd = tc.get("/api/pull/CLEAN?basis=Standalone").json()
    assert cons["snapshot_metrics"]["revenue"] == 299.0
    assert stnd["snapshot_metrics"]["revenue"] == 233.0
