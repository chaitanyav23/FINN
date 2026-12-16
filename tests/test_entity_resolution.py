"""Tests for multi-attribute entity resolution, collision blocking, and 1st/2nd-degree network paths."""
from fastapi.testclient import TestClient

from api.index import app
from backend.network.entity_resolver import score_candidate_match

tc = TestClient(app)


def test_name_only_collision_never_merges():
    target = {
        "canonical_name": "Bharat Anand",
        "din": "02806475",
        "current_organization": "HDFCBANK",
        "alma_mater": "Jesus College, Cambridge; Hans Raj College, Delhi University",
        "sector_tags": "Banking & Financial Services",
    }
    target_emp = [{"organization_name": "Khaitan & Co", "start_year": 2005, "end_year": 2026}]

    collision = {
        "canonical_name": "Bharat Ananth",
        "din": None,
        "current_organization": "Ananth Cotton & Textile Mills",
        "alma_mater": "Gujarat University",
        "sector_tags": "Textiles",
    }
    collision_emp = [{"organization_name": "Ananth Cotton & Textile Mills", "start_year": 2010, "end_year": 2026}]

    res = score_candidate_match(target, target_emp, collision, collision_emp)
    assert res["name_similarity"] >= 85.0
    assert res["resolution_decision"] == "rejected"


def test_ambiguous_missing_dates_held_back():
    target = {"canonical_name": "Shanti Lal Jain", "din": "07692739", "sector_tags": "Banking & Financial Services"}
    target_emp = [{"organization_name": "Indian Bank", "start_year": 2021, "end_year": 2024}]
    ambig = {"canonical_name": "Shantilal Jain", "din": None, "sector_tags": "Banking & Financial Services"}
    ambig_emp = [{"organization_name": "Independent Practice", "start_year": None, "end_year": None}]

    res = score_candidate_match(target, target_emp, ambig, ambig_emp)
    assert res["resolution_decision"] == "ambiguous"


def test_network_queries_and_push_pull_integration():
    res = tc.get("/api/network/query?mode=executive&target=Anshula%20Kant").json()
    assert res["match_count"] >= 3
    assert any(m["relationship_degree"] == 2 and len(m["path_nodes"]) >= 3 for m in res["matches"])
    assert all(m["is_synthetic"] is True for m in res["matches"])

    # Verify Push HDFCBANK card receives embedded network enrichment
    d48 = tc.get("/api/push/digest?window=48h").json()
    hdfc = next(x for x in d48["priority_items"] if x["nse_ticker"] == "HDFCBANK")
    assert len(hdfc["network_matches"]) >= 2

    # Verify unknown query returns honest empty reason
    empty = tc.get("/api/network/query?mode=company&target=NONEXISTENT_CO_999").json()
    assert empty["match_count"] == 0
    assert empty["empty_reason"]
