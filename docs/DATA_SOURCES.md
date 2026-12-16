# FINN — Data Sources & Provenance Integrity

FINN separates **raw public exchange disclosures**, **market observations**, **discovery indexes**, and **synthetic demonstration network data**. Every displayed financial number and corporate event traces back to a recorded `source_references` entry.

---

## 1. Source Inventory & Retrieval Compliance

| Source | Data Provided | Retrieval Method | Coverage & Freshness | Known Limitations & Compliance Guardrails |
|---|---|---|---|---|
| **BSE Corporate Filing Archives** (`bseindia.com/stockinfo/AnnPdfOpen.aspx`, `AttachHis/`) | Primary Regulation 30 announcements, Annexure director profiles, Quarterly Results, Concall Transcripts, Annual Reports | Direct HTTP PDF fetch (`PyMuPDF` parsing) | 110 Reg 30 PDFs + 30 Pull presentations/transcripts across Nov–Dec 2026 & Q3 FY26–Q2 FY27 | Official exchange JSON listing API (`api.bseindia.com`) returned HTTP 403 and is **not circumvented**. Filing timestamps generally carry calendar date only (`Date-level`). |
| **NSE Archive PDFs & Official RSS** (`nsearchives.nseindia.com`) | Primary NSE filing PDFs + live market-wide announcement RSS (`Online_announcements.xml`) | Direct HTTP PDF & XML RSS fetch (`POST /api/push/refresh`) | Live latest ~3 market-wide items + CDSL/HCLTech primary PDFs | Official `nseindia.com/api/*` returned HTTP 403 and is **not bypassed**. RSS feed only surfaces the most recent handful of market-wide filings. |
| **Company IR PDFs** (`hdfc.bank.in`, `apollohospitals.com`, `b.zmtcdn.com`) | Official quarterly earnings presentations & shareholder letters | Direct HTTP PDF fetch | HDFC Bank Q1–Q2 FY27 presentations, Eternal Q2 FY27 shareholder letter | Some corporate CDNs (e.g., `tcs.com`, `wipro.com`) enforce automated WAF HTTP 403; FINN falls back cleanly to BSE/NSE archive filings where available. |
| **Public Document Link Index** (`screener.in/company/*/`) | Discovery index of primary BSE/NSE/IR PDF URLs and exchange filing dates | Polite single-threaded HTTP (`>=2.0s` delay in batch) parsing `#documents` anchors only | 22 seeded companies + best-effort ad-hoc NSE tickers | **Strict ToS Compliance:** Screener financial ratios, compiled tables, and AI-appended announcement blurbs are **stripped and never stored or displayed**. All displayed numbers/text come strictly from parsing official primary PDFs. |
| **Yahoo Finance EOD Chart** (`query1.finance.yahoo.com`, `yfinance`) | End-of-day OHLCV bars for `.NS` (NSE) and `.BO` (BSE) | `yfinance` (offline batch) + `httpx` v8 chart JSON (live ad-hoc/refresh) | 60 trading sessions (~1,364 valid bars; latest settled EOD bar `2026-12-15`) | **Unofficial & unlicensed delayed EOD source.** Unsettled in-session/null bars are dropped deterministically. May experience datacentre IP throttling on cloud runtimes (mitigated via cached snapshot fallback). |
| **Synthetic Investor Network** (`data/seeds/synthetic_network.json`) | Fictional contacts, employment histories, alma maters, and 1st/2nd-deg edges | Local versioned JSON seed (`is_synthetic=1`) | 42 fictional profiles (39 active + 3 fuzzy-name collision traps) | **100% synthetic demonstration data.** Real executives appear solely via public roles/histories disclosed inside official SEBI Reg 30 PDFs. |

---

## 2. Timestamp & Origin Honesty

Every Push announcement and API response explicitly preserves three distinct metadata fields so historical seeded filings are never disguised as newly received alerts:
1. **`published_date` / `published_time`:** Official exchange disclosure date (and time where verifiable in RSS/header; otherwise clearly labeled `Date-level`).
2. **`ingested_at`:** Exact IST timestamp when FINN downloaded and parsed the PDF.
3. **`data_origin`:** `'seeded_historical'` (snapshot build) vs. `'live_rss_refresh'` (runtime refresh).

---

## 3. Primary-Source Pull Discipline

FINN enforces zero broker research, zero news commentary, and zero pretrained LLM priors in Pull:
- **Deep-Verified Anchors (`KAYNES`, `SUNPHARMA`, `HDFCBANK`):** Multi-quarter figures (`Q3 FY26` – `Q2 FY27`), Cash Quality (`OCF` & `Cash Conversion %`), and *Narrative vs. Numbers* audits verified page-by-page against cached primary PDFs (`confidence = 'verified'`).
- **Primary-Headline Seeded Companies (`CLEAN`, `ITC`, `CDSL`, `CHOLAFIN`, `HCLTECH`, `APOLLOHOSP`):** Verified primary metrics from Q2 FY27 filings/presentations (including Consolidated & Standalone separation on `CLEAN` and `ITC`, and 5 quarters on `CDSL`).
- **Honest Gaps:** Clean Science's raw Reg 33 filing uses a noisy embedded scan OCR layer, so verified figures come from its digital Q2 Presentation (`p.6`) with an explicit transparency note; HAL's 13 Nov executive appointment PDF contains no biographical annexure and displays `"Biographical profile not disclosed in this exchange filing"`; Consolidated quarterly breakdowns absent from HDFC Bank's Earnings Presentation render an explicit unavailable notice rather than mixing in Standalone metrics.
- **Generalized Unseen NSE Tickers:** Searching any unseen valid symbol (e.g., `WIPRO`) fetches live `.NS` EOD data and attempts bounded (`<8s`) deterministic extraction on discovered primary PDFs, labeling any parsed rows `'unverified_auto'` with direct PDF URLs and leaving unparsed metrics blank.
