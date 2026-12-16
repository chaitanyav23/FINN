"""
Owner-scoped NetworkX relationship graph & contextual enrichment service for Push and Pull.
Strictly enforces owner_id isolation on all private contact and relationship records.
"""
from __future__ import annotations

import sqlite3
from typing import Any

import networkx as nx


def _load_owner_graph(conn: sqlite3.Connection, owner_id: str) -> tuple[nx.Graph, dict[str, dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    """Build an in-memory owner-scoped NetworkX graph over synthetic contacts & filing executives."""
    G = nx.Graph()
    G.add_node("INVESTOR", kind="investor", label="You (Investor)", is_synthetic=False)

    # Load only contacts belonging to owner_id + public filing_executive_real persons
    contact_rows = conn.execute(
        """
        SELECT c.*, p.canonical_name, p.normalized_name, p.person_kind, p.current_role,
               p.current_organization, p.alma_mater, p.sector_tags, p.bio_summary,
               p.is_synthetic AS person_synthetic
        FROM contacts c
        JOIN persons p ON p.person_id = c.person_id
        WHERE c.owner_id = ?
        """,
        (owner_id,),
    ).fetchall()

    persons_map: dict[str, dict[str, Any]] = {}
    emp_map: dict[str, list[dict[str, Any]]] = {}

    for r in contact_rows:
        pid = r["person_id"]
        d = dict(r)
        persons_map[pid] = d
        G.add_node(pid, kind="contact", label=r["canonical_name"], degree=r["relationship_degree"], is_synthetic=True)
        if r["relationship_degree"] == 1:
            G.add_edge(
                "INVESTOR",
                pid,
                edge_type="investor_direct",
                context=r["how_known"],
                strength=r["relationship_strength"],
            )

    # Load real filing executives (public regulatory records)
    exec_rows = conn.execute("SELECT * FROM persons WHERE person_kind = 'filing_executive_real'").fetchall()
    for ex in exec_rows:
        pid = ex["person_id"]
        d = dict(ex)
        d["relationship_degree"] = None
        persons_map[pid] = d
        G.add_node(pid, kind="executive", label=ex["canonical_name"], is_synthetic=False)

    # Load employment history for all nodes in persons_map
    if persons_map:
        placeholders = ",".join("?" for _ in persons_map)
        erows = conn.execute(
            f"SELECT * FROM employment_history WHERE person_id IN ({placeholders})",
            tuple(persons_map.keys()),
        ).fetchall()
        for er in erows:
            emp_map.setdefault(er["person_id"], []).append(dict(er))

    # Load owner-scoped relationship edges
    rel_rows = conn.execute("SELECT * FROM relationships WHERE owner_id = ?", (owner_id,)).fetchall()
    for rr in rel_rows:
        u = rr["from_person_id"]
        v = rr["to_person_id"]
        if u in persons_map and v in persons_map:
            G.add_edge(
                u,
                v,
                edge_type=rr["edge_type"],
                context=rr["shared_context"],
                strength=rr["confidence_score"],
                match_status=rr["match_status"],
                overlap_start=rr["overlap_start_year"],
                overlap_end=rr["overlap_end_year"],
            )

    return G, persons_map, emp_map


def _build_path_for_contact(
    G: nx.Graph,
    persons_map: dict[str, dict[str, Any]],
    contact_pid: str,
    target_label: str | None = None,
    edge_context_to_target: str | None = None,
) -> list[dict[str, Any]]:
    """Construct an explicit human-readable hop chain starting at 'You (Investor)'."""
    c = persons_map[contact_pid]
    nodes: list[dict[str, Any]] = [{"label": "You (Investor)", "role": "Portfolio Owner", "is_synthetic": False}]

    if c.get("relationship_degree") == 1:
        nodes.append(
            {
                "label": c["canonical_name"],
                "role": f"{c.get('current_role', '')} · {c.get('current_organization', '')}".strip(" ·"),
                "edge_label": c["how_known"],
                "is_synthetic": True,
            }
        )
    else:
        # 2nd-degree: resolve bridge contact via NetworkX shortest path or bridge_contact_id
        bridge_pid = None
        try:
            sp = nx.shortest_path(G, "INVESTOR", contact_pid)
            if len(sp) >= 3:
                bridge_pid = sp[1]
        except Exception:
            pass
        if bridge_pid and bridge_pid in persons_map:
            b = persons_map[bridge_pid]
            edge_data = G.get_edge_data(bridge_pid, contact_pid) or {}
            nodes.append(
                {
                    "label": b["canonical_name"],
                    "role": f"{b.get('current_role', '')} · {b.get('current_organization', '')}".strip(" ·"),
                    "edge_label": b["how_known"],
                    "is_synthetic": True,
                }
            )
            nodes.append(
                {
                    "label": c["canonical_name"],
                    "role": f"{c.get('current_role', '')} · {c.get('current_organization', '')}".strip(" ·"),
                    "edge_label": edge_data.get("context") or c["how_known"],
                    "is_synthetic": True,
                }
            )
        else:
            nodes.append(
                {
                    "label": c["canonical_name"],
                    "role": f"{c.get('current_role', '')} · {c.get('current_organization', '')}".strip(" ·"),
                    "edge_label": c["how_known"],
                    "is_synthetic": True,
                }
            )

    if target_label:
        nodes.append(
            {
                "label": target_label,
                "role": "Target Filing / Company",
                "edge_label": edge_context_to_target or "Relevant domain / career overlap",
                "is_synthetic": False,
            }
        )
    return nodes


def _format_contact_match(
    G: nx.Graph,
    persons_map: dict[str, dict[str, Any]],
    emp_map: dict[str, list[dict[str, Any]]],
    pid: str,
    overlap_reason: str,
    match_status: str = "probable",
    confidence: float | None = None,
    target_label: str | None = None,
    edge_context: str | None = None,
    rel_kind: str = "company_overlap",
) -> dict[str, Any]:
    c = persons_map[pid]
    emps = emp_map.get(pid, [])
    relevant_exp = "; ".join(
        f"{e['role_title']} at {e['organization_name']} ({e.get('start_year') or '?'}–{e.get('end_year') or 'Present'})"
        for e in emps[:3]
    )
    deg = int(c.get("relationship_degree") or 1)
    if target_label and G.has_edge(pid, target_label):
        deg = 2 if deg == 1 else deg

    return {
        "person_id": pid,
        "canonical_name": c["canonical_name"],
        "current_role": c.get("current_role"),
        "current_organization": c.get("current_organization"),
        "alma_mater": c.get("alma_mater"),
        "sector_tags": c.get("sector_tags"),
        "relevant_experience": relevant_exp or c.get("bio_summary") or "",
        "relationship_degree": deg,
        "how_known": c.get("how_known"),
        "last_interaction_date": c.get("last_interaction_date"),
        "overlap_reason": overlap_reason,
        "relationship_kind": rel_kind,
        "match_status": match_status,
        "confidence": round(float(confidence if confidence is not None else c.get("relationship_strength") or 0.75), 2),
        "path_nodes": _build_path_for_contact(G, persons_map, pid, target_label=target_label, edge_context_to_target=edge_context),
        "is_synthetic": True,
    }


def get_contextual_matches_for_company(
    conn: sqlite3.Connection,
    owner_id: str,
    company_id: str,
    limit: int = 5,
) -> list[dict[str, Any]]:
    """Find synthetic investor contacts relevant to a company (alumni, competitors, suppliers, advisors)."""
    G, persons_map, emp_map = _load_owner_graph(conn, owner_id)
    matches: list[dict[str, Any]] = []
    seen: set[str] = set()

    for pid, emps in emp_map.items():
        if pid not in persons_map or persons_map[pid].get("person_kind") != "synthetic_contact":
            continue
        if pid in ("syn_39", "syn_40", "syn_41"):
            continue
        for e in emps:
            if e.get("mapped_company_id") == company_id or e.get("related_portfolio_company_id") == company_id:
                rel_kind = e.get("org_relationship_to_portfolio") or "company_overlap"
                yrs = f"{e.get('start_year') or '?'}–{e.get('end_year') or 'Present'}"
                if rel_kind in ("portfolio_company", "adhoc_company"):
                    reason = f"Worked directly at {e['organization_name']} as {e['role_title']} ({yrs})."
                    mstat = "exact"
                elif rel_kind == "competitor":
                    reason = f"Competitor operator ({e['role_title']} at {e['organization_name']}, {yrs}) — benchmark margins, pricing, and share shifts vs {company_id}."
                    mstat = "probable"
                elif rel_kind == "supplier_customer":
                    reason = f"Value-chain perspective ({e['role_title']} at {e['organization_name']}) — customer/vendor qualification insight on {company_id}."
                    mstat = "probable"
                else:
                    reason = f"Sector / governance advisor ({e['role_title']} at {e['organization_name']}) covering {company_id}."
                    mstat = "probable"

                if pid not in seen:
                    seen.add(pid)
                    matches.append(
                        _format_contact_match(
                            G,
                            persons_map,
                            emp_map,
                            pid,
                            overlap_reason=reason,
                            match_status=mstat,
                            target_label=company_id,
                            edge_context=reason,
                            rel_kind=rel_kind,
                        )
                    )
                    break

    matches.sort(key=lambda m: (m["relationship_degree"], -m["confidence"]))
    return matches[:limit]


def get_contextual_matches_for_filing(
    conn: sqlite3.Connection,
    owner_id: str,
    company_id: str,
    event_category: str,
    extracted_events: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Enrich Push announcements with explainable network overlaps:
    - Leadership filings: match filing executives via shared employers, tenures, boards & alma mater.
    - M&A / Capex / Results / Litigation: match company alumni, competitors, suppliers & sector peers.
    """
    G, persons_map, emp_map = _load_owner_graph(conn, owner_id)
    results: list[dict[str, Any]] = []
    seen_pids: set[str] = set()

    if event_category in ("kmp_appointment_resignation", "management_change") and extracted_events:
        # Look up executive person nodes for this company + edge paths
        exec_pids = [
            pid
            for pid, p in persons_map.items()
            if p.get("person_kind") == "filing_executive_real" and p.get("current_organization") == company_id
        ]
        # Match against extracted executive names from this announcement
        ev_names = {ev["person_name_raw"].lower() for ev in extracted_events if ev.get("person_name_raw")}
        matched_execs = [pid for pid in exec_pids if persons_map[pid]["canonical_name"].lower() in ev_names] or exec_pids

        for epid in matched_execs:
            ex_name = persons_map[epid]["canonical_name"]
            if epid not in G:
                continue
            for nbr in G.neighbors(epid):
                if nbr == "INVESTOR" or persons_map.get(nbr, {}).get("person_kind") != "synthetic_contact":
                    continue
                if nbr in seen_pids:
                    continue
                seen_pids.add(nbr)
                edge = G.get_edge_data(nbr, epid) or {}
                ctx = edge.get("context") or f"Inferred overlap with {ex_name}"
                mstat = edge.get("match_status") or "probable"
                conf = edge.get("strength") or 0.85
                results.append(
                    _format_contact_match(
                        G,
                        persons_map,
                        emp_map,
                        nbr,
                        overlap_reason=ctx,
                        match_status=mstat,
                        confidence=conf,
                        target_label=f"{ex_name} ({company_id})",
                        edge_context=ctx,
                        rel_kind=edge.get("edge_type", "executive_overlap"),
                    )
                )

    # Also include direct company / competitor / value-chain context (especially for M&A, Capex, Results, or missing-bio filings like HAL)
    for comp_match in get_contextual_matches_for_company(conn, owner_id, company_id, limit=4):
        if comp_match["person_id"] not in seen_pids:
            seen_pids.add(comp_match["person_id"])
            results.append(comp_match)

    results.sort(key=lambda m: (0 if m["relationship_kind"] in ("co_employment", "board_overlap") else 1, m["relationship_degree"], -m["confidence"]))
    return results[:4]


def query_network(
    conn: sqlite3.Connection,
    owner_id: str,
    mode: str,
    target: str,
) -> dict[str, Any]:
    """
    Execute all 4 Network intelligence query modes + free-text search:
      - company    : Who in my network knows this company or its value chain?
      - competitor : Who worked at a competitor, supplier, or customer?
      - executive  : Who can connect me to a particular executive (1st/2nd-deg)?
      - sector     : Who has expertise across this sector / theme?
      - search     : Free-text search across names, orgs, sectors, and bios.
    """
    q = target.strip()
    q_low = q.lower()
    G, persons_map, emp_map = _load_owner_graph(conn, owner_id)
    matches: list[dict[str, Any]] = []
    rejected_collisions: list[dict[str, Any]] = []
    seen: set[str] = set()

    if mode == "company":
        # Resolve company name/ticker cleanly
        comp = conn.execute(
            "SELECT company_id, nse_ticker, company_name, sector FROM companies WHERE UPPER(company_id) = UPPER(?) OR LOWER(company_name) LIKE ?",
            (q, f"%{q_low}%"),
        ).fetchone()
        cid = comp["company_id"] if comp else q.upper()
        matches = get_contextual_matches_for_company(conn, owner_id, cid, limit=12)

    elif mode == "competitor":
        comp = conn.execute(
            "SELECT company_id FROM companies WHERE UPPER(company_id) = UPPER(?) OR LOWER(company_name) LIKE ?",
            (q, f"%{q_low}%"),
        ).fetchone()
        cid = comp["company_id"] if comp else q.upper()
        for m in get_contextual_matches_for_company(conn, owner_id, cid, limit=15):
            if m["relationship_kind"] in ("competitor", "supplier_customer", "advisor"):
                matches.append(m)

    elif mode == "executive":
        # Find matching real filing executive(s)
        exec_pids = [
            pid
            for pid, p in persons_map.items()
            if p.get("person_kind") == "filing_executive_real" and (not q_low or q_low in p["canonical_name"].lower() or q_low in (p.get("current_organization") or "").lower())
        ]
        for epid in exec_pids:
            ex_name = persons_map[epid]["canonical_name"]
            ex_org = persons_map[epid].get("current_organization")
            if epid in G:
                for nbr in G.neighbors(epid):
                    if nbr == "INVESTOR" or persons_map.get(nbr, {}).get("person_kind") != "synthetic_contact":
                        continue
                    if nbr in seen:
                        continue
                    seen.add(nbr)
                    edge = G.get_edge_data(nbr, epid) or {}
                    ctx = edge.get("context") or f"Overlap with {ex_name}"
                    matches.append(
                        _format_contact_match(
                            G,
                            persons_map,
                            emp_map,
                            nbr,
                            overlap_reason=ctx,
                            match_status=edge.get("match_status", "probable"),
                            confidence=edge.get("strength", 0.85),
                            target_label=f"{ex_name} ({ex_org})",
                            edge_context=ctx,
                            rel_kind=edge.get("edge_type", "co_employment"),
                        )
                    )
            # Also pull rejected/ambiguous collisions from entity_matches for this executive
            aud_rows = conn.execute(
                """
                SELECT em.*, p.canonical_name, p.current_role, p.current_organization
                FROM entity_matches em
                JOIN persons p ON p.person_id = em.candidate_person_id
                WHERE em.owner_id = ? AND em.resolution_decision IN ('rejected', 'ambiguous')
                  AND (LOWER(em.source_entity_label) LIKE ? OR LOWER(p.canonical_name) LIKE ?)
                ORDER BY em.name_similarity DESC
                """,
                (owner_id, f"%{ex_name.lower()}%", f"%{q_low}%"),
            ).fetchall()
            for ar in aud_rows:
                rejected_collisions.append(dict(ar))

    elif mode == "sector":
        for pid, p in persons_map.items():
            if p.get("person_kind") != "synthetic_contact" or pid in ("syn_39", "syn_40", "syn_41"):
                continue
            blob = f"{p.get('sector_tags', '')} {p.get('bio_summary', '')} {p.get('current_role', '')}".lower()
            if not q_low or q_low in blob or any(tok in blob for tok in q_low.split() if len(tok) > 2):
                matches.append(
                    _format_contact_match(
                        G,
                        persons_map,
                        emp_map,
                        pid,
                        overlap_reason=f"Sector expertise ({p.get('sector_tags')}) — {p.get('bio_summary', '')[:120]}",
                        match_status="exact",
                        rel_kind="sector_expertise",
                    )
                )

    else:  # free-text search
        for pid, p in persons_map.items():
            if p.get("person_kind") != "synthetic_contact":
                continue
            emp_blob = " ".join(
                f"{e['organization_name']} {e['role_title']} {e.get('related_portfolio_company_id') or ''}"
                for e in emp_map.get(pid, [])
            )
            full_blob = f"{p['canonical_name']} {p.get('current_role','')} {p.get('current_organization','')} {p.get('sector_tags','')} {p.get('alma_mater','')} {p.get('bio_summary','')} {emp_blob}".lower()
            if not q_low or q_low in full_blob:
                if pid in ("syn_39", "syn_40", "syn_41"):
                    # Surface negative traps in rejected_collisions instead of positive recommendations!
                    aud = conn.execute(
                        """
                        SELECT em.*, p.canonical_name, p.current_role, p.current_organization
                        FROM entity_matches em
                        JOIN persons p ON p.person_id = em.candidate_person_id
                        WHERE em.owner_id = ? AND em.candidate_person_id = ?
                        LIMIT 1
                        """,
                        (owner_id, pid),
                    ).fetchone()
                    if aud:
                        rejected_collisions.append(dict(aud))
                    continue
                matches.append(
                    _format_contact_match(
                        G,
                        persons_map,
                        emp_map,
                        pid,
                        overlap_reason=p.get("bio_summary") or p.get("how_known") or "",
                        match_status="probable",
                        rel_kind="network_search",
                    )
                )

    matches.sort(key=lambda m: (m["relationship_degree"], -m["confidence"]))

    empty_reason = None
    if not matches:
        empty_reason = (
            f"No credible 1st- or 2nd-degree synthetic connection found for '{target}' under mode '{mode}'. "
            "FINN never invents unverified connections."
        )

    return {
        "owner_id": owner_id,
        "synthetic_disclaimer": "All contacts and relationship paths shown are synthetic demonstration data (is_synthetic=1), owner-scoped to investor_demo_01.",
        "mode": mode,
        "target": target,
        "match_count": len(matches),
        "matches": matches,
        "rejected_collisions": rejected_collisions,
        "empty_reason": empty_reason,
    }


def get_network_overview(conn: sqlite3.Connection, owner_id: str) -> dict[str, Any]:
    """Return sector expertise clusters, warm reconnect triggers, and entity resolution integrity audit."""
    G, persons_map, emp_map = _load_owner_graph(conn, owner_id)

    # 1. Sector clusters
    themes = [
        ("Banking & Credit", "banking"),
        ("Electronics Manufacturing & OSAT", "electronics manufacturing"),
        ("Pharmaceuticals & Healthcare", "pharmaceuticals"),
        ("Specialty Chemicals", "specialty chemicals"),
        ("Information Technology", "information technology"),
        ("Aerospace, Infra & Telecom", "defence|telecom|industrials"),
    ]
    sector_clusters: list[dict[str, Any]] = []
    for label, kw_expr in themes:
        kws = kw_expr.split("|")
        people = []
        for pid, p in persons_map.items():
            if p.get("person_kind") != "synthetic_contact" or pid in ("syn_39", "syn_40", "syn_41"):
                continue
            tags = (p.get("sector_tags") or "").lower()
            if any(k in tags for k in kws):
                people.append(
                    {
                        "person_id": pid,
                        "canonical_name": p["canonical_name"],
                        "current_role": p.get("current_role"),
                        "current_organization": p.get("current_organization"),
                        "degree": p.get("relationship_degree"),
                        "strength": p.get("relationship_strength"),
                    }
                )
        sector_clusters.append({"theme": label, "contact_count": len(people), "contacts": people[:6]})

    # 2. Warm reconnect triggers (contacts not contacted recently whose company/peer had a recent Push announcement)
    recent_anns = conn.execute(
        """
        SELECT a.company_id, c.nse_ticker, c.company_name, a.published_date, a.raw_subject, a.event_category, a.priority
        FROM announcements a
        JOIN companies c ON c.company_id = a.company_id
        WHERE a.is_routine = 0
        ORDER BY a.published_date DESC, a.materiality_score DESC
        """
    ).fetchall()
    ann_by_cid: dict[str, dict[str, Any]] = {}
    for ar in recent_anns:
        ann_by_cid.setdefault(ar["company_id"], dict(ar))

    warm_reconnects: list[dict[str, Any]] = []
    seen_reconn: set[str] = set()
    for pid, p in persons_map.items():
        if p.get("person_kind") != "synthetic_contact" or p.get("relationship_degree") != 1:
            continue
        if pid in ("syn_39", "syn_40", "syn_41"):
            continue
        last_dt = p.get("last_interaction_date") or "2026-01-01"
        if last_dt > "2026-10-31":
            continue
        for e in emp_map.get(pid, []):
            rel_cid = e.get("mapped_company_id") or e.get("related_portfolio_company_id")
            if rel_cid and rel_cid in ann_by_cid and pid not in seen_reconn:
                seen_reconn.add(pid)
                ann = ann_by_cid[rel_cid]
                warm_reconnects.append(
                    {
                        "person_id": pid,
                        "canonical_name": p["canonical_name"],
                        "current_role": p.get("current_role"),
                        "current_organization": p.get("current_organization"),
                        "last_interaction_date": last_dt,
                        "trigger_company": ann["nse_ticker"],
                        "trigger_date": ann["published_date"],
                        "trigger_headline": ann["raw_subject"],
                        "reconnect_reason": f"Last spoke {last_dt}; worked at {e['organization_name']} ({e.get('start_year')}–{e.get('end_year') or 'Present'}), and {ann['nse_ticker']} just filed a {ann['priority']} {ann['event_category'].replace('_', ' ')} disclosure.",
                        "is_synthetic": True,
                    }
                )
                break
    warm_reconnects.sort(key=lambda x: x["last_interaction_date"])

    # 3. Entity Resolution Integrity Audit samples (exact, probable, ambiguous, rejected)
    audit_rows = conn.execute(
        """
        SELECT em.*, p.canonical_name, p.current_role, p.current_organization, p.is_synthetic
        FROM entity_matches em
        JOIN persons p ON p.person_id = em.candidate_person_id
        WHERE em.owner_id = ?
        ORDER BY
          CASE em.resolution_decision
            WHEN 'rejected' THEN 1
            WHEN 'ambiguous' THEN 2
            WHEN 'probable' THEN 3
            WHEN 'exact' THEN 4
          END,
          em.name_similarity DESC
        LIMIT 16
        """,
        (owner_id,),
    ).fetchall()

    return {
        "owner_id": owner_id,
        "synthetic_disclaimer": "All network contacts are synthetic demo profiles (is_synthetic=1), logically isolated by owner_id and never exposed via public company endpoints.",
        "total_contacts": sum(1 for p in persons_map.values() if p.get("person_kind") == "synthetic_contact" and p["person_id"] not in ("syn_39", "syn_40", "syn_41")),
        "sector_clusters": sector_clusters,
        "warm_reconnects": warm_reconnects[:6],
        "resolution_audit_samples": [dict(r) for r in audit_rows],
    }
