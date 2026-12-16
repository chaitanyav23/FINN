"""Deterministic end-of-day price return, trailing volume ratio, and anomaly calculations."""
from __future__ import annotations

import math
from typing import Any


def compute_eod_metrics(bars: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Compute deterministic daily percentage return and 20-day trailing average volume ratio.

    Rules:
    - Drops invalid / non-finalized bars where close is null/NaN or volume <= 0.
    - Sorts chronologically ascending by trading_date.
    - Trailing 20-day average volume strictly excludes day t: mean(volume[max(0, i-20) : i]).
    """
    valid: list[dict[str, Any]] = []
    for bar in bars:
        close = bar.get("close_price")
        vol = bar.get("volume")
        tdate = bar.get("trading_date")
        if not tdate or close is None or vol is None:
            continue
        try:
            c_val = float(close)
            v_val = int(vol)
        except (TypeError, ValueError):
            continue
        if math.isnan(c_val) or math.isinf(c_val) or c_val <= 0 or v_val <= 0:
            continue
        item = dict(bar)
        item["close_price"] = round(c_val, 4)
        item["volume"] = v_val
        valid.append(item)

    valid.sort(key=lambda x: str(x["trading_date"]))

    enriched: list[dict[str, Any]] = []
    for i, bar in enumerate(valid):
        item = dict(bar)
        if i > 0:
            prev_close = valid[i - 1]["close_price"]
            ret_pct = ((bar["close_price"] - prev_close) / prev_close) * 100.0
            item["prev_close"] = round(prev_close, 4)
            item["daily_return_pct"] = round(ret_pct, 2)
        else:
            item["prev_close"] = None
            item["daily_return_pct"] = None

        lookback_start = max(0, i - 20)
        prior_vols = [valid[j]["volume"] for j in range(lookback_start, i)]
        if len(prior_vols) >= 5:
            avg_vol = sum(prior_vols) / len(prior_vols)
            ratio = bar["volume"] / avg_vol if avg_vol > 0 else None
            item["avg_volume_20d"] = round(avg_vol, 2)
            item["volume_ratio_20d"] = round(ratio, 2) if ratio is not None else None
        else:
            item["avg_volume_20d"] = None
            item["volume_ratio_20d"] = None

        enriched.append(item)

    return enriched


def evaluate_anomalies(
    latest_rows: list[dict[str, Any]],
    vol_threshold: float = 2.0,
    price_threshold: float = 3.0,
) -> list[dict[str, Any]]:
    """Evaluate EOD observations against configurable volume multiplier & absolute price return thresholds."""
    alerts: list[dict[str, Any]] = []
    for row in latest_rows:
        ret = row.get("daily_return_pct")
        vratio = row.get("volume_ratio_20d")
        avg_vol = row.get("avg_volume_20d")
        vol = row.get("volume")
        close = row.get("close_price")
        prev_close = row.get("prev_close")

        alert_types: list[str] = []
        reasons: list[str] = []

        if vratio is not None and vratio >= vol_threshold:
            alert_types.append("unusual_volume")
            reasons.append(
                f"Volume {vol:,} is {vratio:.2f}x the trailing 20-session average ({avg_vol:,.0f}) [threshold >= {vol_threshold:.1f}x]"
            )

        if ret is not None and abs(ret) >= price_threshold:
            alert_types.append("price_move")
            direction = "+" if ret >= 0 else ""
            reasons.append(
                f"Daily move {direction}{ret:.2f}% (Rs {close:,.2f} vs prev Rs {prev_close:,.2f}) [threshold >= +/-{price_threshold:.1f}%]"
            )

        if not alert_types:
            continue

        severity = "CRITICAL" if len(alert_types) == 2 or (vratio or 0) >= vol_threshold * 1.5 or abs(ret or 0) >= price_threshold * 1.5 else "HIGH"
        alerts.append(
            {
                "company_id": row["company_id"],
                "nse_ticker": row.get("nse_ticker", row["company_id"]),
                "company_name": row.get("company_name", row["company_id"]),
                "sector": row.get("sector", ""),
                "exchange": row.get("exchange", "NSE"),
                "trading_date": row["trading_date"],
                "close_price": close,
                "prev_close": prev_close,
                "daily_return_pct": ret,
                "volume": vol,
                "avg_volume_20d": avg_vol,
                "volume_ratio_20d": vratio,
                "alert_types": alert_types,
                "severity": severity,
                "explanation": "; ".join(reasons),
            }
        )

    alerts.sort(
        key=lambda a: (
            1 if a["severity"] == "CRITICAL" else 0,
            max(a.get("volume_ratio_20d") or 0.0, abs(a.get("daily_return_pct") or 0.0)),
        ),
        reverse=True,
    )
    return alerts
