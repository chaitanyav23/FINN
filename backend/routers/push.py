"""Push layer endpoints: windowed announcement digest, EOD market anomalies, and live refresh."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Query

from backend.config import DEFAULT_OWNER_ID
from backend.db import get_latest_snapshot_timestamp, get_live_cache_connection, read_db
from backend.extraction.announcement_classifier import classify_announcement, make_dedup_fingerprint
from backend.extraction.live_sources import fetch_nse_official_rss, fetch_yahoo_eod_bars, now_ist_iso
from backend.extraction.market_math import compute_eod_metrics, evaluate_anomalies
from backend.models import RefreshRequest
from backend.routers.portfolio import _get_live_or_cached_eod, _parse_extra_tickers

router = APIRouter(prefix="/api/push", tags=["push"])
IST = timezone(timedelta(hours=5, minutes=30))

WINDOW_DAYS = {
    "24h": 1,
    "48h": 2,
    "7d": 7,
    "30d": 30,
    "all": 3650,
}


def _safe_network_enrichment(
    conn: sqlite3.Connection,
    owner_id: str,
    company_id: str,
    event_category: str,
    extracted_events: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Hook into Network intelligence layer cleanly.
    Activates full multi-attribute + NetworkX graph matching once backend/network/graph_service.py is added.
    """
    try:
        from backend.network.graph_service import get_contextual_matches_for_filing

        return get_contextual_matches_for_filing(
            conn,
            owner_id=owner_id,
            company_id=company_id,
            event_category=event_category,
            extracted_events=extracted_events,
        )
    except ImportError:
        return []


def _parse_iso_date(dt_str: str) -> datetime:
    try:
        return datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
    except ValueError:
        return datetime.strptime(dt_str[:10], "%Y-%m-%d").replace(tzinfo=IST)


@router.get("/digest")
def get_push_digest(
    window: str = Query(default="24h", pattern="^(24h|48h|7d|30d|all)$"),
    category: str | None = Query(default=None),
    include_routine: bool = Query(default=False),
    extra_tickers: str | None = Query(default=None),
) -> dict[str, Any]:
    """
    Return prioritized corporate filing digest anchored transparently to snapshot timestamp.
    Separates publication date, ingestion date, and seeded vs live origin.
    """
    extras = _parse_extra_tickers(extra_tickers)
    with read_db() as conn:
        snapshot_at = get_latest_snapshot_timestamp(conn)
        ref_dt = _parse_iso_date(snapshot_at)

        # Anchor window to snapshot calendar date so '24h' includes T and T-1 trading days accurately
        ref_date = ref_dt.date()
        days_back = WINDOW_DAYS.get(window, 1)
        cutoff_date = (ref_date - timedelta(days=days_back)).isoformat()

        # Compute counts across windows to help user expand quietly if 24h has few items
        all_rows = conn.execute(
            """
            SELECT a.*, c.nse_ticker, c.company_name, c.sector, c.is_portfolio, c.is_preindexed_adhoc,
                   s.source_name, s.retrieval_method, s.original_url, s.retrieved_at, s.known_limitations
            FROM announcements a
            JOIN companies c ON c.company_id = a.company_id
            JOIN source_references s ON s.source_id = a.source_id
            WHERE c.is_portfolio = 1 OR c.is_preindexed_adhoc = 1 OR c.nse_ticker IN ({})
            ORDER BY a.published_date DESC, a.materiality_score DESC
            """.format(",".join("?" for _ in extras) if extras else "''"),
            (*extras,),
        ).fetchall()

        window_counts = {"24h": 0, "48h": 0, "7d": 0, "30d": 0}
        for r in all_rows:
            if r["is_routine"]:
                continue
            pdate = r["published_date"]
            for w_key, w_days in (("24h", 1), ("48h", 2), ("7d", 7), ("30d", 30)):
                if pdate >= (ref_date - timedelta(days=w_days)).isoformat():
                    window_counts[w_key] += 1

        priority_items: list[dict[str, Any]] = []
        routine_items: list[dict[str, Any]] = []

        for r in all_rows:
            if window != "all" and r["published_date"] < cutoff_date:
                continue
            if category and category != "all" and r["event_category"] != category:
                continue

            ev_rows = conn.execute(
                """
                SELECT event_id, event_type, person_name_raw, person_din, role_title,
                       effective_date, deal_value_inr_cr, extracted_bio_snippet,
                       page_number, extraction_method
                FROM events
                WHERE announcement_id = ?
                ORDER BY page_number ASC
                """,
                (r["announcement_id"],),
            ).fetchall()
            extracted_events = [dict(e) for e in ev_rows]

            network_matches = (
                _safe_network_enrichment(
                    conn,
                    owner_id=DEFAULT_OWNER_ID,
                    company_id=r["company_id"],
                    event_category=r["event_category"],
                    extracted_events=extracted_events,
                )
                if not r["is_routine"]
                else []
            )

            item_payload = {
                "announcement_id": r["announcement_id"],
                "company_id": r["company_id"],
                "nse_ticker": r["nse_ticker"],
                "company_name": r["company_name"],
                "sector": r["sector"],
                "is_portfolio": bool(r["is_portfolio"]),
                "exchange": r["exchange"],
                "published_date": r["published_date"],
                "published_time": r["published_time"],
                "ingested_at": r["ingested_at"],
                "data_origin": r["data_origin"],
                "raw_subject": r["raw_subject"],
                "event_category": r["event_category"],
                "priority": r["priority"],
                "materiality_score": r["materiality_score"],
                "materiality_explanation": r["materiality_explanation"],
                "short_summary": r["short_summary"],
                "is_routine": bool(r["is_routine"]),
                "document_id": r["document_id"],
                "source_ref": {
                    "source_name": r["source_name"],
                    "retrieval_method": r["retrieval_method"],
                    "original_url": r["original_url"],
                    "retrieved_at": r["retrieved_at"],
                    "known_limitations": r["known_limitations"],
                },
                "extracted_events": extracted_events,
                "network_matches": network_matches,
            }

            if r["is_routine"]:
                routine_items.append(item_payload)
            else:
                priority_items.append(item_payload)

    # Also surface any live RSS items cached in /tmp during this session
    live_rss_items: list[dict[str, Any]] = []
    cache_conn = get_live_cache_connection()
    try:
        rss_rows = cache_conn.execute(
            "SELECT payload_json FROM live_rss_cache ORDER BY fetched_at DESC LIMIT 10"
        ).fetchall()
        for rr in rss_rows:
            live_rss_items.append(json.loads(rr["payload_json"]))
    finally:
        cache_conn.close()

    return {
        "reference_time": snapshot_at,
        "window": window,
        "cutoff_date": cutoff_date,
        "window_counts": window_counts,
        "data_honesty_banner": (
            f"Digest window ({window}) is anchored to snapshot {snapshot_at[:16].replace('T', ' ')} IST. "
            "Historical filings show official BSE/NSE publication dates separately from ingestion time."
        ),
        "priority_count": len(priority_items),
        "routine_count": len(routine_items),
        "priority_items": priority_items,
        "routine_items": routine_items if include_routine else routine_items[:20],
        "live_rss_items": live_rss_items,
    }


@router.get("/anomalies")
def get_push_anomalies(
    vol_threshold: float = Query(default=2.0, ge=1.0, le=10.0),
    price_threshold: float = Query(default=3.0, ge=0.5, le=20.0),
    lookback_days: int = Query(default=5, ge=1, le=20),
    extra_tickers: str | None = Query(default=None),
) -> dict[str, Any]:
    """Evaluate EOD price movement & trailing 20-day volume spike alerts using configurable thresholds."""
    extras = _parse_extra_tickers(extra_tickers)

    with read_db() as conn:
        snapshot_at = get_latest_snapshot_timestamp(conn)
        comp_rows = conn.execute(
            """
            SELECT company_id, nse_ticker, company_name, sector
            FROM companies
            WHERE is_portfolio = 1 OR nse_ticker IN ({})
            """.format(",".join("?" for _ in extras) if extras else "''"),
            (*extras,),
        ).fetchall()

        candidate_rows: list[dict[str, Any]] = []
        latest_dates: list[str] = []
        seen_cids: set[str] = set()

        for c in comp_rows:
            cid = c["company_id"]
            seen_cids.add(cid)
            obs = conn.execute(
                """
                SELECT company_id, exchange, trading_date, close_price, prev_close,
                       daily_return_pct, volume, avg_volume_20d, volume_ratio_20d
                FROM market_observations
                WHERE company_id = ? AND exchange = 'NSE'
                ORDER BY trading_date DESC
                LIMIT ?
                """,
                (cid, lookback_days),
            ).fetchall()
            for o in obs:
                d = dict(o)
                d["nse_ticker"] = c["nse_ticker"]
                d["company_name"] = c["company_name"]
                d["sector"] = c["sector"]
                candidate_rows.append(d)
                latest_dates.append(d["trading_date"])

        # Add ad-hoc live watchlist bars
        for tk in extras:
            if tk in seen_cids:
                continue
            live = _get_live_or_cached_eod(tk)
            if live:
                for bar in (live.get("recent_bars") or [])[-lookback_days:]:
                    d = dict(bar)
                    d["company_id"] = tk
                    d["nse_ticker"] = tk
                    d["company_name"] = live["company"]["company_name"]
                    d["sector"] = live["company"]["sector"]
                    candidate_rows.append(d)
                    latest_dates.append(d["trading_date"])

    alerts = evaluate_anomalies(candidate_rows, vol_threshold=vol_threshold, price_threshold=price_threshold)
    # Deduplicate to keep highest-severity or latest session per company+date (already unique by company+date)
    alerts.sort(key=lambda x: (x["trading_date"], x["severity"] == "CRITICAL"), reverse=True)

    return {
        "snapshot_at": snapshot_at,
        "market_as_of": max(latest_dates, default="Unknown"),
        "lookback_sessions": lookback_days,
        "source_limitation": "Derived deterministically from Yahoo Finance EOD daily bars (.NS); trailing 20D avg volume strictly excludes day t.",
        "thresholds": {
            "vol_threshold": vol_threshold,
            "price_threshold": price_threshold,
        },
        "alert_count": len(alerts),
        "alerts": alerts,
    }


@router.post("/refresh")
def post_push_refresh(payload: RefreshRequest | None = None) -> dict[str, Any]:
    """
    Best-effort live check against NSE official corporate RSS feed and Yahoo EOD API.
    Caches live deltas in ephemeral /tmp SQLite and gracefully falls back on upstream failure.
    """
    now_ts = now_ist_iso()
    rss_status = "ok"
    yahoo_status = "ok"
    used_cached_fallback = False
    newly_cached_rss = 0
    refreshed_tickers = 0

    cache_conn = get_live_cache_connection()
    try:
        # 1. Poll NSE official announcements RSS
        try:
            rss_items, feed_url = fetch_nse_official_rss(timeout=6.0)
            for item in rss_items[:10]:
                subj = f"{item['title']} — {item['description']}"
                cls_res = classify_announcement(subj)
                fp = make_dedup_fingerprint(item["title"][:20], now_ts[:10], item["link"])
                entry = {
                    "announcement_id": f"rss_{fp[:16]}",
                    "company_id": item["title"][:24],
                    "nse_ticker": item["title"][:24],
                    "company_name": item["title"],
                    "exchange": "NSE",
                    "published_date": now_ts[:10],
                    "published_time": item.get("pub_date"),
                    "ingested_at": now_ts,
                    "data_origin": "live_rss_refresh",
                    "raw_subject": item["description"] or item["title"],
                    "event_category": cls_res["event_category"],
                    "priority": cls_res["priority"],
                    "materiality_score": cls_res["materiality_score"],
                    "materiality_explanation": cls_res["materiality_explanation"],
                    "short_summary": item["description"] or item["title"],
                    "is_routine": bool(cls_res["is_routine"]),
                    "source_ref": {
                        "source_name": "NSE Official Announcements RSS",
                        "retrieval_method": "nse_official_rss",
                        "original_url": item["link"] or feed_url,
                        "retrieved_at": now_ts,
                        "known_limitations": "Market-wide live NSE tape (latest ~3 exchange releases).",
                    },
                }
                cache_conn.execute(
                    """
                    INSERT OR REPLACE INTO live_rss_cache
                    (fingerprint, company_id, title, description, link, pub_date, fetched_at, payload_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        fp,
                        item["title"],
                        item["title"],
                        item["description"],
                        item["link"],
                        item["pub_date"],
                        now_ts,
                        json.dumps(entry),
                    ),
                )
                newly_cached_rss += 1
            cache_conn.commit()
        except Exception as exc:
            rss_status = f"fallback ({type(exc).__name__})"
            used_cached_fallback = True

        # 2. Check Yahoo EOD for requested or sample tickers
        tickers_to_check = (payload.tickers if payload and payload.tickers else ["HDFCBANK", "KAYNES", "SUNPHARMA"])[:5]
        for tk in tickers_to_check:
            clean_tk = tk.strip().upper()
            try:
                bars, src_meta = fetch_yahoo_eod_bars(clean_tk, exchange="NSE", range_str="3mo", timeout=6.0)
                enriched = compute_eod_metrics(bars)
                if enriched:
                    cache_payload = {
                        "company": {
                            "company_id": clean_tk,
                            "nse_ticker": clean_tk,
                            "company_name": src_meta.get("company_long_name") or clean_tk,
                            "sector": "Portfolio / Watchlist",
                            "market_cap_tier": "NSE Listed",
                            "statement_template": "corporate",
                            "is_portfolio": False,
                            "conviction_tier": "Refreshed",
                            "weight_pct": None,
                        },
                        "latest_eod": enriched[-1],
                        "recent_bars": enriched[-5:],
                    }
                    cache_conn.execute(
                        "INSERT OR REPLACE INTO live_market_cache (ticker, fetched_at, payload_json) VALUES (?, ?, ?)",
                        (clean_tk, now_ts, json.dumps(cache_payload)),
                    )
                    refreshed_tickers += 1
            except Exception as exc:
                yahoo_status = f"partial_fallback ({type(exc).__name__})"
                used_cached_fallback = True
        cache_conn.commit()
    finally:
        cache_conn.close()

    with read_db() as conn:
        snapshot_at = get_latest_snapshot_timestamp(conn)

    msg = (
        f"Live check completed ({newly_cached_rss} NSE RSS items, {refreshed_tickers} EOD feeds updated)."
        if not used_cached_fallback
        else f"Upstream live source throttled or unavailable; safely serving snapshot ({snapshot_at[:16]})."
    )

    return {
        "refreshed_at": now_ts,
        "snapshot_at": snapshot_at,
        "rss_status": rss_status,
        "yahoo_status": yahoo_status,
        "used_cached_fallback": used_cached_fallback,
        "newly_cached_items": newly_cached_rss,
        "refreshed_tickers": refreshed_tickers,
        "status_message": msg,
    }
