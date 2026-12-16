"""Pull layer endpoints: primary-source company research, citations, and generalized live NSE lookup."""
from __future__ import annotations

import json
import re
import sqlite3
import tempfile
from pathlib import Path
from typing import Any

import httpx
from fastapi import APIRouter, HTTPException, Query

from backend.config import DEFAULT_OWNER_ID, HTTP_TIMEOUT_SEC, USER_AGENT
from backend.db import get_latest_snapshot_timestamp, get_live_cache_connection, read_db
from backend.extraction.live_sources import (
    discover_primary_document_links,
    download_primary_pdf,
    fetch_yahoo_eod_bars,
    now_ist_iso,
)
from backend.extraction.market_math import compute_eod_metrics
from backend.extraction.pull_parser import (
    chunk_transcript_and_extract_commentary,
    extract_financials_from_primary_pdf,
)

router = APIRouter(prefix="/api/pull", tags=["pull"])
TICKER_RE = re.compile(r"^[A-Z0-9&-]{1,20}$")


def _safe_company_network(conn: sqlite3.Connection, owner_id: str, company_id: str) -> list[dict[str, Any]]:
    try:
        from backend.network.graph_service import get_contextual_matches_for_company

        return get_contextual_matches_for_company(conn, owner_id=owner_id, company_id=company_id)
    except ImportError:
        return []


def _compute_deltas(series: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Compute QoQ and YoY deltas strictly within a single sorted quarterly series (same basis!)."""
    by_period = {row["period_label"]: row for row in series}
    out: list[dict[str, Any]] = []
    for idx, row in enumerate(series):
        item = dict(row)
        # Compute QoQ % against prior quarter in chronological order (only 3-month quarters)
        if idx > 0 and item.get("duration_months") == 3 and series[idx - 1].get("duration_months") == 3:
            prev = series[idx - 1]
            for m in ("revenue", "ebitda", "pbt", "pat", "nii", "total_income", "ppop"):
                v_cur = item.get(m)
                v_prv = prev.get(m)
                if v_cur is not None and v_prv is not None and abs(v_prv) > 1e-6:
                    item[f"{m}_qoq_pct"] = round(((v_cur - v_prv) / abs(v_prv)) * 100.0, 1)

        # Compute YoY % against same quarter last year (e.g., Q2 FY27 vs Q2 FY26)
        pl = str(item.get("period_label", ""))
        m_q = re.match(r"^(Q[1-4])\s+FY(\d{2})$", pl)
        if m_q:
            prev_fy = f"{m_q.group(1)} FY{int(m_q.group(2)) - 1:02d}"
            yoy_row = by_period.get(prev_fy)
            if yoy_row:
                for m in ("revenue", "ebitda", "pbt", "pat", "nii", "total_income", "ppop"):
                    v_cur = item.get(m)
                    v_prv = yoy_row.get(m)
                    if v_cur is not None and v_prv is not None and abs(v_prv) > 1e-6:
                        item[f"{m}_yoy_pct"] = round(((v_cur - v_prv) / abs(v_prv)) * 100.0, 1)
        out.append(item)
    return out


def _build_quarterly_payload(fact_rows: list[dict[str, Any]], basis: str) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    """Group financial_facts strictly by basis into quarterly trajectory and cash quality summary."""
    same_basis = [f for f in fact_rows if f["basis"].lower() == basis.lower()]

    by_period: dict[str, dict[str, Any]] = {}
    cash_facts: list[dict[str, Any]] = []

    for f in same_basis:
        if f["metric"] in ("ocf", "cash_conversion_pct") or f["duration_months"] in (6, 12):
            cash_facts.append(f)
            if f["duration_months"] != 3:
                continue

        key = (f["period_end_date"], f["period_label"])
        bucket = by_period.setdefault(
            f"{key[0]}::{key[1]}",
            {
                "period_label": f["period_label"],
                "period_end_date": f["period_end_date"],
                "duration_months": f["duration_months"],
                "basis": f["basis"],
                "unit": f["unit"],
                "fact_ids": {},
                "confidences": {},
            },
        )
        bucket[f["metric"]] = f["value"]
        bucket["fact_ids"][f["metric"]] = f["fact_id"]
        bucket["confidences"][f["metric"]] = f["confidence"]

    ordered = sorted(by_period.values(), key=lambda x: (x["period_end_date"], x["period_label"]))
    enriched = _compute_deltas(ordered)

    cash_quality = None
    if cash_facts:
        ocf_f = next((x for x in cash_facts if x["metric"] == "ocf"), None)
        cc_f = next((x for x in cash_facts if x["metric"] == "cash_conversion_pct"), None)
        if ocf_f or cc_f:
            cash_quality = {
                "period_label": (ocf_f or cc_f)["period_label"],
                "basis": basis,
                "ocf": ocf_f["value"] if ocf_f else None,
                "ocf_unit": ocf_f["unit"] if ocf_f else None,
                "ocf_fact_id": ocf_f["fact_id"] if ocf_f else None,
                "cash_conversion_pct": cc_f["value"] if cc_f else None,
                "cash_conversion_fact_id": cc_f["fact_id"] if cc_f else None,
                "formula": (cc_f or ocf_f).get("calculation_formula"),
                "interpretation": (
                    "Positive earnings converted into operating cash."
                    if (ocf_f and ocf_f["value"] > 0)
                    else "Working capital expansion absorbed operating cash flow despite accounting profit."
                )
                if ocf_f
                else "Reported LTM free cash flow conversion.",
            }

    return enriched, cash_quality


@router.get("/search")
def search_companies(q: str = Query(default="", max_length=60)) -> dict[str, Any]:
    """Search indexed portfolio/ad-hoc companies and suggest live NSE lookup for unseen tickers."""
    query = q.strip()
    upper_q = query.upper().removesuffix(".NS").removesuffix(".BO")

    with read_db() as conn:
        if not query:
            rows = conn.execute(
                "SELECT company_id, nse_ticker, company_name, sector, market_cap_tier, is_portfolio FROM companies ORDER BY is_portfolio DESC, nse_ticker ASC"
            ).fetchall()
        else:
            like = f"%{query}%"
            rows = conn.execute(
                """
                SELECT company_id, nse_ticker, company_name, sector, market_cap_tier, is_portfolio
                FROM companies
                WHERE nse_ticker LIKE ? OR company_name LIKE ? OR sector LIKE ?
                ORDER BY (nse_ticker = ?) DESC, is_portfolio DESC, nse_ticker ASC
                LIMIT 20
                """,
                (like, like, like, upper_q),
            ).fetchall()

    matches = [dict(r) for r in rows]
    exact_indexed = any(m["nse_ticker"].upper() == upper_q for m in matches)
    adhoc_candidate = None
    if upper_q and not exact_indexed and TICKER_RE.match(upper_q):
        adhoc_candidate = {
            "ticker": upper_q,
            "can_live_lookup": True,
            "note": f"Run generalized primary-source lookup for {upper_q}.NS",
        }

    return {
        "query": query,
        "indexed_matches": matches,
        "adhoc_nse_candidate": adhoc_candidate,
    }


def _run_generalized_live_lookup(ticker: str) -> dict[str, Any]:
    """
    Generalized live NSE lookup for any unseen ticker (e.g., WIPRO, MARUTI, TITAN).
    Caches EOD + discovered primary documents + auto-extracted PDF facts into /tmp/finn_live_cache.db.
    """
    cache_conn = get_live_cache_connection()
    try:
        cached = cache_conn.execute(
            "SELECT payload_json FROM live_ticker_cache WHERE ticker = ?", (ticker,)
        ).fetchone()
        if cached:
            return json.loads(cached["payload_json"])
    finally:
        cache_conn.close()

    now_ts = now_ist_iso()
    latest_eod = None
    company_name = ticker
    yahoo_meta = None
    missing_notes: list[str] = []

    try:
        bars, yahoo_meta = fetch_yahoo_eod_bars(ticker, exchange="NSE", range_str="3mo", timeout=6.0)
        enriched = compute_eod_metrics(bars)
        if enriched:
            latest_eod = enriched[-1]
        company_name = yahoo_meta.get("company_long_name") or ticker
    except Exception as exc:
        missing_notes.append(f"Live Yahoo Finance EOD lookup unavailable ({type(exc).__name__}).")

    disc: dict[str, Any] = {"found": False, "announcements": [], "annual_reports": [], "concalls": []}
    try:
        disc = discover_primary_document_links(ticker, timeout=6.0, polite_delay_sec=0.0)
        if disc.get("found") and disc.get("company_name"):
            company_name = disc["company_name"]
    except Exception as exc:
        missing_notes.append(f"Primary document link index unreachable ({type(exc).__name__}).")

    if latest_eod is None and not disc.get("found"):
        raise HTTPException(
            status_code=404,
            detail=f"Ticker '{ticker}' could not be verified on Yahoo Finance (.NS) or primary document index.",
        )

    documents: list[dict[str, Any]] = []
    extracted_facts: list[dict[str, Any]] = []
    extracted_commentary: list[dict[str, Any]] = []
    evidence_map: dict[str, dict[str, Any]] = {}

    # Register discovered primary documents & parse at most 1 presentation/results PDF + 1 transcript under 8s budget
    pdf_candidates: list[tuple[str, str, str]] = []
    for cc in (disc.get("concalls") or [])[:4]:
        doc_id = f"live_doc_{abs(hash(cc['url'])) % 10**10}"
        documents.append(
            {
                "document_id": doc_id,
                "doc_type": cc["doc_type"],
                "title": cc["title"],
                "fiscal_quarter": cc.get("period_hint"),
                "filing_date": cc.get("filing_date"),
                "parse_status": "metadata_only",
                "original_url": cc["url"],
                "source_name": "Primary Exchange/IR PDF",
                "retrieved_at": now_ts,
            }
        )
        pdf_candidates.append((doc_id, cc["doc_type"], cc["url"]))

    for ar in (disc.get("annual_reports") or [])[:2]:
        doc_id = f"live_doc_{abs(hash(ar['url'])) % 10**10}"
        documents.append(
            {
                "document_id": doc_id,
                "doc_type": "annual_report",
                "title": ar["title"],
                "fiscal_year": ar.get("fiscal_year"),
                "parse_status": "metadata_only",
                "original_url": ar["url"],
                "source_name": "Primary Annual Report PDF",
                "retrieved_at": now_ts,
            }
        )

    for ann in (disc.get("announcements") or [])[:5]:
        if any(k in ann["raw_subject"].lower() for k in ("result", "outcome", "transcript", "presentation")):
            doc_id = f"live_doc_{abs(hash(ann['url'])) % 10**10}"
            documents.append(
                {
                    "document_id": doc_id,
                    "doc_type": "quarterly_results" if "result" in ann["raw_subject"].lower() else "reg30_filing",
                    "title": ann["raw_subject"],
                    "filing_date": ann.get("published_date"),
                    "parse_status": "metadata_only",
                    "original_url": ann["url"],
                    "source_name": "Primary Filing PDF",
                    "retrieved_at": now_ts,
                }
            )
            if "result" in ann["raw_subject"].lower():
                pdf_candidates.insert(0, (doc_id, "quarterly_results", ann["url"]))

    tmp_pdf_dir = Path(tempfile.gettempdir()) / "finn_live_pdfs"
    template = "banking_nbfc" if any(k in company_name.lower() for k in ("bank", "finance", "finserv")) else "corporate"

    parsed_fin = False
    parsed_tr = False
    with httpx.Client(timeout=7.0, follow_redirects=True, headers={"User-Agent": USER_AGENT}) as client:
        for doc_id, dtype, url in pdf_candidates[:4]:
            if dtype in ("quarterly_results", "investor_presentation") and not parsed_fin:
                try:
                    p, _ = download_primary_pdf(url, cache_dir=tmp_pdf_dir, timeout=7.0, client=client)
                    facts = extract_financials_from_primary_pdf(
                        p, ticker, doc_id, template=template, confidence="unverified_auto"
                    )
                    if facts:
                        extracted_facts.extend(facts)
                        parsed_fin = True
                        for d_item in documents:
                            if d_item["document_id"] == doc_id:
                                d_item["parse_status"] = "parsed"
                        for f in facts:
                            evidence_map[f["fact_id"]] = {
                                **f,
                                "kind": "fact",
                                "document_title": next((x["title"] for x in documents if x["document_id"] == doc_id), "Primary PDF"),
                                "original_pdf_url": url,
                            }
                except Exception:
                    pass
            elif dtype == "concall_transcript" and not parsed_tr:
                try:
                    p, _ = download_primary_pdf(url, cache_dir=tmp_pdf_dir, timeout=7.0, client=client)
                    _, comms = chunk_transcript_and_extract_commentary(
                        p, ticker, doc_id, source_period="Recent Concall", max_pages=10, max_commentary=3
                    )
                    if comms:
                        extracted_commentary.extend(comms)
                        parsed_tr = True
                        for d_item in documents:
                            if d_item["document_id"] == doc_id:
                                d_item["parse_status"] = "parsed"
                        for cm in comms:
                            evidence_map[cm["commentary_id"]] = {
                                **cm,
                                "kind": "commentary",
                                "document_title": next((x["title"] for x in documents if x["document_id"] == doc_id), "Primary Transcript"),
                                "original_pdf_url": url,
                            }
                except Exception:
                    pass

    if not extracted_facts:
        missing_notes.append(
            "No standardized financial table rows could be deterministically parsed from the top primary PDF links within live timeout. Direct primary PDFs are linked below."
        )
    if not extracted_commentary:
        missing_notes.append("No structured transcript commentary extracted live; inspect linked transcript PDFs below.")

    available_bases = sorted({f["basis"] for f in extracted_facts}) or ["Consolidated"]
    default_basis = "Consolidated" if "Consolidated" in available_bases else available_bases[0]
    q_series, cash_q = _build_quarterly_payload(extracted_facts, default_basis)

    payload = {
        "company": {
            "company_id": ticker,
            "nse_ticker": ticker,
            "bse_scrip_code": disc.get("bse_scrip_code"),
            "company_name": company_name,
            "sector": "NSE Ad-Hoc Research",
            "industry": "Live Primary Discovery",
            "market_cap_tier": "NSE Listed",
            "statement_template": template,
            "is_portfolio": False,
            "is_preindexed_adhoc": False,
            "business_summary": f"Live primary-document discovery for {company_name} ({ticker}). Values marked auto-extracted come strictly from linked primary PDFs.",
        },
        "coverage_tier": "live_auto_extracted",
        "snapshot_at": now_ts,
        "selected_basis": default_basis,
        "available_bases": available_bases,
        "latest_market": latest_eod,
        "ebitda_rule": (
            {"status": "not_applicable", "reason": "Banks/NBFCs do not report EBITDA under RBI / Ind AS schedules."}
            if template == "banking_nbfc"
            else None
        ),
        "snapshot_metrics": q_series[-1] if q_series else None,
        "quarterly_series": q_series,
        "cash_quality": cash_q,
        "narrative_vs_numbers": [
            {
                **cm,
                "document_title": next((x["title"] for x in documents if x["document_id"] == cm["document_id"]), "Transcript PDF"),
                "original_pdf_url": next((x["original_url"] for x in documents if x["document_id"] == cm["document_id"]), ""),
            }
            for cm in extracted_commentary
        ],
        "documents": documents,
        "network_context": [],
        "missing_data_notes": missing_notes,
        "evidence_map": evidence_map,
    }

    cache_conn = get_live_cache_connection()
    try:
        cache_conn.execute(
            "INSERT OR REPLACE INTO live_ticker_cache (ticker, fetched_at, payload_json) VALUES (?, ?, ?)",
            (ticker, now_ts, json.dumps(payload)),
        )
        cache_conn.commit()
    finally:
        cache_conn.close()

    return payload


@router.get("/{ticker}")
def get_company_pull_research(
    ticker: str,
    basis: str | None = Query(default=None, pattern="^(Consolidated|Standalone)$"),
    live_fetch: bool = Query(default=True),
) -> dict[str, Any]:
    """Return full primary-source fundamental research for indexed or live unseen NSE tickers."""
    clean_tk = ticker.strip().upper().removesuffix(".NS").removesuffix(".BO")
    if not TICKER_RE.match(clean_tk):
        raise HTTPException(status_code=400, detail="Invalid NSE ticker format.")

    with read_db() as conn:
        comp_row = conn.execute(
            "SELECT * FROM companies WHERE company_id = ? OR nse_ticker = ?",
            (clean_tk, clean_tk),
        ).fetchone()

        if not comp_row:
            if not live_fetch:
                raise HTTPException(status_code=404, detail=f"{clean_tk} is not in the indexed snapshot.")
            live_payload = _run_generalized_live_lookup(clean_tk)
            live_payload["network_context"] = _safe_company_network(conn, DEFAULT_OWNER_ID, clean_tk)
            resp = dict(live_payload)
            resp.pop("evidence_map", None)
            if basis and basis in (live_payload.get("available_bases") or []):
                all_ev_facts = [v for v in live_payload.get("evidence_map", {}).values() if v.get("kind") == "fact"]
                q_s, c_q = _build_quarterly_payload(all_ev_facts, basis)
                resp["selected_basis"] = basis
                resp["snapshot_metrics"] = q_s[-1] if q_s else None
                resp["quarterly_series"] = q_s
                resp["cash_quality"] = c_q
            return resp

        cid = comp_row["company_id"]
        snapshot_at = get_latest_snapshot_timestamp(conn)

        obs_row = conn.execute(
            """
            SELECT trading_date, close_price, prev_close, daily_return_pct, volume, avg_volume_20d, volume_ratio_20d, exchange
            FROM market_observations
            WHERE company_id = ? AND exchange = 'NSE'
            ORDER BY trading_date DESC
            LIMIT 1
            """,
            (cid,),
        ).fetchone()

        fact_rows = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM financial_facts WHERE company_id = ? ORDER BY period_end_date ASC",
                (cid,),
            ).fetchall()
        ]
        available_bases = sorted({f["basis"] for f in fact_rows})
        if not available_bases:
            available_bases = ["Standalone"] if comp_row["statement_template"] == "banking_nbfc" else ["Consolidated"]

        selected_basis = basis if basis else ("Consolidated" if "Consolidated" in available_bases else available_bases[0])
        quarterly_series, cash_quality = _build_quarterly_payload(fact_rows, selected_basis)

        comm_rows = conn.execute(
            """
            SELECT mc.*, fd.title AS document_title, sr.original_url AS original_pdf_url
            FROM management_commentary mc
            JOIN financial_documents fd ON fd.document_id = mc.document_id
            JOIN source_references sr ON sr.source_id = fd.source_id
            WHERE mc.company_id = ?
            ORDER BY mc.commentary_type ASC, mc.page_number ASC
            """,
            (cid,),
        ).fetchall()

        doc_rows = conn.execute(
            """
            SELECT fd.document_id, fd.doc_type, fd.title, fd.fiscal_year, fd.fiscal_quarter,
                   fd.filing_date, fd.page_count, fd.parse_status,
                   sr.original_url, sr.source_name, sr.retrieved_at, sr.retrieval_method
            FROM financial_documents fd
            JOIN source_references sr ON sr.source_id = fd.source_id
            WHERE fd.company_id = ?
            ORDER BY
              CASE fd.doc_type
                WHEN 'quarterly_results' THEN 1
                WHEN 'investor_presentation' THEN 2
                WHEN 'concall_transcript' THEN 3
                WHEN 'annual_report' THEN 4
                ELSE 5
              END,
              COALESCE(fd.filing_date, '') DESC
            """,
            (cid,),
        ).fetchall()

        missing_notes: list[str] = []
        if not quarterly_series:
            if basis and available_bases and basis not in available_bases:
                missing_notes.append(
                    f"{basis} quarterly financial table was not published in the indexed filings; switch to {available_bases[0]} or inspect the linked Annual Report PDF below."
                )
            else:
                missing_notes.append(
                    "Structured quarterly financial facts have not yet been parsed for this ticker. Primary Annual Reports, transcripts, and exchange filings are linked below."
                )
        if cash_quality is None:
            missing_notes.append(
                "Standalone/Quarterly cash flow statement not itemized in indexed summary filings (see Annual Report for full cash flow schedule)."
            )
        if not comm_rows:
            missing_notes.append("No structured Narrative vs. Numbers commentary rows extracted; inspect linked concall transcripts below.")
        if cid == "CLEAN":
            missing_notes.append("Note: Clean Science Reg 33 PDF uses a noisy scan layer; Q2 FY27 figures are verified from the native digital Investor Presentation (p.6).")

        has_verified = any(f["confidence"] == "verified" for f in fact_rows)
        coverage_tier = (
            "deep_verified"
            if (cid in ("KAYNES", "SUNPHARMA", "HDFCBANK") and has_verified)
            else ("primary_headline" if has_verified else "documents_indexed")
        )

        network_context = _safe_company_network(conn, DEFAULT_OWNER_ID, cid)

    return {
        "company": {
            "company_id": cid,
            "nse_ticker": comp_row["nse_ticker"],
            "bse_scrip_code": comp_row["bse_scrip_code"],
            "company_name": comp_row["company_name"],
            "sector": comp_row["sector"],
            "industry": comp_row["industry"],
            "market_cap_tier": comp_row["market_cap_tier"],
            "statement_template": comp_row["statement_template"],
            "is_portfolio": bool(comp_row["is_portfolio"]),
            "is_preindexed_adhoc": bool(comp_row["is_preindexed_adhoc"]),
            "business_summary": comp_row["business_summary"],
        },
        "coverage_tier": coverage_tier,
        "snapshot_at": snapshot_at,
        "selected_basis": selected_basis,
        "available_bases": available_bases,
        "latest_market": dict(obs_row) if obs_row else None,
        "ebitda_rule": (
            {
                "status": "not_applicable",
                "reason": "Banks and NBFCs do not report EBITDA under RBI / Schedule III accounting; Net Interest Income (NII) and PPOP are shown instead.",
            }
            if comp_row["statement_template"] == "banking_nbfc"
            else None
        ),
        "snapshot_metrics": quarterly_series[-1] if quarterly_series else None,
        "quarterly_series": quarterly_series,
        "cash_quality": cash_quality,
        "narrative_vs_numbers": [dict(c) for c in comm_rows],
        "documents": [dict(d) for d in doc_rows],
        "network_context": network_context,
        "missing_data_notes": missing_notes,
    }


@router.get("/{ticker}/evidence/{item_id}")
def get_pull_evidence(
    ticker: str,
    item_id: str,
    kind: str = Query(default="fact", pattern="^(fact|commentary)$"),
) -> dict[str, Any]:
    """Return full primary-source provenance card (page number, verbatim snippet, PDF URL) for any fact or commentary claim."""
    clean_tk = ticker.strip().upper().removesuffix(".NS").removesuffix(".BO")

    with read_db() as conn:
        if kind == "fact":
            row = conn.execute(
                """
                SELECT ff.*, fd.title AS document_title, fd.doc_type, fd.filing_date,
                       sr.source_name, sr.retrieval_method, sr.original_url, sr.retrieved_at, sr.known_limitations
                FROM financial_facts ff
                JOIN financial_documents fd ON fd.document_id = ff.document_id
                JOIN source_references sr ON sr.source_id = fd.source_id
                WHERE ff.fact_id = ? AND ff.company_id = ?
                """,
                (item_id, clean_tk),
            ).fetchone()
            if row:
                d = dict(row)
                pdf_url = f"{d['original_url']}#page={d['page_number']}"
                return {
                    "kind": "fact",
                    "item_id": d["fact_id"],
                    "company_id": d["company_id"],
                    "metric_or_topic": d["metric"].upper(),
                    "period": d["period_label"],
                    "basis": d["basis"],
                    "value": d["value"],
                    "raw_value_text": d["raw_value_text"],
                    "unit": d["unit"],
                    "is_reported": bool(d["is_reported"]),
                    "record_layer": d["record_layer"],
                    "calculation_formula": d["calculation_formula"],
                    "confidence": d["confidence"],
                    "page_number": d["page_number"],
                    "snippet": d["evidence_snippet"],
                    "document_title": d["document_title"],
                    "original_pdf_url": pdf_url,
                    "source_ref": {
                        "source_name": d["source_name"],
                        "retrieval_method": d["retrieval_method"],
                        "retrieved_at": d["retrieved_at"],
                        "known_limitations": d["known_limitations"],
                    },
                }
        else:
            row = conn.execute(
                """
                SELECT mc.*, fd.title AS document_title, fd.doc_type, fd.filing_date,
                       sr.source_name, sr.retrieval_method, sr.original_url, sr.retrieved_at, sr.known_limitations
                FROM management_commentary mc
                JOIN financial_documents fd ON fd.document_id = mc.document_id
                JOIN source_references sr ON sr.source_id = fd.source_id
                WHERE mc.commentary_id = ? AND mc.company_id = ?
                """,
                (item_id, clean_tk),
            ).fetchone()
            if row:
                d = dict(row)
                pdf_url = f"{d['original_url']}#page={d['page_number']}"
                return {
                    "kind": "commentary",
                    "item_id": d["commentary_id"],
                    "company_id": d["company_id"],
                    "metric_or_topic": f"{d['commentary_type'].replace('_', ' ').title()} ({d['topic']})",
                    "period": d["source_period"],
                    "basis": "Consolidated / Management Call",
                    "value": None,
                    "raw_value_text": d["speaker_name"],
                    "unit": d["delivery_status"],
                    "is_reported": True,
                    "record_layer": d["extraction_method"],
                    "calculation_formula": d["actual_outcome_summary"],
                    "confidence": d["confidence"],
                    "page_number": d["page_number"],
                    "snippet": d["verbatim_quote"],
                    "document_title": d["document_title"],
                    "original_pdf_url": pdf_url,
                    "source_ref": {
                        "source_name": d["source_name"],
                        "retrieval_method": d["retrieval_method"],
                        "retrieved_at": d["retrieved_at"],
                        "known_limitations": d["known_limitations"],
                    },
                }

    # Check live /tmp cache for unseen ad-hoc tickers
    cache_conn = get_live_cache_connection()
    try:
        cached = cache_conn.execute(
            "SELECT payload_json FROM live_ticker_cache WHERE ticker = ?", (clean_tk,)
        ).fetchone()
        if cached:
            payload = json.loads(cached["payload_json"])
            ev = (payload.get("evidence_map") or {}).get(item_id)
            if ev:
                return {
                    "kind": ev["kind"],
                    "item_id": item_id,
                    "company_id": clean_tk,
                    "metric_or_topic": ev.get("metric") or ev.get("topic"),
                    "period": ev.get("period_label") or ev.get("source_period"),
                    "basis": ev.get("basis", "Primary Filing"),
                    "value": ev.get("value"),
                    "raw_value_text": ev.get("raw_value_text"),
                    "unit": ev.get("unit"),
                    "is_reported": bool(ev.get("is_reported", True)),
                    "record_layer": ev.get("record_layer", "raw_extracted"),
                    "calculation_formula": ev.get("calculation_formula"),
                    "confidence": ev.get("confidence", "unverified_auto"),
                    "page_number": ev.get("page_number", 1),
                    "snippet": ev.get("evidence_snippet") or ev.get("verbatim_quote"),
                    "document_title": ev.get("document_title", "Live Primary PDF"),
                    "original_pdf_url": f"{ev['original_pdf_url']}#page={ev.get('page_number', 1)}",
                    "source_ref": {
                        "source_name": "Live Auto-Extracted Primary PDF",
                        "retrieval_method": "live_adhoc_pdf_parse",
                        "retrieved_at": payload.get("snapshot_at"),
                        "known_limitations": "Automatically extracted live; verify against linked primary PDF.",
                    },
                }
    finally:
        cache_conn.close()

    raise HTTPException(status_code=404, detail="Evidence item not found.")
