"""
FINN Offline Snapshot Builder (Idempotent ETL Pipeline).

Stages:
  --stage=foundation : Seed 22 companies, 18 holdings, Yahoo EOD bars (.NS/.BO), and primary doc index.
  --stage=push       : Download & parse primary BSE/NSE Reg 30 PDFs, classify materiality, extract bios/events.
  --stage=pull       : Extract verified/auto primary financial statements & concall narrative vs numbers.
  --stage=network    : Seed owner-scoped synthetic network, run multi-attribute entity resolution & 1st/2nd-deg paths.
  --stage=all        : Execute full deterministic rebuild from scratch.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import uuid
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import yfinance as yf  # noqa: E402

from backend.config import CACHE_DIR, DEFAULT_DB_PATH, DEFAULT_OWNER_ID, PDF_CACHE_DIR, SEEDS_DIR  # noqa: E402
from backend.db import get_write_connection, init_schema  # noqa: E402
from backend.extraction.live_sources import (  # noqa: E402
    discover_primary_document_links,
    fetch_yahoo_eod_bars,
    now_ist_iso,
)
from backend.extraction.market_math import compute_eod_metrics  # noqa: E402

DISCOVERY_CACHE_PATH = CACHE_DIR / "discovery_cache.json"


def _stable_id(prefix: str, key: str) -> str:
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]
    return f"{prefix}_{digest}"


def _fetch_eod_via_yfinance(ticker: str, exchange: str = "NSE") -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Fetch 3-month EOD bars using yfinance with fallback to Yahoo chart v8 JSON."""
    suffix = ".BO" if exchange.upper() == "BSE" else ".NS"
    symbol = f"{ticker}{suffix}"
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range=3mo&interval=1d"
    try:
        df = yf.Ticker(symbol).history(period="3mo", interval="1d", auto_adjust=False)
        if df is not None and not df.empty:
            bars: list[dict[str, Any]] = []
            for idx, row in df.iterrows():
                close = row.get("Close")
                vol = row.get("Volume")
                if close is None or vol is None:
                    continue
                if float(close) <= 0 or int(vol) <= 0:
                    continue
                tdate = idx.strftime("%Y-%m-%d") if hasattr(idx, "strftime") else str(idx)[:10]
                bars.append(
                    {
                        "trading_date": tdate,
                        "open_price": round(float(row["Open"]), 4) if row.get("Open") is not None else None,
                        "high_price": round(float(row["High"]), 4) if row.get("High") is not None else None,
                        "low_price": round(float(row["Low"]), 4) if row.get("Low") is not None else None,
                        "close_price": round(float(close), 4),
                        "volume": int(vol),
                        "exchange": exchange.upper(),
                    }
                )
            if bars:
                meta = {
                    "source_name": f"Yahoo Finance EOD ({symbol})",
                    "retrieval_method": "yfinance_history",
                    "original_url": url,
                    "retrieved_at": now_ist_iso(),
                    "data_coverage": f"{len(bars)} EOD sessions (3mo daily)",
                    "known_limitations": "Unofficial delayed EOD OHLCV via yfinance; subject to corporate action adjustments.",
                }
                return bars, meta
    except Exception:
        pass
    return fetch_yahoo_eod_bars(ticker, exchange=exchange, range_str="3mo")


def run_foundation(conn, run_id: str, refresh_discovery: bool = False) -> dict[str, Any]:
    """Seed companies, portfolio holdings, alert rules, EOD bars, and primary PDF discovery index."""
    companies_path = SEEDS_DIR / "companies.json"
    companies: list[dict[str, Any]] = json.loads(companies_path.read_text(encoding="utf-8"))
    now_ts = now_ist_iso()

    # Load or build discovery cache politely (>=2s spacing)
    discovery_cache: dict[str, Any] = {}
    if DISCOVERY_CACHE_PATH.exists() and not refresh_discovery:
        discovery_cache = json.loads(DISCOVERY_CACHE_PATH.read_text(encoding="utf-8"))

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    PDF_CACHE_DIR.mkdir(parents=True, exist_ok=True)

    # Default alert rules for demo owner
    conn.execute(
        """
        INSERT OR REPLACE INTO alert_rules
        (rule_id, owner_id, rule_type, volume_multiplier_threshold, price_change_pct_threshold, min_priority, is_active)
        VALUES (?, ?, 'combined_eod_and_filing', 2.0, 3.0, 'HIGH', 1)
        """,
        (f"rule_{DEFAULT_OWNER_ID}_default", DEFAULT_OWNER_ID),
    )

    total_obs = 0
    total_docs = 0

    for idx, comp in enumerate(companies):
        cid = comp["company_id"]
        conn.execute(
            """
            INSERT OR REPLACE INTO companies
            (company_id, nse_ticker, bse_scrip_code, company_name, sector, industry,
             market_cap_tier, statement_template, is_portfolio, is_preindexed_adhoc,
             business_summary, summary_source_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL)
            """,
            (
                cid,
                comp["nse_ticker"],
                comp.get("bse_scrip_code"),
                comp["company_name"],
                comp["sector"],
                comp.get("industry"),
                comp.get("market_cap_tier"),
                comp.get("statement_template", "corporate"),
                1 if comp.get("is_portfolio") else 0,
                1 if comp.get("is_preindexed_adhoc") else 0,
                comp.get("thesis_tag"),
            ),
        )

        if comp.get("is_portfolio"):
            conn.execute(
                """
                INSERT OR REPLACE INTO portfolio_holdings
                (holding_id, owner_id, company_id, weight_pct, conviction_tier, thesis_tag, added_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    _stable_id("hold", f"{DEFAULT_OWNER_ID}:{cid}"),
                    DEFAULT_OWNER_ID,
                    cid,
                    comp.get("weight_pct"),
                    comp.get("conviction_tier"),
                    comp.get("thesis_tag"),
                    now_ts,
                ),
            )

        # Fetch EOD bars (.NS primary)
        bars, src_meta = _fetch_eod_via_yfinance(comp["nse_ticker"], exchange="NSE")
        enriched = compute_eod_metrics(bars)
        src_id = _stable_id("src", f"eod:{cid}:NSE")
        conn.execute(
            """
            INSERT OR REPLACE INTO source_references
            (source_id, source_name, retrieval_method, original_url, retrieved_at,
             sha256_hash, data_coverage, known_limitations, ingestion_run_id)
            VALUES (?, ?, ?, ?, ?, NULL, ?, ?, ?)
            """,
            (
                src_id,
                src_meta["source_name"],
                src_meta["retrieval_method"],
                src_meta["original_url"],
                src_meta["retrieved_at"],
                src_meta["data_coverage"],
                src_meta["known_limitations"],
                run_id,
            ),
        )

        for row in enriched:
            obs_id = _stable_id("obs", f"{cid}:NSE:{row['trading_date']}")
            conn.execute(
                """
                INSERT OR REPLACE INTO market_observations
                (obs_id, company_id, exchange, trading_date, open_price, high_price, low_price,
                 close_price, volume, prev_close, daily_return_pct, avg_volume_20d, volume_ratio_20d, source_id)
                VALUES (?, ?, 'NSE', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    obs_id,
                    cid,
                    row["trading_date"],
                    row.get("open_price"),
                    row.get("high_price"),
                    row.get("low_price"),
                    row["close_price"],
                    row["volume"],
                    row.get("prev_close"),
                    row.get("daily_return_pct"),
                    row.get("avg_volume_20d"),
                    row.get("volume_ratio_20d"),
                    src_id,
                ),
            )
            total_obs += 1

        # Discover primary PDF URLs politely (cached locally for rapid iterative runs)
        if cid not in discovery_cache or refresh_discovery:
            print(f"[discovery {idx + 1}/{len(companies)}] {cid}...")
            disc = discover_primary_document_links(comp["nse_ticker"], polite_delay_sec=2.0)
            discovery_cache[cid] = disc
            DISCOVERY_CACHE_PATH.write_text(json.dumps(discovery_cache, indent=2), encoding="utf-8")
        else:
            disc = discovery_cache[cid]

        # Register Annual Reports and Concall Transcripts / PPTs in financial_documents
        for ar in (disc.get("annual_reports") or [])[:4]:
            ar_url = ar["url"]
            ar_src_id = _stable_id("src", ar_url)
            conn.execute(
                """
                INSERT OR IGNORE INTO source_references
                (source_id, source_name, retrieval_method, original_url, retrieved_at,
                 sha256_hash, data_coverage, known_limitations, ingestion_run_id)
                VALUES (?, ?, 'primary_pdf_link_index', ?, ?, NULL, 'Annual Report PDF', 'Discovered via public index; official exchange/IR PDF', ?)
                """,
                (ar_src_id, f"{cid} {ar.get('title', 'Annual Report')}", ar_url, now_ts, run_id),
            )
            doc_id = _stable_id("doc", ar_url)
            conn.execute(
                """
                INSERT OR IGNORE INTO financial_documents
                (document_id, company_id, doc_type, title, fiscal_year, fiscal_quarter,
                 period_end_date, filing_date, page_count, parse_status, source_id)
                VALUES (?, ?, 'annual_report', ?, ?, NULL, NULL, NULL, NULL, 'metadata_only', ?)
                """,
                (doc_id, cid, ar.get("title", f"{cid} Annual Report"), ar.get("fiscal_year"), ar_src_id),
            )
            total_docs += 1

        for cc in (disc.get("concalls") or [])[:6]:
            cc_url = cc["url"]
            cc_src_id = _stable_id("src", cc_url)
            conn.execute(
                """
                INSERT OR IGNORE INTO source_references
                (source_id, source_name, retrieval_method, original_url, retrieved_at,
                 sha256_hash, data_coverage, known_limitations, ingestion_run_id)
                VALUES (?, ?, 'primary_pdf_link_index', ?, ?, NULL, 'Concall / Presentation PDF', 'Discovered via public index; official exchange/IR PDF', ?)
                """,
                (cc_src_id, cc.get("title", f"{cid} Concall"), cc_url, now_ts, run_id),
            )
            doc_id = _stable_id("doc", cc_url)
            conn.execute(
                """
                INSERT OR IGNORE INTO financial_documents
                (document_id, company_id, doc_type, title, fiscal_year, fiscal_quarter,
                 period_end_date, filing_date, page_count, parse_status, source_id)
                VALUES (?, ?, ?, ?, NULL, ?, NULL, ?, NULL, 'metadata_only', ?)
                """,
                (
                    doc_id,
                    cid,
                    cc.get("doc_type", "concall_transcript"),
                    cc.get("title", f"{cid} Concall"),
                    cc.get("period_hint"),
                    cc.get("filing_date"),
                    cc_src_id,
                ),
            )
            total_docs += 1

    # Also validate 1 BSE ticker EOD fetch (.BO) for RELIANCE to verify dual-exchange support
    try:
        bo_bars, bo_meta = _fetch_eod_via_yfinance("RELIANCE", exchange="BSE")
        bo_enriched = compute_eod_metrics(bo_bars)
        bo_src_id = _stable_id("src", "eod:RELIANCE:BSE")
        conn.execute(
            """
            INSERT OR REPLACE INTO source_references
            (source_id, source_name, retrieval_method, original_url, retrieved_at,
             sha256_hash, data_coverage, known_limitations, ingestion_run_id)
            VALUES (?, ?, ?, ?, ?, NULL, ?, ?, ?)
            """,
            (
                bo_src_id,
                bo_meta["source_name"],
                bo_meta["retrieval_method"],
                bo_meta["original_url"],
                bo_meta["retrieved_at"],
                bo_meta["data_coverage"],
                bo_meta["known_limitations"],
                run_id,
            ),
        )
        for row in bo_enriched:
            obs_id = _stable_id("obs", f"RELIANCE:BSE:{row['trading_date']}")
            conn.execute(
                """
                INSERT OR REPLACE INTO market_observations
                (obs_id, company_id, exchange, trading_date, open_price, high_price, low_price,
                 close_price, volume, prev_close, daily_return_pct, avg_volume_20d, volume_ratio_20d, source_id)
                VALUES (?, 'RELIANCE', 'BSE', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    obs_id,
                    row["trading_date"],
                    row.get("open_price"),
                    row.get("high_price"),
                    row.get("low_price"),
                    row["close_price"],
                    row["volume"],
                    row.get("prev_close"),
                    row.get("daily_return_pct"),
                    row.get("avg_volume_20d"),
                    row.get("volume_ratio_20d"),
                    bo_src_id,
                ),
            )
            total_obs += 1
    except Exception as exc:
        print(f"[warn] RELIANCE.BO check skipped: {exc}")

    conn.commit()
    return {"companies": len(companies), "market_observations": total_obs, "documents_indexed": total_docs}


def main() -> None:
    parser = argparse.ArgumentParser(description="Build FINN SQLite snapshot database")
    parser.add_argument("--stage", choices=["foundation", "push", "pull", "network", "all"], default="foundation")
    parser.add_argument("--refresh-discovery", action="store_true", help="Re-fetch Screener link index ignoring local cache")
    parser.add_argument("--db", default=str(DEFAULT_DB_PATH), help="Target SQLite path")
    args = parser.parse_args()

    db_path = Path(args.db)
    if args.stage == "all" and db_path.exists():
        db_path.unlink()

    conn = get_write_connection(db_path)
    init_schema(conn)

    run_id = f"run_{uuid.uuid4().hex[:12]}"
    started = now_ist_iso()
    conn.execute(
        "INSERT INTO ingestion_runs (run_id, started_at, pipeline_mode, status, notes) VALUES (?, ?, ?, 'running', ?)",
        (run_id, started, f"offline_seed:{args.stage}", "Snapshot ETL build"),
    )
    conn.commit()

    summary: dict[str, Any] = {}
    if args.stage in ("foundation", "all"):
        summary["foundation"] = run_foundation(conn, run_id, refresh_discovery=args.refresh_discovery)

    if args.stage in ("push", "all"):
        try:
            from backend.extraction.push_builder import populate_push_data

            summary["push"] = populate_push_data(conn, run_id, DISCOVERY_CACHE_PATH)
        except ImportError:
            if args.stage == "push":
                raise

    if args.stage in ("pull", "all"):
        try:
            from backend.extraction.pull_builder import populate_pull_data

            summary["pull"] = populate_pull_data(conn, run_id, DISCOVERY_CACHE_PATH)
        except ImportError:
            if args.stage == "pull":
                raise

    if args.stage in ("network", "all"):
        try:
            from backend.network.network_builder import populate_network_data

            summary["network"] = populate_network_data(conn, run_id)
        except ImportError:
            if args.stage == "network":
                raise

    conn.execute(
        "UPDATE ingestion_runs SET completed_at = ?, status = 'completed', notes = ? WHERE run_id = ?",
        (now_ist_iso(), json.dumps(summary), run_id),
    )
    conn.commit()
    conn.close()
    print(json.dumps({"db": str(db_path), "size_bytes": db_path.stat().st_size, "summary": summary}, indent=2))


if __name__ == "__main__":
    main()
