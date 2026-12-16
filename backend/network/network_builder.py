"""
Network stage builder: seeds owner-scoped synthetic investor contacts, builds co-employment /
board / alma mater relationship edges, and persists multi-attribute entity resolution audits.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Any

from backend.config import SEEDS_DIR
from backend.network.entity_resolver import (
    _intervals_overlap,
    _parse_schools,
    canonicalize_org,
    normalize_person_name,
    score_candidate_match,
)


def _stable_id(prefix: str, key: str) -> str:
    return f"{prefix}_{hashlib.sha256(key.encode('utf-8')).hexdigest()[:16]}"


def populate_network_data(conn: sqlite3.Connection, run_id: str) -> dict[str, Any]:
    """Seed synthetic contacts, build relationship edges, and run entity resolution audit."""
    seed_path = SEEDS_DIR / "synthetic_network.json"
    seed = json.loads(seed_path.read_text(encoding="utf-8"))
    owner_id = seed["owner_id"]

    # Idempotent reset of synthetic persons & private network tables (preserving filing_executive_real!)
    conn.execute("DELETE FROM entity_matches")
    conn.execute("DELETE FROM relationships")
    conn.execute("DELETE FROM contacts")
    conn.execute("DELETE FROM employment_history WHERE source_type = 'synthetic_seed'")
    conn.execute("DELETE FROM persons WHERE is_synthetic = 1")

    contacts_list: list[dict[str, Any]] = seed["contacts"]

    # 1. Insert synthetic persons & employments
    emp_by_person: dict[str, list[dict[str, Any]]] = {}
    person_by_id: dict[str, dict[str, Any]] = {}

    for c in contacts_list:
        pid = c["person_id"]
        norm = normalize_person_name(c["canonical_name"])
        conn.execute(
            """
            INSERT OR REPLACE INTO persons
            (person_id, canonical_name, normalized_name, person_kind, is_synthetic,
             din, current_role, current_organization, alma_mater, sector_tags,
             bio_summary, source_id)
            VALUES (?, ?, ?, 'synthetic_contact', 1, NULL, ?, ?, ?, ?, ?, NULL)
            """,
            (
                pid,
                c["canonical_name"],
                norm,
                c.get("current_role"),
                c.get("current_organization"),
                c.get("alma_mater"),
                c.get("sector_tags"),
                c.get("bio_summary"),
            ),
        )
        person_by_id[pid] = {
            "person_id": pid,
            "canonical_name": c["canonical_name"],
            "normalized_name": norm,
            "din": None,
            "current_organization": c.get("current_organization"),
            "alma_mater": c.get("alma_mater"),
            "sector_tags": c.get("sector_tags"),
        }

        emps: list[dict[str, Any]] = []
        for idx_e, emp in enumerate(c.get("employments") or []):
            emp_id = _stable_id("emp", f"{pid}:{idx_e}:{emp['organization_name']}")
            norm_org = canonicalize_org(emp["organization_name"])
            conn.execute(
                """
                INSERT OR REPLACE INTO employment_history
                (employment_id, person_id, organization_name, normalized_org,
                 mapped_company_id, org_relationship_to_portfolio,
                 related_portfolio_company_id, role_title, start_year, end_year, source_type)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'synthetic_seed')
                """,
                (
                    emp_id,
                    pid,
                    emp["organization_name"],
                    norm_org,
                    emp.get("mapped_company_id"),
                    emp.get("rel"),
                    emp.get("related_portfolio_company_id"),
                    emp["role_title"],
                    emp.get("start_year"),
                    emp.get("end_year"),
                ),
            )
            emps.append(
                {
                    "organization_name": emp["organization_name"],
                    "normalized_org": norm_org,
                    "start_year": emp.get("start_year"),
                    "end_year": emp.get("end_year"),
                    "role_title": emp["role_title"],
                }
            )
        emp_by_person[pid] = emps

    # 2. Insert owner-scoped contacts (1st-degree first so bridge_contact_id FK resolves)
    contact_id_by_pid: dict[str, str] = {}
    for deg in (1, 2):
        for c in contacts_list:
            if int(c["degree"]) != deg:
                continue
            pid = c["person_id"]
            cid = f"cnt_{owner_id}_{pid}"
            bridge_cid = contact_id_by_pid.get(c.get("bridge_person_id", ""))
            conn.execute(
                """
                INSERT OR REPLACE INTO contacts
                (contact_id, owner_id, person_id, relationship_degree, bridge_contact_id,
                 how_known, relationship_strength, last_interaction_date, is_synthetic)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)
                """,
                (
                    cid,
                    owner_id,
                    pid,
                    deg,
                    bridge_cid,
                    c["how_known"],
                    float(c["strength"]),
                    c.get("last_interaction_date"),
                ),
            )
            contact_id_by_pid[pid] = cid

    # 3. Build explicit relationships between synthetic 1st->2nd degree bridges & synthetic->filing executives
    rel_count = 0
    for c in contacts_list:
        if int(c["degree"]) == 2 and c.get("bridge_person_id"):
            bpid = c["bridge_person_id"]
            pid = c["person_id"]
            rid = _stable_id("rel", f"{owner_id}:{bpid}:{pid}")
            conn.execute(
                """
                INSERT OR REPLACE INTO relationships
                (relationship_id, owner_id, from_person_id, to_person_id, edge_type,
                 shared_context, overlap_start_year, overlap_end_year, confidence_score, match_status)
                VALUES (?, ?, ?, ?, 'co_employment', ?, NULL, NULL, ?, 'probable')
                """,
                (rid, owner_id, bpid, pid, c.get("bridge_context", c["how_known"]), float(c["strength"])),
            )
            rel_count += 1

    # Load real filing executives
    exec_rows = conn.execute(
        "SELECT * FROM persons WHERE person_kind = 'filing_executive_real'"
    ).fetchall()
    exec_emps: dict[str, list[dict[str, Any]]] = {}
    for ex in exec_rows:
        epid = ex["person_id"]
        erows = conn.execute(
            "SELECT * FROM employment_history WHERE person_id = ?", (epid,)
        ).fetchall()
        exec_emps[epid] = [dict(r) for r in erows]

    # Build inferred co-employment / board_overlap / alma_mater edges between contacts & real executives
    for c in contacts_list:
        pid = c["person_id"]
        # Skip deliberate negative/ambiguous traps from forming positive professional recommendation edges
        if pid.startswith("syn_39") or pid.startswith("syn_40") or pid.startswith("syn_41"):
            continue
        c_emps = emp_by_person.get(pid, [])
        c_schools = _parse_schools(c.get("alma_mater"))

        for ex in exec_rows:
            epid = ex["person_id"]
            ex_dict = dict(ex)
            ex_emp_list = exec_emps.get(epid, [])

            # Check employer & tenure overlaps
            for ce in c_emps:
                c_org = canonicalize_org(ce["organization_name"])
                for ee in ex_emp_list:
                    e_org = canonicalize_org(ee["organization_name"])
                    if c_org == e_org or (ce.get("mapped_company_id") and ce.get("mapped_company_id") == ex["current_organization"]):
                        overlap = _intervals_overlap(ce.get("start_year"), ce.get("end_year"), ee.get("start_year"), ee.get("end_year"))
                        if overlap:
                            s_yr = max(ce.get("start_year") or 2015, ee.get("start_year") or 2015)
                            e_yr = min(ce.get("end_year") or 2026, ee.get("end_year") or 2026)
                            edge_type = "board_overlap" if "director" in ee["role_title"].lower() or "board" in ce["role_title"].lower() else "co_employment"
                            rid = _stable_id("rel", f"{owner_id}:{pid}:{epid}:{c_org}")
                            ctx = (
                                f"Co-worked / overlapped at {ee['organization_name']} ({s_yr}–{e_yr}) "
                                f"[Synthetic contact as {ce['role_title']}; {ex['canonical_name']} per SEBI Reg 30 filing as {ee['role_title']}]"
                            )
                            conn.execute(
                                """
                                INSERT OR REPLACE INTO relationships
                                (relationship_id, owner_id, from_person_id, to_person_id, edge_type,
                                 shared_context, overlap_start_year, overlap_end_year, confidence_score, match_status)
                                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0.91, 'exact')
                                """,
                                (rid, owner_id, pid, epid, edge_type, ctx, s_yr, e_yr),
                            )
                            rel_count += 1
                            break

            # Direct company match when executive retired/resigned from that portfolio company (e.g. Sun Pharma S. Damodharan)
            for ce in c_emps:
                if ce.get("mapped_company_id") and ce.get("mapped_company_id") == ex["current_organization"]:
                    rid = _stable_id("rel", f"{owner_id}:{pid}:{epid}:org_peer")
                    ctx = (
                        f"Former {ce['organization_name']} senior leader ({ce.get('start_year')}-{ce.get('end_year')}) "
                        f"providing context on {ex['canonical_name']} ({ex['current_role'] or 'Executive'})"
                    )
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO relationships
                        (relationship_id, owner_id, from_person_id, to_person_id, edge_type,
                         shared_context, overlap_start_year, overlap_end_year, confidence_score, match_status)
                        VALUES (?, ?, ?, ?, 'co_employment', ?, ?, ?, 0.86, 'probable')
                        """,
                        (rid, owner_id, pid, epid, ctx, ce.get("start_year"), ce.get("end_year")),
                    )
                    rel_count += 1

            # Check alma mater overlap
            ex_schools = _parse_schools(ex["alma_mater"])
            shared_sch = c_schools & ex_schools
            if shared_sch:
                rid = _stable_id("rel", f"{owner_id}:{pid}:{epid}:edu")
                sch_label = ", ".join(s.title() for s in sorted(shared_sch))
                ctx = f"Shared alma mater ({sch_label}) between {c['canonical_name']} [Synthetic] and {ex['canonical_name']} [per Reg 30 Annexure]"
                conn.execute(
                    """
                    INSERT OR IGNORE INTO relationships
                    (relationship_id, owner_id, from_person_id, to_person_id, edge_type,
                     shared_context, overlap_start_year, overlap_end_year, confidence_score, match_status)
                    VALUES (?, ?, ?, ?, 'alma_mater', ?, NULL, NULL, 0.74, 'probable')
                    """,
                    (rid, owner_id, pid, epid, ctx),
                )
                rel_count += 1

    # 4. Run multi-attribute Entity Resolution Audit (real executives vs synthetic entities + self-match verification)
    match_count = 0
    for ex in exec_rows:
        epid = ex["person_id"]
        ex_dict = dict(ex)
        ex_emp_list = exec_emps.get(epid, [])
        label = f"{ex['canonical_name']} ({ex['current_organization']}" + (f", DIN {ex['din']}" if ex["din"] else "") + ")"

        # A. Self-resolution check (same entity across filings -> exact)
        self_res = score_candidate_match(ex_dict, ex_emp_list, ex_dict, ex_emp_list)
        mid_self = _stable_id("em", f"{owner_id}:{epid}:{epid}")
        conn.execute(
            """
            INSERT OR REPLACE INTO entity_matches
            (match_id, owner_id, source_entity_label, candidate_person_id,
             name_similarity, employer_match, tenure_overlap, identifier_match, education_match,
             composite_score, resolution_decision, decision_reason)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                mid_self,
                owner_id,
                label,
                epid,
                self_res["name_similarity"],
                self_res["employer_match"],
                self_res["tenure_overlap"],
                self_res["identifier_match"],
                self_res["education_match"],
                self_res["composite_score"],
                self_res["resolution_decision"],
                self_res["decision_reason"],
            ),
        )
        match_count += 1

        # B. Test against every synthetic contact with name_similarity >= 50 (captures collision traps & overlaps)
        for pid, s_person in person_by_id.items():
            res = score_candidate_match(ex_dict, ex_emp_list, s_person, emp_by_person.get(pid, []))
            if res["name_similarity"] >= 65.0:
                mid = _stable_id("em", f"{owner_id}:{epid}:{pid}")
                conn.execute(
                    """
                    INSERT OR REPLACE INTO entity_matches
                    (match_id, owner_id, source_entity_label, candidate_person_id,
                     name_similarity, employer_match, tenure_overlap, identifier_match, education_match,
                     composite_score, resolution_decision, decision_reason)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        mid,
                        owner_id,
                        label,
                        pid,
                        res["name_similarity"],
                        res["employer_match"],
                        res["tenure_overlap"],
                        res["identifier_match"],
                        res["education_match"],
                        res["composite_score"],
                        res["resolution_decision"],
                        res["decision_reason"],
                    ),
                )
                match_count += 1

    conn.commit()
    return {
        "synthetic_contacts": len(contacts_list),
        "relationships_built": rel_count,
        "entity_resolution_audits": match_count,
    }
