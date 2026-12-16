"""Automated tests for EOD return math, 20-day trailing average exclusion, null filtering, and dynamic alerts."""
from backend.extraction.market_math import compute_eod_metrics, evaluate_anomalies


def test_compute_eod_metrics_excludes_current_day_and_drops_invalid_bars():
    bars = [
        {"trading_date": f"2026-11-{d:02d}", "close_price": 100.0, "volume": 1000, "exchange": "NSE"}
        for d in range(1, 21)
    ]
    # Add an unsettled / null bar and a zero-volume bar that MUST be dropped
    bars.append({"trading_date": "2026-11-21", "close_price": None, "volume": 5000, "exchange": "NSE"})
    bars.append({"trading_date": "2026-11-22", "close_price": 101.0, "volume": 0, "exchange": "NSE"})
    # Day 21 valid: +5.0% return and 2.5x volume (2500 / 1000 average of prior 20 days)
    bars.append({"trading_date": "2026-11-23", "close_price": 105.0, "volume": 2500, "exchange": "NSE"})

    enriched = compute_eod_metrics(bars)
    assert len(enriched) == 21
    latest = enriched[-1]
    assert latest["trading_date"] == "2026-11-23"
    assert latest["daily_return_pct"] == 5.0
    assert latest["avg_volume_20d"] == 1000.0
    assert latest["volume_ratio_20d"] == 2.5


def test_evaluate_anomalies_respects_configurable_thresholds():
    rows = [
        {
            "company_id": "SUNPHARMA",
            "nse_ticker": "SUNPHARMA",
            "company_name": "Sun Pharma",
            "sector": "Pharma",
            "exchange": "NSE",
            "trading_date": "2026-12-14",
            "close_price": 1750.0,
            "prev_close": 1693.7,
            "daily_return_pct": 3.32,
            "volume": 5200000,
            "avg_volume_20d": 1990000.0,
            "volume_ratio_20d": 2.61,
        }
    ]
    # Default 2.0x / 3.0% -> CRITICAL (both breached)
    default_alerts = evaluate_anomalies(rows, vol_threshold=2.0, price_threshold=3.0)
    assert len(default_alerts) == 1
    assert default_alerts[0]["severity"] == "CRITICAL"
    assert set(default_alerts[0]["alert_types"]) == {"unusual_volume", "price_move"}

    # Strict 3.5x / 5.0% -> 0 alerts
    strict_alerts = evaluate_anomalies(rows, vol_threshold=3.5, price_threshold=5.0)
    assert len(strict_alerts) == 0
