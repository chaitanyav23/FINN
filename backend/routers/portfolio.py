"""Portfolio & watchlist market summary endpoints."""
from __future__ import annotations

import json
import re
from typing import Any

from fastapi import APIRouter, Query

from backend.config import DEFAULT_OWNER_ID
from backend.db import get_latest_snapshot_timestamp, get_live_cache_connection, read_db
from backend.extraction.live_sources import fetch_yahoo_eod_bars
from backend.extraction.market_math import compute_eod_metrics, evaluate_anomalies

router = APIRouter(prefix="/api", tags=["portfolio"])
TICKER_RE = re.compile(r"^[A-Z0-9&-]{1,20}$")


def _parse_extra_tickers(extra_tickers: str | None) -> list[str]:
    if not extra_tickers:
        return []
    out: list[str] = []
    for raw in extra_tickers.split(","):
        t = raw.strip().upper().removesuffix(".NS").removesuffix(".BO")
        if t and TICKER_RE.match(t) and t not in out:
            out.append(t)
    return out[:10]


def _get_live_or_cached_eod(ticker: str) -> dict[str, Any] | None:
    """Return latest EOD metric dict for an ad-hoc ticker via ephemeral /tmp cache or Yahoo v8."""
    cache_conn = get_live_cache_connection()
    try:
        row = cache_conn.execute(
            "SELECT payload_json FROM live_market_cache WHERE ticker = ?", (ticker,)
        ).fetchone()
        if row:
            return json.loads(row["payload_json"])

        bars, src_meta = fetch_yahoo_eod_bars(ticker, exchange="NSE", range_str="3mo")
        enriched = compute_eod_metrics(bars)
        if not enriched:
            return None
        latest = enriched[-1]
        payload = {
            "company": {
                "company_id": ticker,
                "nse_ticker": ticker,
                "bse_scrip_code": None,
                "company_name": src_meta.get("company_long_name") or ticker,
                "sector": "Ad-Hoc NSE Watchlist",
                "industry": "Live Lookup",
                "market_cap_tier": "Ad-Hoc",
                "statement_template": "corporate",
                "is_portfolio": False,
                "is_preindexed_adhoc": False,
                "conviction_tier": "Ad-Hoc",
                "weight_pct": None,
                "thesis_tag": "User-pinned NSE research ticker",
            },
            "latest_eod": latest,
            "recent_bars": enriched[-5:],
        }
        cache_conn.execute(
            "INSERT OR REPLACE INTO live_market_cache (ticker, fetched_at, payload_json) VALUES (?, ?, ?)",
            (ticker, src_meta["retrieved_at"], json.dumps(payload)),
        )
        cache_conn.commit()
        return payload
    except Exception:
        return None
    finally:
        cache_conn.close()


@router.get("/portfolio")
def get_portfolio(
    extra_tickers: str | None = Query(default=None, description="Comma-separated ad-hoc NSE tickers"),
    vol_threshold: float = Query(default=2.0, ge=1.0, le=10.0),
    price_threshold: float = Query(default=3.0, ge=0.5, le=20.0),
) -> dict[str, Any]:
    """Return investor portfolio holdings with latest EOD prices, volume ratios, and alert counts."""
    extras = _parse_extra_tickers(extra_tickers)

    with read_db() as conn:
        snapshot_at = get_latest_snapshot_timestamp(conn)
        rows = conn.execute(
            """
            SELECT c.*, p.weight_pct, p.conviction_tier, p.thesis_tag
            FROM companies c
            LEFT JOIN portfolio_holdings p
              ON p.company_id = c.company_id AND p.owner_id = ?
            WHERE c.is_portfolio = 1 OR c.nse_ticker IN ({})
            ORDER BY c.is_portfolio DESC, COALESCE(p.weight_pct, 0) DESC, c.nse_ticker ASC
            """.format(",".join("?" for _ in extras) if extras else "''"),
            (DEFAULT_OWNER_ID, *extras),
        ).fetchall()

        holdings: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        latest_eod_rows_for_anomalies: list[dict[str, Any]] = []

        for r in rows:
            cid = r["company_id"]
            seen_ids.add(cid)
            obs = conn.execute(
                """
                SELECT trading_date, open_price, high_price, low_price, close_price,
                       volume, prev_close, daily_return_pct, avg_volume_20d, volume_ratio_20d, exchange
                FROM market_observations
                WHERE company_id = ? AND exchange = 'NSE'
                ORDER BY trading_date DESC
                LIMIT 5
                """,
                (cid,),
            ).fetchall()
            latest = dict(obs[0]) if obs else None

            ann_cnt_row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM announcements WHERE company_id = ? AND is_routine = 0",
                (cid,),
            ).fetchone()
            mat_count = int(ann_cnt_row["cnt"]) if ann_cnt_row else 0

            if latest:
                latest_eod_rows_for_anomalies.append(
                    {
                        **latest,
                        "company_id": cid,
                        "nse_ticker": r["nse_ticker"],
                        "company_name": r["company_name"],
                        "sector": r["sector"],
                    }
                )

            holdings.append(
                {
                    "company_id": cid,
                    "nse_ticker": r["nse_ticker"],
                    "bse_scrip_code": r["bse_scrip_code"],
                    "company_name": r["company_name"],
                    "sector": r["sector"],
                    "market_cap_tier": r["market_cap_tier"],
                    "statement_template": r["statement_template"],
                    "is_portfolio": bool(r["is_portfolio"]),
                    "is_adhoc": not bool(r["is_portfolio"]),
                    "weight_pct": r["weight_pct"],
                    "conviction_tier": r["conviction_tier"] or "Watchlist",
                    "thesis_tag": r["thesis_tag"],
                    "latest_eod": latest,
                    "material_filing_count": mat_count,
                }
            )

        # Include unseen user-pinned ad-hoc NSE tickers from live/ephemeral cache
        for tk in extras:
            if tk in seen_ids:
                continue
            live = _get_live_or_cached_eod(tk)
            if live:
                latest = live["latest_eod"]
                latest_eod_rows_for_anomalies.append(
                    {
                        **latest,
                        "company_id": tk,
                        "nse_ticker": tk,
                        "company_name": live["company"]["company_name"],
                        "sector": live["company"]["sector"],
                    }
                )
                holdings.append(
                    {
                        **live["company"],
                        "is_adhoc": True,
                        "latest_eod": latest,
                        "material_filing_count": 0,
                    }
                )
            else:
                holdings.append(
                    {
                        "company_id": tk,
                        "nse_ticker": tk,
                        "bse_scrip_code": None,
                        "company_name": f"{tk} (Pending Live Data)",
                        "sector": "Ad-Hoc NSE Watchlist",
                        "market_cap_tier": "Ad-Hoc",
                        "statement_template": "corporate",
                        "is_portfolio": False,
                        "is_adhoc": True,
                        "weight_pct": None,
                        "conviction_tier": "Ad-Hoc",
                        "thesis_tag": "Added by investor",
                        "latest_eod": None,
                        "material_filing_count": 0,
                    }
                )

        anomalies = evaluate_anomalies(latest_eod_rows_for_anomalies, vol_threshold=vol_threshold, price_threshold=price_threshold)
        anomaly_by_cid = {a["company_id"]: a for a in anomalies}
        for h in holdings:
            anom = anomaly_by_cid.get(h["company_id"])
            h["has_anomaly"] = anom is not None
            h["anomaly_summary"] = anom["explanation"] if anom else None

        latest_market_date = max(
            (h["latest_eod"]["trading_date"] for h in holdings if h.get("latest_eod")),
            default="Unknown",
        )

    return {
        "owner_id": DEFAULT_OWNER_ID,
        "snapshot_at": snapshot_at,
        "market_as_of": latest_market_date,
        "market_data_note": "End-of-day (EOD) bars via Yahoo Finance (.NS/.BO); delayed & unofficial, never intraday.",
        "portfolio_count": sum(1 for h in holdings if h["is_portfolio"]),
        "total_count": len(holdings),
        "holdings": holdings,
    }
