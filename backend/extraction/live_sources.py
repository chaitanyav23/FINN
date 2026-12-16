"""Legitimate public data-source clients: Yahoo EOD, NSE official RSS, and primary PDF discovery."""
from __future__ import annotations

import hashlib
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup

from backend.config import HTTP_TIMEOUT_SEC, PDF_CACHE_DIR, USER_AGENT

IST = timezone(timedelta(hours=5, minutes=30))

ALLOWED_PRIMARY_PDF_HOSTS = (
    "bseindia.com",
    "www.bseindia.com",
    "nsearchives.nseindia.com",
    "archives.nseindia.com",
    "tcs.com",
    "www.tcs.com",
    "hcltech.com",
    "www.hcltech.com",
    "wipro.com",
    "www.wipro.com",
    "infosys.com",
    "www.infosys.com",
    "sunpharma.com",
    "www.sunpharma.com",
    "hdfcbank.com",
    "www.hdfcbank.com",
    "kaynestechnology.co.in",
    "www.kaynestechnology.co.in",
)


def now_ist_iso() -> str:
    """Return current IST ISO-8601 timestamp."""
    return datetime.now(IST).replace(microsecond=0).isoformat()


def is_primary_pdf_url(url: str) -> bool:
    """Verify URL points to an exchange archive or company IR primary PDF rather than aggregator pages."""
    if not url or not url.startswith("http"):
        return False
    low = url.lower()
    if "screener.in" in low:
        return False
    return (
        "bseindia.com/stockinfo/annpdfopen.aspx" in low
        or "bseindia.com/xml-data/corpfiling/" in low
        or "bseindia.com/bseplus/annualreport/" in low
        or "nsearchives.nseindia.com/" in low
        or low.split("#")[0].endswith(".pdf")
    )


def fetch_yahoo_eod_bars(
    ticker: str,
    exchange: str = "NSE",
    range_str: str = "3mo",
    timeout: float = HTTP_TIMEOUT_SEC,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """
    Fetch EOD OHLCV bars from Yahoo Finance chart JSON endpoint (.NS or .BO).
    Returns (bars, source_metadata). Never fabricates missing prices.
    """
    suffix = ".BO" if exchange.upper() == "BSE" else ".NS"
    clean_symbol = ticker.strip().upper().removesuffix(".NS").removesuffix(".BO")
    yahoo_symbol = f"{clean_symbol}{suffix}"
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{yahoo_symbol}?range={range_str}&interval=1d"
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}

    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        resp = client.get(url, headers=headers)
        resp.raise_for_status()
        payload = resp.json()

    result_list = (payload.get("chart") or {}).get("result") or []
    if not result_list:
        raise ValueError(f"No Yahoo Finance chart data returned for {yahoo_symbol}")

    result = result_list[0]
    meta = result.get("meta") or {}
    timestamps = result.get("timestamp") or []
    quote = ((result.get("indicators") or {}).get("quote") or [{}])[0]

    opens = quote.get("open") or []
    highs = quote.get("high") or []
    lows = quote.get("low") or []
    closes = quote.get("close") or []
    volumes = quote.get("volume") or []

    bars: list[dict[str, Any]] = []
    for idx, ts in enumerate(timestamps):
        dt = datetime.fromtimestamp(int(ts), tz=IST).strftime("%Y-%m-%d")
        c = closes[idx] if idx < len(closes) else None
        v = volumes[idx] if idx < len(volumes) else None
        if c is None or v is None or int(v) <= 0:
            continue
        bars.append(
            {
                "trading_date": dt,
                "open_price": round(float(opens[idx]), 4) if idx < len(opens) and opens[idx] is not None else None,
                "high_price": round(float(highs[idx]), 4) if idx < len(highs) and highs[idx] is not None else None,
                "low_price": round(float(lows[idx]), 4) if idx < len(lows) and lows[idx] is not None else None,
                "close_price": round(float(c), 4),
                "volume": int(v),
                "exchange": exchange.upper(),
            }
        )

    src_meta = {
        "source_name": f"Yahoo Finance EOD ({yahoo_symbol})",
        "retrieval_method": "yahoo_chart_v8",
        "original_url": url,
        "retrieved_at": now_ist_iso(),
        "company_long_name": meta.get("longName") or meta.get("shortName") or clean_symbol,
        "currency": meta.get("currency", "INR"),
        "data_coverage": f"{len(bars)} trading sessions ({range_str}, daily EOD)",
        "known_limitations": "Unofficial delayed EOD data; subject to split/dividend adjustments and cloud rate-limits.",
    }
    return bars, src_meta


def fetch_nse_official_rss(timeout: float = HTTP_TIMEOUT_SEC) -> tuple[list[dict[str, Any]], str]:
    """Fetch official NSE corporate announcements RSS feed (returns items + feed URL)."""
    url = "https://nsearchives.nseindia.com/content/RSS/Online_announcements.xml"
    headers = {"User-Agent": USER_AGENT, "Accept": "application/xml,text/xml"}
    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        resp = client.get(url, headers=headers)
        resp.raise_for_status()
        xml_text = resp.text

    root = ET.fromstring(xml_text)
    items: list[dict[str, Any]] = []
    for item in root.findall("./channel/item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        desc = (item.findtext("description") or "").strip()
        pub_date = (item.findtext("pubDate") or "").strip()
        items.append(
            {
                "title": title,
                "link": link,
                "description": desc,
                "pub_date": pub_date,
            }
        )
    return items, url


def _parse_screener_doc_date(raw_text: str) -> str | None:
    """Parse exchange filing date token from document link label (taking the filing date just before ' - ')."""
    head = raw_text.split(" - ", 1)[0]
    matches_full = list(re.finditer(r"\b(\d{1,2})\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+(\d{4})\b", head, re.I))
    if matches_full:
        m_full = matches_full[-1]
        try:
            dt = datetime.strptime(f"{m_full.group(1)} {m_full.group(2)} {m_full.group(3)}", "%d %b %Y")
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            pass

    matches_short = list(re.finditer(r"\b(\d{1,2})\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\b", head, re.I))
    if matches_short:
        m_short = matches_short[-1]
        try:
            month_str = m_short.group(2).title()
            dt = datetime.strptime(f"{m_short.group(1)} {month_str} 2026", "%d %b %Y")
            # Clamp future scheduled meeting dates parsed out of titles to snapshot year/day
            if dt.date() > datetime(2026, 12, 17).date():
                return "2026-12-16"
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            pass
    return None


def _extract_exchange_subject(anchor_text: str) -> str:
    """
    Extract ONLY the official exchange announcement heading/category and date before Screener's
    AI-appended summary separator (' - '), complying strictly with Screener ToS.
    """
    cleaned = " ".join(anchor_text.split())
    # Screener format: "<Exchange Subject> <DD Mon> - <Screener AI blurb>"
    m = re.match(r"^(.*?)\s+\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s*(?:\d{4})?\s*(?:-|$)", cleaned, re.I)
    if m and m.group(1).strip():
        return m.group(1).strip()
    if " - " in cleaned:
        return cleaned.split(" - ", 1)[0].strip()
    return cleaned[:160]


def discover_primary_document_links(
    ticker: str,
    timeout: float = HTTP_TIMEOUT_SEC,
    polite_delay_sec: float = 0.0,
) -> dict[str, Any]:
    """
    Discover primary BSE/NSE/IR PDF links from the public #documents directory for a ticker.
    STRICT ToS COMPLIANCE:
    - Reads ONLY company identity metadata and primary-PDF href URLs + exchange subject headers.
    - Discards all Screener compiled financial ratios, tables, and AI-generated blurbs.
    """
    if polite_delay_sec > 0:
        time.sleep(polite_delay_sec)

    clean_ticker = ticker.strip().upper()
    headers = {"User-Agent": USER_AGENT, "Accept": "text/html"}
    html_text = ""
    used_url = ""

    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        for suffix in ("consolidated/", ""):
            candidate_url = f"https://www.screener.in/company/{clean_ticker}/{suffix}"
            resp = client.get(candidate_url, headers=headers)
            if resp.status_code == 200 and 'id="documents"' in resp.text:
                html_text = resp.text
                used_url = candidate_url
                break

    if not html_text:
        return {"ticker": clean_ticker, "found": False, "announcements": [], "annual_reports": [], "concalls": []}

    soup = BeautifulSoup(html_text, "html.parser")
    h1 = soup.select_one("h1")
    company_name = h1.get_text(strip=True) if h1 else clean_ticker

    # Extract official BSE / NSE codes from company links if available
    bse_code = None
    for a in soup.select("a[href*='bseindia.com']"):
        m_bse = re.search(r"/(\d{6})/", a.get("href", ""))
        if m_bse:
            bse_code = m_bse.group(1)
            break

    docs_sec = soup.select_one("#documents")
    announcements: list[dict[str, Any]] = []
    annual_reports: list[dict[str, Any]] = []
    concalls: list[dict[str, Any]] = []

    if docs_sec:
        # Process section columns cleanly
        for col in docs_sec.select("div.documents, div.flex-column"):
            heading_el = col.select_one("h3")
            heading = heading_el.get_text(" ", strip=True).lower() if heading_el else ""
            if "announcement" in heading and not announcements:
                for a in col.select("a[href]"):
                    href = a.get("href", "").strip()
                    if not is_primary_pdf_url(href):
                        continue
                    raw_txt = " ".join(a.get_text(" ").split())
                    pub_date = _parse_screener_doc_date(raw_txt)
                    subject = _extract_exchange_subject(raw_txt)
                    announcements.append(
                        {
                            "url": href.split("#")[0],
                            "raw_subject": subject,
                            "published_date": pub_date,
                        }
                    )
            elif "annual report" in heading and not annual_reports:
                for a in col.select("a[href]"):
                    href = a.get("href", "").strip()
                    if not is_primary_pdf_url(href):
                        continue
                    label = " ".join(a.get_text(" ").split())
                    m_yr = re.search(r"(20\d{2})", label)
                    annual_reports.append(
                        {
                            "url": href.split("#")[0],
                            "title": label[:120],
                            "fiscal_year": f"FY{m_yr.group(1)[-2:]}" if m_yr else None,
                        }
                    )
            elif "concall" in heading and not concalls:
                for li in col.select("li"):
                    li_text = " ".join(li.get_text(" ").split())
                    pub_date = _parse_screener_doc_date(li_text)
                    m_yr = re.search(r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+(20\d{2})", li_text, re.I)
                    period_hint = f"{m_yr.group(1).title()} {m_yr.group(2)}" if m_yr else ""
                    for a in li.select("a[href]"):
                        href = a.get("href", "").strip()
                        link_label = a.get_text(" ", strip=True).lower()
                        if not is_primary_pdf_url(href):
                            continue
                        if "transcript" in link_label or "ppt" in link_label:
                            doc_type = "concall_transcript" if "transcript" in link_label else "investor_presentation"
                            concalls.append(
                                {
                                    "url": href.split("#")[0],
                                    "doc_type": doc_type,
                                    "title": f"{clean_ticker} {link_label.upper()} ({period_hint})".strip(),
                                    "period_hint": period_hint,
                                    "filing_date": pub_date,
                                }
                            )

    # Fallback: scan all anchors in #documents if CSS structure differed
    if docs_sec and not announcements:
        seen_urls: set[str] = set()
        for a in docs_sec.select("a[href]"):
            href = a.get("href", "").strip().split("#")[0]
            if not is_primary_pdf_url(href) or href in seen_urls:
                continue
            seen_urls.add(href)
            raw_txt = " ".join(a.get_text(" ").split())
            if "annual report" in raw_txt.lower():
                annual_reports.append({"url": href, "title": raw_txt[:120], "fiscal_year": None})
            elif raw_txt.lower() in ("transcript", "ppt"):
                concalls.append(
                    {
                        "url": href,
                        "doc_type": "concall_transcript" if raw_txt.lower() == "transcript" else "investor_presentation",
                        "title": f"{clean_ticker} {raw_txt.upper()}",
                        "period_hint": "",
                        "filing_date": None,
                    }
                )
            elif "annpdfopen" in href.lower() or "nsearchives" in href.lower():
                announcements.append(
                    {
                        "url": href,
                        "raw_subject": _extract_exchange_subject(raw_txt),
                        "published_date": _parse_screener_doc_date(raw_txt),
                    }
                )

    return {
        "ticker": clean_ticker,
        "found": True,
        "company_name": company_name,
        "bse_scrip_code": bse_code,
        "discovery_index_url": used_url,
        "announcements": announcements,
        "annual_reports": annual_reports,
        "concalls": concalls,
    }


def download_primary_pdf(
    url: str,
    cache_dir: Path | None = None,
    timeout: float = 30.0,
    client: httpx.Client | None = None,
) -> tuple[Path, str]:
    """
    Download an official primary PDF URL to local cache, verifying %PDF magic bytes.
    Includes polite backoff retries on transient exchange connection resets.
    Returns (local_pdf_path, sha256_hex).
    """
    target_dir = Path(cache_dir) if cache_dir else PDF_CACHE_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    clean_url = url.split("#")[0].strip()
    url_hash = hashlib.sha256(clean_url.encode("utf-8")).hexdigest()
    local_path = target_dir / f"{url_hash[:16]}.pdf"

    if local_path.exists() and local_path.stat().st_size > 100:
        raw = local_path.read_bytes()
        if raw[:4] == b"%PDF":
            return local_path, hashlib.sha256(raw).hexdigest()

    headers = {
        "User-Agent": USER_AGENT,
        "Referer": f"https://{urlparse(clean_url).netloc}/",
        "Accept": "application/pdf,*/*",
    }

    last_exc: Exception | None = None
    content = b""
    for attempt in range(3):
        try:
            if client is not None:
                resp = client.get(clean_url, headers=headers, timeout=timeout)
            else:
                with httpx.Client(timeout=timeout, follow_redirects=True) as tmp_client:
                    resp = tmp_client.get(clean_url, headers=headers)
            resp.raise_for_status()
            content = resp.content
            break
        except (httpx.ConnectError, httpx.RemoteProtocolError, httpx.ReadTimeout) as exc:
            last_exc = exc
            time.sleep(1.5 * (attempt + 1))
    else:
        assert last_exc is not None
        raise last_exc

    if not content[:5].startswith(b"%PDF"):
        raise ValueError(f"URL did not return a valid PDF stream: {clean_url}")

    local_path.write_bytes(content)
    return local_path, hashlib.sha256(content).hexdigest()
