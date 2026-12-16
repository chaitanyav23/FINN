# FINN — 10-Hour Autonomous Execution Plan

**Document Status:** Phase A Final Plan (Awaiting Owner Approval for Phase B)  
**Date:** 17 December 2026 (IST)  
**Target Repository:** `https://github.com/chaitanyav23/FINN` (`main` branch)  
**Incremental Infrastructure Budget:** **$0.00** (strictly verified free tiers, open-source libraries, and local preprocessing)  
**Companion Audit:** Reconciled 1-to-1 with [`docs/FEASIBILITY_AUDIT.md`](./FEASIBILITY_AUDIT.md)

---

## 1. Executive Summary

**FINN** is a mobile-first financial investment intelligence application for Indian public-markets investors that unifies three workflows into a single daily surface:

1. **Push (Proactive Triage):** Surfaces material corporate disclosures and configurable end-of-day (EOD) price/volume anomalies across an 18-stock NSE/BSE portfolio while collapsing routine compliance noise and enriching leadership/corporate events with primary-filing executive bios and warm network paths.
2. **Pull (Primary-Source Research):** Delivers on-demand company fundamentals, quarterly trajectories, cash conversion, and 4-quarter *Narrative vs. Numbers* audits grounded **exclusively** in primary regulatory disclosures (quarterly financial results filings, annual reports, and earnings-call transcripts)—with page-level evidence drawers and generalized live lookup for arbitrary valid NSE tickers.
3. **Network (Contextual Relationship Intelligence):** Resolves an owner-scoped synthetic professional graph against companies, sectors, competitors, and filing-named executives using multi-attribute entity resolution (`exact`, `probable`, `ambiguous`, `rejected`), surfacing explainable 1st- and 2nd-degree connections directly inside Push cards and Pull company views as well as via direct relationship queries.

### Reconciliation with the Original 7-Day Proposal & Feasibility Audit

The repository's Project Proposal PDF outlined a 7-day build using Supabase/Neon `pgvector`, Hugging Face Docker Spaces / Render, local Ollama bulk extraction, and cloud Gemini API synthesis. Empirical probing in `docs/FEASIBILITY_AUDIT.md` invalidated several of those assumptions for a $0, 10-hour delivery. This plan resolves every contradiction:

| Dimension | 7-Day Proposal Assumption | Phase A Empirical Audit Finding | Reconciled 10-Hour Engineering Decision |
|---|---|---|---|
| **Schedule** | 7 calendar days | Hard **10.0-hour** total budget (1.25h consumed in Phase A; 8.75h remaining for Phase B) | Vertical-slice modular monolith prioritizing end-to-end reliability across 18 portfolio + 4 pre-indexed ad-hoc tickers + generalized live NSE ticker engine. |
| **Backend Hosting** | Hugging Face Docker Spaces or Render Free | HF now requires paid PRO for new Docker Spaces; Render sleeps after 15m (~60s cold start) and expires free Postgres in 30 days. | **Unified single-project Vercel Hobby deployment**: Next.js App Router + FastAPI Python Serverless Function (`api/index.py`), zero cold-sleep containers, <100 MB Python runtime bundle. |
| **Database & Search** | Managed Postgres + `pgvector` | No Supabase/Neon credentials configured; vector DB explicitly optional in brief. | **Committed SQLite + FTS5 snapshot** (`data/finn.db`, opened read-only in serverless + `/tmp` ephemeral cache for live ad-hoc tickers), isolated behind a clean DB adapter ready for Phase 2 Postgres. |
| **LLM Inference** | Local Ollama (`Qwen2.5`) bulk + Gemini API live | Local `qwen2.5vl:3b` on 4 GB RTX 3050 took **70.9s load / 1.7 tok/s**; no cloud LLM API keys configured; Pull forbids LLM priors. | **Deterministic-first Python engine** (`PyMuPDF`, regex/SEBI LODR rules, FTS5). Zero runtime LLM dependency. Strict 10-min timebox in Hour 2 to test text-only `qwen2.5:1.5b` offline; abort immediately if <25 tok/s. |
| **Exchange & Aggregator Data** | Direct NSE/BSE scrapers + Screener PDFs | NSE/BSE JSON APIs return HTTP 403; BSE/NSE archive PDFs return HTTP 200; Screener ToS forbids reproducing Screener content. | Never bypass 403s. Never copy Screener tables, ratios, or AI summaries. Use Screener `#documents` **only** as a polite (≥2s) primary-PDF URL discovery directory; extract all displayed facts from official BSE/NSE/IR PDFs + Yahoo EOD. |

---

## 2. Requirement Prioritization

To guarantee a working, deployed product within 10.0 hours, requirements are ordered into three strict tiers:

- **Tier 0 — Non-Negotiable Core (Must pass 100% or product fails):**
  - Mobile-first UI (390×844 thumb-friendly navigation + desktop responsive rail) with **zero inert controls**.
  - Critical end-to-end acceptance loop: Real portfolio management-change filing (`HDFCBANK` 15 Dec 2026 directorate appointments & `SUNPHARMA` / `HAL` leadership events) → materiality classification → filing-sourced executive background → multi-attribute synthetic network match with 1st/2nd-degree path → 1-tap transition to primary-source Pull research page with clickable BSE/NSE PDF citations.
  - Deterministic EOD market anomaly calculation (price % move and volume vs. 20-day average) with user-configurable thresholds.
  - Primary-source Pull research with Consolidated vs. Standalone separation, honest missing-data indicators, and generalized NSE ticker lookup.
  - Strict owner/tenant isolation (`owner_id`) on private network tables and explicit `[SYNTHETIC DEMO]` labeling.
- **Tier 1 — Complete MVP Depth (Planned within the 8.75h Phase B budget):**
  - 18-company multi-sector portfolio + 4 pre-indexed out-of-portfolio ad-hoc tickers.
  - Deep 4-quarter trajectory + Cash Conversion + *Narrative vs. Numbers* transcript guidance tracking for **3 anchor companies** (`KAYNES`, `SUNPHARMA`, `HDFCBANK`) and latest-quarter primary-PDF headline extraction for remaining tickers.
  - Selectable Push digest windows (`24h` default, `48h`, `7d`, `30d`) with explicit publication vs. ingestion vs. snapshot timestamps and live NSE RSS + Yahoo EOD refresh trigger.
  - All four Network query modes (*Who knows this company?*, *Competitor/value-chain peers*, *Path to executive*, *Sector expertise map*).
- **Tier 2 — Stretch Goals (Attempted ONLY if Hours 1–8 finish ahead of schedule):**
  - Scheduled GitHub Actions cron workflow to refresh EOD market observations automatically.
  - Offline text-only `qwen2.5:1.5b` paraphrase polish on already-extracted transcript guidance snippets (strictly optional).
  - PDF page-snippet preview modal highlighting the exact bounding-box coordinates alongside the direct BSE/NSE `#page=N` PDF link.

---

## 3. Features Included (Mandatory MVP)

### 3.1 Portfolio & Coverage
- **18 Curated NSE/BSE Portfolio Companies** spanning 11 sectors and market-cap tiers, selected based on real Nov–Dec 2026 primary filings verified in the Feasibility Audit:
  1. `HDFCBANK` (Banking — Large) — *Anchor: 15 Dec 2026 Independent Director appointments with full Annexure II–IV bios*
  2. `KAYNES` (EMS / Electronics — Mid/Small) — *Anchor: 20 Nov 2026 Q2 FY27 transcript & explicit revenue/margin/order-book guidance*
  3. `SUNPHARMA` (Pharma — Large) — *Anchor: 11 Dec 2026 Organon M&A completion + 1 Dec 2026 API CEO resignation + transcripts*
  4. `TCS` (IT Services — Large)
  5. `RELIANCE` (Energy / Retail / Telecom — Large)
  6. `INFY` (IT Services — Large)
  7. `ITC` (FMCG / Enterprise — Large) — *14 Dec 2026 Happiest Minds block acquisition + Q2 FY27 results*
  8. `LT` (Engineering & Cap Goods — Large)
  9. `BHARTIARTL` (Telecom — Large)
  10. `APOLLOHOSP` (Healthcare — Large) — *14 Dec 2026 ₹72.25 Cr hospital capex acquisition + Q2 FY27 transcript*
  11. `HAL` (Defence — Large) — *9 Dec 2026 ₹650 Cr MoD order + 13 Nov CEO Helicopter Complex appointment (no bio in filing — tests honest missing-bio state)*
  12. `CHOLAFIN` (NBFC — Large/Mid) — *10 Dec 2026 ₹5,000 Cr QIP approval + 16 Dec GST penalty*
  13. `TRENT` (Retail — Large/Mid) — *16 Dec 2026 Director appointment postal ballot*
  14. `DIXON` (EMS / Consumer Durables — Mid) — *7 Dec 2026 Director appointments*
  15. `DEEPAKNTR` (Specialty Chemicals — Mid) — *2 Dec 2026 Polycarbonate capex & utilization update*
  16. `NAVINFLUOR` (Specialty Chemicals — Mid) — *11 Dec 2026 Stock split & auditor change*
  17. `SRF` (Chemicals — Mid) — *11 Dec 2026 Independent Director resignation & customs order*
  18. `CROMPTON` (Consumer Electricals — Mid/Small) — *5 & 11 Dec 2026 Solar order wins*
- **4 Pre-Indexed Out-of-Portfolio Ad-Hoc Demo Companies:** `HCLTECH` (IT), `ETERNAL` (Consumer Internet — 4 Dec M&A swap), `CDSL` (Market Infrastructure — 15 Dec MD clarification + board overlap with Anshula Kant), `CLEAN` (Specialty Chemicals — Q2/H1 FY27 results).
- **Dynamic Ad-Hoc NSE Ticker Support:** Users can enter any valid NSE symbol (e.g., `WIPRO`, `MARUTI`, `TITAN`, `BAJFINANCE`, `PERSISTENT`) to pin to their local watchlist and run live EOD market + primary-PDF discovery/extraction.

### 3.2 Push Layer
- **Windowed Corporate Filing Digest:** Selectable windows (`24h` default, `48h`, `7d`, `30d`) anchored transparently to the snapshot timestamp (with 1-tap expand cue when quiet windows have material items in `48h`/`7d`).
- **10 Normalized Event Categories:** `financial_results`, `mna_acquisitions`, `management_change`, `kmp_appointment_resignation`, `fundraising`, `major_capex`, `litigation_regulatory`, `board_meeting`, `investor_meeting`, `routine_admin` (plus order wins mapped cleanly under material business updates / capex-commercial).
- **Deterministic Materiality Engine:** Assigns `CRITICAL`, `HIGH`, `MEDIUM`, or `LOW (Routine)` priority with a human-readable rule explanation; collapses `routine_admin` filings into an expandable drawer by default.
- **Configurable Market Anomaly Alerts:** Real historical daily OHLCV via Yahoo Finance (`.NS` and `.BO` support), computing daily % return and current volume vs. trailing 20-trading-day mean volume. Interactive threshold controls (default `2.0×` volume, `±3.0%` price move).
- **Filing-to-Network Enrichment:** Automatically extracts incoming/outgoing executive names, DINs, roles, and filing-disclosed career histories on management filings, and matches M&A/capex/results events against company, competitor, and sector contacts.

### 3.3 Pull Layer
- **Company Header & Basis Control:** Sector, exchange codes (NSE/BSE), EOD price/volume badge with data-freshness timestamp, and strict `Consolidated | Standalone` basis selector.
- **Financial Snapshot & Quarterly Trajectory:**
  - Corporate template: `Revenue from Operations`, `EBITDA` (and `EBITDA Margin %`), `PBT`, `PAT`, `Operating Cash Flow (OCF)` (H1/annual where disclosed), and `Cash Conversion (OCF / EBITDA or OCF / PAT)`.
  - Banking/NBFC template (`HDFCBANK`, `CHOLAFIN`): `Total Income`, `Net Interest Income (NII)`, `Operating Profit (PPOP)`, `PBT`, `PAT`, with `EBITDA` explicitly marked `Not Applicable (Banking/NBFC)` rather than fabricated.
  - QoQ %, YoY %, and 4-quarter Recharts trajectory where multi-quarter primary PDFs exist.
- **Narrative vs. Numbers Module:** Side-by-side comparison of explicit management guidance vs. general commentary extracted from earnings-call transcripts (with speaker, period, and transcript page citation) compared against subsequent reported actuals (`Delivered`, `In-Line`, `Missed`, or `Pending Future Period`).
- **Primary-Source Evidence Drawer:** Clicking any financial figure or commentary claim opens its exact provenance card: document title, period, Consolidated/Standalone basis, unit, reported vs. calculated formula, verification confidence, verbatim snippet, and direct clickable BSE/NSE/IR PDF URL (`#page=N`).

### 3.4 Network Layer
- **Synthetic Relationship Graph (~45 Persons, ~110 Employment/Education Records):** Fictional investor contacts (`is_synthetic = 1`, `owner_id = 'investor_demo_01'`) spanning ex-colleagues, MBA/engineering classmates, industry operators, and sector advisors overlapping portfolio companies, competitors (e.g., Syrma SGS, Cipla, Asian Paints, ICICI Bank), suppliers, and executive career histories.
- **4 Structured Relationship Query Modes + Free-Text Search:**
  1. *Company & Value-Chain Coverage* (direct alumni, competitors, suppliers/customers)
  2. *Warm Path to Executive* (1st-degree or 2nd-degree `Investor → Contact → Shared Tenure/Board/Alma Mater → Target Executive`)
  3. *Sector & Theme Expertise Map* (EMS/Semiconductors, Banking & Credit, Specialty Chemicals, Pharma, Enterprise IT, Defence)
  4. *Reconnect Triggers* (dormant contacts whose former employer just filed a material event)
- **Auditable Entity Resolution Badges:** Displays match state (`Exact`, `Probable`, `Ambiguous — Needs Review`, and an inspectable `Rejected Collisions` audit log demonstrating why common-surname name-only matches were not merged).

---

## 4. Features Deliberately Excluded

To protect reliability within the 10-hour budget and comply with legal/cost boundaries, FINN **deliberately excludes**:

1. **Sub-second intraday market streaming & native iOS/Android push daemons** (EOD historical Yahoo Finance bars + responsive mobile web PWA shell used instead).
2. **OCR on scanned image-only legacy PDFs** (Tesseract is not installed; all sampled modern BSE/NSE filings have native text layers; image-only PDFs gracefully report `text_layer_unavailable`).
3. **Live LinkedIn or authenticated social-graph scraping** (strictly prohibited by platform ToS; prototype uses synthetic investor contacts paired with real executive bios disclosed inside SEBI Regulation 30 PDFs).
4. **Bypassing NSE/BSE anti-bot HTTP 403 endpoints** (zero cookie-spoofing or headless anti-bot evasion; primary exchange archive PDFs and official NSE RSS are used legitimately).
5. **Vector database (`pgvector`) & ungrounded AI chat** (SQLite FTS5 + deterministic structured extraction provides higher precision, zero hallucination, and <5ms latency; avoids generic "AI chatbot" slop).
6. **Brokerage account OAuth syncing & multi-user enterprise SSO** (schema implements `owner_id` tenant scoping; full OAuth2/RBAC documented in `docs/PHASE_2_ROADMAP.md`).
7. **Paid LLM APIs or runtime dependency on local workstation GPU** (deployed app runs 100% standalone in cloud serverless).

---

## 5. Architecture Diagram

```mermaid
flowchart TD
    subgraph Offline["LOCAL OFFLINE PIPELINE (Windows Python 3.12 — Build & Seed)"]
        YF["Yahoo Finance EOD (.NS / .BO)"] --> ETL["Deterministic Python ETL\n(scripts/build_snapshot.py)"]
        IDX["Document Link Discovery\n(Polite ≥2s BSE/NSE/IR Link Index + NSE Official RSS)"] --> PDFCACHE["Local PDF Cache (.cache/pdfs/)\nSHA-256 Deduplicated"]
        PDFCACHE --> PARSER["PyMuPDF + pdfplumber Parser\nTables · Reg 30 Bios · Transcript Chunks"]
        SYN["Synthetic Investor Graph\n(data/seeds/synthetic_network.json)"] --> ER["Multi-Signal Entity Resolution\n(RapidFuzz + Tenure/Org/DIN/Alma Mater)"]
        PARSER --> ETL
        ER --> ETL
        ETL --> DB[("Committed Read-Only Snapshot\ndata/finn.db (SQLite 3.45 + FTS5)")]
    end

    subgraph Cloud["UNIFIED VERCEL HOBBY DEPLOYMENT ($0 Single Project)"]
        UI["Mobile-First Next.js Frontend (App Router + Tailwind + Recharts)\nPush · Pull · Network · Evidence Drawer · LocalStorage Prefs"]
        API["FastAPI Serverless Backend (api/index.py)\nModular Services: push_svc · pull_svc · network_svc · live_lookup_svc"]
        RODB[("Bundled data/finn.db\n(mode=ro, <15 MB)")]
        TMPCACHE[("Ephemeral /tmp/finn_live.db\n(Live Ad-Hoc Ticker & Refresh Cache)")]

        UI <-->|"/api/* (Same-Origin JSON)"| API
        API --> RODB
        API <--> TMPCACHE
    end

    DB ==>|"Git Commit & Vercel Build"| RODB
    API -.->|"Best-Effort Live Refresh / Unseen NSE Ticker\n(Graceful Fallback to Snapshot on Failure)"| YF
    API -.->|"On-Demand Primary PDF Fetch (<8s timeout)"| BSEPDF["Official BSE / NSE / IR PDF URLs"]
    UI -.->|"Direct Primary Evidence Click (#page=N)"| BSEPDF
```

---

## 6. Technology Decisions and Alternatives

| Layer | Chosen Technology | Why Chosen (Reconciled with Audit) | Alternatives Rejected |
|---|---|---|---|
| **Architecture** | Modular Monolith (Single Repo, Single Vercel Project) | Zero CORS issues, atomic Git commits, one deployment URL, zero microservice orchestration overhead. | Separate Vercel + HF Spaces/Render (HF Docker requires paid PRO; Render has 60s cold starts). |
| **Frontend** | Next.js 14/15 (App Router), TypeScript, Tailwind CSS, shadcn/ui primitives, Recharts, Lucide | Matches architectural guidance; ideal for high-density mobile-first editorial UI and fast static/SSR shells. | Streamlit / Gradio (cannot achieve institutional editorial mobile UX; Gradio compute restricted on HF). |
| **Backend API** | Python 3.12 + FastAPI + Pydantic v2 | Already installed locally; zero-config ASGI support on Vercel Python runtime; clean schema validation. | Node-only backend (loses `PyMuPDF`, `RapidFuzz`, `NetworkX` Python ecosystem). |
| **Database & Search** | SQLite 3.45 + **FTS5** (`sqlite3` stdlib) behind thin repository layer | Verified FTS5 support locally; zero external credentials; 0ms network RTT; never expires after 30 days. | Render Free Postgres (30-day expiry); Supabase/Neon (unauthenticated in session); `pgvector` (unnecessary overhead). |
| **PDF Processing** | `PyMuPDF` (`fitz`) primary + `pdfplumber` (offline table fallback) | Fast C wheel (~45 MB, fits Vercel 500 MB limit), preserves exact page numbers, coordinates, and text blocks. | Tesseract OCR (not installed, slow, unnecessary for modern digital filings). |
| **Market Data** | `yfinance` (offline batch) + `httpx` Yahoo v8 chart JSON (serverless runtime) | Keeps serverless runtime bundle <100 MB by avoiding `pandas`/`numpy` in Vercel while computing identical EOD math. | Paid NSE/BSE market feeds ($0 budget constraint). |
| **Entity & Graph** | `RapidFuzz` + `NetworkX` + SQL joins | Already installed; deterministic multi-attribute scoring and instant shortest-path explanation on <1,000 nodes. | Neo4j (external infra overhead). |
| **Inference** | Deterministic Python rules + optional 10-min offline `qwen2.5:1.5b` test | Guaranteed speed, reproducibility, and zero hallucination; respects 4 GB VRAM limit measured in audit. | Paid OpenAI/Anthropic/Gemini APIs ($0 constraint); `qwen2.5vl:3b` (1.7 tok/s — too slow). |

---

## 7. Database Schema

All tables use portable SQL DDL compatible with both SQLite and PostgreSQL. Data provenance is strictly separated across five layers via `record_layer` / status columns (`raw`, `normalized`, `derived`, `llm_interpretation`, `verified`) so raw extracted values are **never overwritten**.

```sql
-- 1. Provenance & Pipeline Runs
CREATE TABLE ingestion_runs (
    run_id TEXT PRIMARY KEY,
    started_at TEXT NOT NULL,
    completed_at TEXT,
    pipeline_mode TEXT NOT NULL, -- 'offline_seed' | 'live_refresh' | 'adhoc_lookup'
    status TEXT NOT NULL,        -- 'running' | 'completed' | 'partial_fallback' | 'failed'
    notes TEXT
);

CREATE TABLE source_references (
    source_id TEXT PRIMARY KEY,
    source_name TEXT NOT NULL,      -- 'BSE Corporate Filing PDF' | 'NSE Archive PDF' | 'Company IR PDF' | 'Yahoo Finance EOD'
    retrieval_method TEXT NOT NULL, -- 'direct_pdf_http' | 'nse_official_rss' | 'yahoo_chart_v8' | 'manual_ir_curated'
    original_url TEXT NOT NULL,
    retrieved_at TEXT NOT NULL,
    sha256_hash TEXT,
    data_coverage TEXT,
    known_limitations TEXT,
    ingestion_run_id TEXT REFERENCES ingestion_runs(run_id)
);

-- 2. Companies & Portfolio
CREATE TABLE companies (
    company_id TEXT PRIMARY KEY,    -- NSE symbol e.g. 'HDFCBANK'
    nse_ticker TEXT UNIQUE NOT NULL,
    bse_scrip_code TEXT,
    company_name TEXT NOT NULL,
    sector TEXT NOT NULL,
    industry TEXT,
    market_cap_tier TEXT,           -- 'Large' | 'Mid' | 'Small'
    statement_template TEXT NOT NULL DEFAULT 'corporate', -- 'corporate' | 'banking_nbfc'
    is_portfolio INTEGER NOT NULL DEFAULT 0,
    is_preindexed_adhoc INTEGER NOT NULL DEFAULT 0,
    business_summary TEXT,
    summary_source_id TEXT REFERENCES source_references(source_id)
);

CREATE TABLE portfolio_holdings (
    holding_id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,         -- 'investor_demo_01'
    company_id TEXT NOT NULL REFERENCES companies(company_id),
    weight_pct REAL,
    conviction_tier TEXT,           -- 'Core' | 'Tactical' | 'Watch'
    thesis_tag TEXT,
    added_at TEXT NOT NULL,
    UNIQUE(owner_id, company_id)
);

-- 3. Market Observations & Alerts (Push)
CREATE TABLE market_observations (
    obs_id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL REFERENCES companies(company_id),
    exchange TEXT NOT NULL,         -- 'NSE' | 'BSE'
    trading_date TEXT NOT NULL,     -- 'YYYY-MM-DD'
    open_price REAL,
    high_price REAL,
    low_price REAL,
    close_price REAL NOT NULL,
    volume INTEGER NOT NULL,
    prev_close REAL,
    daily_return_pct REAL,          -- Derived deterministically
    avg_volume_20d REAL,            -- Derived trailing 20-session mean (excluding current day)
    volume_ratio_20d REAL,          -- Derived: volume / avg_volume_20d
    source_id TEXT NOT NULL REFERENCES source_references(source_id),
    UNIQUE(company_id, exchange, trading_date)
);

CREATE TABLE announcements (
    announcement_id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL REFERENCES companies(company_id),
    exchange TEXT NOT NULL,
    published_date TEXT NOT NULL,   -- 'YYYY-MM-DD'
    published_time TEXT,            -- Nullable when only date is verifiable
    ingested_at TEXT NOT NULL,
    data_origin TEXT NOT NULL,      -- 'seeded_historical' | 'live_rss_refresh'
    raw_subject TEXT NOT NULL,
    event_category TEXT NOT NULL,   -- 10 normalized categories
    priority TEXT NOT NULL,         -- 'CRITICAL' | 'HIGH' | 'MEDIUM' | 'ROUTINE'
    materiality_score INTEGER NOT NULL,
    materiality_explanation TEXT NOT NULL,
    short_summary TEXT NOT NULL,    -- Derived exclusively from primary PDF text
    is_routine INTEGER NOT NULL DEFAULT 0,
    dedup_fingerprint TEXT UNIQUE NOT NULL,
    document_id TEXT REFERENCES financial_documents(document_id),
    source_id TEXT NOT NULL REFERENCES source_references(source_id)
);

CREATE TABLE events (
    event_id TEXT PRIMARY KEY,
    announcement_id TEXT NOT NULL REFERENCES announcements(announcement_id),
    company_id TEXT NOT NULL REFERENCES companies(company_id),
    event_type TEXT NOT NULL,       -- 'executive_appointment' | 'executive_resignation' | 'mna' | 'capex' | 'fundraising' | 'litigation' | 'results'
    person_name_raw TEXT,
    person_din TEXT,
    role_title TEXT,
    effective_date TEXT,
    deal_value_inr_cr REAL,
    extracted_bio_snippet TEXT,     -- Verbatim / structured from filing Annexure
    page_number INTEGER,
    extraction_method TEXT NOT NULL -- 'deterministic_rule' | 'verified_primary'
);

CREATE TABLE alert_rules (
    rule_id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    rule_type TEXT NOT NULL,        -- 'volume_spike' | 'price_move' | 'material_filing'
    volume_multiplier_threshold REAL DEFAULT 2.0,
    price_change_pct_threshold REAL DEFAULT 3.0,
    min_priority TEXT DEFAULT 'HIGH',
    is_active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE alerts (
    alert_id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    company_id TEXT NOT NULL REFERENCES companies(company_id),
    alert_type TEXT NOT NULL,       -- 'unusual_volume' | 'price_move' | 'material_filing'
    triggered_at TEXT NOT NULL,
    observation_date TEXT NOT NULL,
    severity TEXT NOT NULL,
    headline TEXT NOT NULL,
    explanation TEXT NOT NULL,
    metric_value REAL,
    threshold_value REAL,
    announcement_id TEXT REFERENCES announcements(announcement_id),
    obs_id TEXT REFERENCES market_observations(obs_id)
);

-- 4. Primary Documents, Chunks, Financial Facts & Commentary (Pull)
CREATE TABLE financial_documents (
    document_id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL REFERENCES companies(company_id),
    doc_type TEXT NOT NULL,         -- 'quarterly_results' | 'annual_report' | 'concall_transcript' | 'reg30_filing' | 'investor_presentation'
    title TEXT NOT NULL,
    fiscal_year TEXT,               -- e.g. 'FY27'
    fiscal_quarter TEXT,            -- e.g. 'Q2FY27'
    period_end_date TEXT,
    filing_date TEXT,
    page_count INTEGER,
    parse_status TEXT NOT NULL,     -- 'parsed' | 'metadata_only' | 'text_layer_unavailable'
    source_id TEXT NOT NULL REFERENCES source_references(source_id)
);

CREATE TABLE document_chunks (
    chunk_id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL REFERENCES financial_documents(document_id),
    company_id TEXT NOT NULL REFERENCES companies(company_id),
    page_number INTEGER NOT NULL,
    section_heading TEXT,
    reporting_period TEXT,
    speaker_name TEXT,
    speaker_role TEXT,
    chunk_text TEXT NOT NULL
);

CREATE VIRTUAL TABLE document_chunks_fts USING fts5(
    chunk_id UNINDEXED,
    company_id UNINDEXED,
    chunk_text,
    section_heading
);

CREATE TABLE financial_facts (
    fact_id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL REFERENCES companies(company_id),
    metric TEXT NOT NULL,           -- 'revenue' | 'ebitda' | 'ebitda_margin_pct' | 'pbt' | 'pat' | 'ocf' | 'cash_conversion_pct' | 'nii' | 'ppop'
    period_label TEXT NOT NULL,     -- 'Q2 FY27' | 'Q1 FY27' | 'Q2 FY26' | 'H1 FY27' | 'FY26'
    period_end_date TEXT NOT NULL,
    duration_months INTEGER NOT NULL, -- 3 for quarterly, 6 for half-year, 12 for annual
    basis TEXT NOT NULL,            -- 'Consolidated' | 'Standalone' (NEVER MIXED)
    raw_value_text TEXT,            -- Untouched string from PDF table
    value REAL NOT NULL,
    unit TEXT NOT NULL,             -- 'INR Cr' | 'INR Mn' | 'INR Lakhs' | '%'
    normalized_inr_cr REAL,         -- Derived for same-basis charting only
    record_layer TEXT NOT NULL,     -- 'raw_extracted' | 'derived_calculation' | 'manually_verified'
    is_reported INTEGER NOT NULL,   -- 1 = directly reported, 0 = calculated (formula stored)
    calculation_formula TEXT,
    confidence TEXT NOT NULL,       -- 'verified' | 'high_auto' | 'unverified_auto'
    document_id TEXT NOT NULL REFERENCES financial_documents(document_id),
    page_number INTEGER NOT NULL,
    evidence_snippet TEXT NOT NULL
);

CREATE TABLE management_commentary (
    commentary_id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL REFERENCES companies(company_id),
    source_period TEXT NOT NULL,    -- Period when statement was made e.g. 'Q4 FY26' / 'Q1 FY27'
    target_period TEXT,             -- Period guided for e.g. 'FY27' / 'Q2 FY27'
    commentary_type TEXT NOT NULL,  -- 'explicit_guidance' | 'general_commentary'
    topic TEXT NOT NULL,            -- 'revenue_growth' | 'margin' | 'capex' | 'order_book' | 'performance_driver'
    speaker_name TEXT,
    speaker_role TEXT,
    verbatim_quote TEXT NOT NULL,
    interpreted_claim TEXT NOT NULL,
    actual_outcome_summary TEXT,    -- Grounded comparison vs financial_facts
    delivery_status TEXT,           -- 'delivered' | 'in_line' | 'diverged' | 'tracking_pending'
    linked_fact_id TEXT REFERENCES financial_facts(fact_id),
    extraction_method TEXT NOT NULL,-- 'deterministic_rule' | 'local_llm' | 'verified_primary'
    confidence TEXT NOT NULL,
    document_id TEXT NOT NULL REFERENCES financial_documents(document_id),
    page_number INTEGER NOT NULL
);

-- 5. Network & Multi-Attribute Entity Resolution (STRICTLY TENANT-SCOPED WHERE PRIVATE)
CREATE TABLE persons (
    person_id TEXT PRIMARY KEY,
    canonical_name TEXT NOT NULL,
    normalized_name TEXT NOT NULL,
    person_kind TEXT NOT NULL,      -- 'filing_executive_real' | 'synthetic_contact'
    is_synthetic INTEGER NOT NULL,  -- 1 for all mock contacts, 0 for real executives from filings
    din TEXT,                       -- Director Identification Number where disclosed in filing
    current_role TEXT,
    current_organization TEXT,
    alma_mater TEXT,                -- JSON array or delimited canonical institutions
    sector_tags TEXT,               -- Delimited sector expertise tags
    bio_summary TEXT,
    source_id TEXT REFERENCES source_references(source_id) -- Required when person_kind='filing_executive_real'
);

CREATE TABLE employment_history (
    employment_id TEXT PRIMARY KEY,
    person_id TEXT NOT NULL REFERENCES persons(person_id),
    organization_name TEXT NOT NULL,
    normalized_org TEXT NOT NULL,
    mapped_company_id TEXT REFERENCES companies(company_id),
    org_relationship_to_portfolio TEXT, -- 'portfolio_company' | 'adhoc_company' | 'competitor' | 'supplier_customer' | 'regulator_institution'
    related_portfolio_company_id TEXT REFERENCES companies(company_id),
    role_title TEXT NOT NULL,
    start_year INTEGER,
    end_year INTEGER,               -- NULL = present
    source_type TEXT NOT NULL       -- 'reg30_annexure' | 'synthetic_seed'
);

-- Private Investor-Owned Tables (MUST ALWAYS FILTER BY owner_id; NEVER EXPOSED ON PUBLIC ENDPOINTS)
CREATE TABLE contacts (
    contact_id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,         -- Tenant isolation key: 'investor_demo_01'
    person_id TEXT NOT NULL REFERENCES persons(person_id),
    relationship_degree INTEGER NOT NULL, -- 1 or 2
    bridge_contact_id TEXT REFERENCES contacts(contact_id), -- Populated for 2nd-degree contacts
    how_known TEXT NOT NULL,        -- e.g. 'Ex-colleague at SBI Treasury (2016–2019)'
    relationship_strength REAL NOT NULL, -- 0.0 to 1.0
    last_interaction_date TEXT,
    is_synthetic INTEGER NOT NULL DEFAULT 1,
    UNIQUE(owner_id, person_id)
);

CREATE TABLE relationships (
    relationship_id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    from_person_id TEXT NOT NULL REFERENCES persons(person_id),
    to_person_id TEXT NOT NULL REFERENCES persons(person_id),
    edge_type TEXT NOT NULL,        -- 'investor_direct' | 'co_employment' | 'board_overlap' | 'alma_mater' | 'industry_counterpart'
    shared_context TEXT NOT NULL,   -- Explicit explanation with years/org
    overlap_start_year INTEGER,
    overlap_end_year INTEGER,
    confidence_score REAL NOT NULL,
    match_status TEXT NOT NULL      -- 'exact' | 'probable' | 'ambiguous' | 'rejected'
);

CREATE TABLE entity_matches (
    match_id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    source_entity_label TEXT NOT NULL, -- Raw string from filing e.g. 'Mrs. Anshula Kant (DIN: 06998644)'
    candidate_person_id TEXT NOT NULL REFERENCES persons(person_id),
    name_similarity REAL NOT NULL,
    employer_match INTEGER NOT NULL,
    tenure_overlap INTEGER NOT NULL,
    identifier_match INTEGER NOT NULL, -- DIN / exact org+role
    education_match INTEGER NOT NULL,
    composite_score REAL NOT NULL,
    resolution_decision TEXT NOT NULL, -- 'exact' | 'probable' | 'ambiguous' | 'rejected'
    decision_reason TEXT NOT NULL
);
```

---

## 8. API Contracts

All backend routes are served under `/api` by FastAPI. Public company/market endpoints **never query `contacts` or `relationships` directly**; contextual network recommendations are returned via dedicated owner-scoped sub-queries keyed by the active demo tenant context (`X-Demo-Owner: investor_demo_01`, server-enforced).

| Method & Path | Purpose | Key Query / Body Params | Response Contract Highlights |
|---|---|---|---|
| `GET /api/health` | Operational & data-freshness probe | — | `{ status, db_mode, snapshot_at, counts: { companies, announcements, facts, synthetic_contacts }, live_sources_hint }` |
| `GET /api/portfolio` | Portfolio overview + EOD sparkline/anomalies | `extra_tickers` (CSV from client watchlist) | `{ snapshot_at, market_data_note, holdings: [{ company, latest_eod, daily_return_pct, volume_ratio_20d, active_alert_count }] }` |
| `GET /api/push/digest` | Windowed corporate announcement digest + contextual network enrichments | `window` (`24h`\|`48h`\|`7d`\|`30d`), `category`, `include_routine` (`bool`), `extra_tickers` | `{ reference_time, window, data_honesty_banner, priority_items: [{ announcement, extracted_events, source_ref, network_matches }], routine_count, routine_items }` |
| `GET /api/push/anomalies` | Configurable EOD volume & price threshold alerts | `vol_threshold` (default `2.0`), `price_threshold` (default `3.0`), `extra_tickers` | `{ market_as_of, source_limitation, thresholds, alerts: [{ company, trading_date, close, daily_return_pct, volume, avg_volume_20d, volume_ratio_20d, alert_types, explanation }] }` |
| `POST /api/push/refresh` | Best-effort live check of NSE official RSS + Yahoo EOD for portfolio/watchlist | `{ tickers?: string[] }` | `{ refreshed_at, rss_status, yahoo_status, used_cached_fallback: bool, newly_cached_items: int, status_message }` |
| `GET /api/pull/search` | Autocomplete across indexed companies + valid NSE ticker format validation | `q` (string) | `{ indexed_matches: [...], adhoc_nse_candidate?: { ticker, can_live_lookup: true } }` |
| `GET /api/pull/{ticker}` | Full primary-source company research view (works for portfolio, pre-indexed ad-hoc, and unseen NSE tickers) | `basis` (`Consolidated`\|`Standalone`), `live_fetch` (`bool`, default `true` if unseen) | `{ company, coverage_tier ('deep_verified'\|'primary_headline'\|'live_auto_extracted'), available_bases, latest_market, snapshot_metrics, quarterly_series, cash_quality, narrative_vs_numbers, documents, network_context, missing_data_notes }` |
| `GET /api/pull/{ticker}/evidence/{fact_or_commentary_id}` | Full provenance record for any clicked number or claim | `kind` (`fact`\|`commentary`) | `{ metric_or_topic, value, unit, basis, is_reported, formula, confidence, page_number, snippet, document_title, original_pdf_url, source_ref }` |
| `GET /api/network/overview` | Sector expertise map, reconnect triggers, and entity-resolution audit summary | — | `{ synthetic_disclaimer, owner_id, sector_clusters, warm_reconnects, resolution_audit_samples }` |
| `GET /api/network/query` | Structured & free-text relationship intelligence search | `mode` (`company`\|`competitor`\|`executive`\|`sector`\|`search`), `target` (ticker/name/theme) | `{ query_interpretation, matches: [{ contact_person, degree, path_nodes, overlap_reason, confidence, match_status, is_synthetic: true }], rejected_collisions, empty_reason? }` |

---

## 9. Data Ingestion Plan

### 9.1 Legitimate Public Sources & Access Rules
1. **EOD Market Data (`Yahoo Finance`):**
   - Offline seed fetches 60 trading days of EOD OHLCV for all 22 seeded tickers (`.NS` primary, `.BO` fallback/cross-check).
   - Trailing 20-day baseline average volume excludes session $t$ (`mean(volume[t-20 : t-1])`) so a massive spike on day $t$ does not inflate its own denominator.
   - Missing or null in-session bars (observed during the Phase A probe on `RELIANCE.NS` before market close finalization) are deterministically dropped via strict `close IS NOT NULL AND volume > 0` validation.
2. **Corporate Announcements & Primary PDFs (`BSE` / `NSE` / `Company IR`):**
   - **Strict Anti-Circumvention Rule:** Direct `nseindia.com/api/*` and `api.bseindia.com/*` endpoints returned HTTP 403 in Phase A and **will not be scraped or bypassed**.
   - **Screener.in ToS Guardrail:** During offline seeding (and best-effort ad-hoc discovery), FINN reads only the `<a href="...">` primary PDF URLs (pointing to `bseindia.com/stockinfo/AnnPdfOpen.aspx`, `bseindia.com/xml-data/corpfiling/`, `nsearchives.nseindia.com/corporate/`, or official company IR domains) and filing date/category labels from `#documents`, spaced at **≥2.0 seconds per request**. FINN **strips and discards** Screener's compiled financial ratios, tables, and AI summary suffixes.
   - **Primary PDF Ingestion:** Every summary, executive profile, DIN, monetary figure, and financial metric is extracted directly from the downloaded official BSE/NSE/IR PDF.
   - **Live Supplement:** `POST /api/push/refresh` polls NSE's official public RSS feed (`https://nsearchives.nseindia.com/content/RSS/Online_announcements.xml`, verified HTTP 200) and Yahoo v8 chart JSON with a 6-second timeout; if throttled or offline, the API returns cached data with `used_cached_fallback: true` and `snapshot_at`.

### 9.2 Idempotency, Deduplication & Timestamp Honesty
- **Deduplication Fingerprint:** `SHA256(company_id + "::" + published_date + "::" + canonical_pdf_filename_or_subject)` with `INSERT OR IGNORE` / upsert semantics so repeated pipeline runs are 100% idempotent.
- **Timestamp Honesty:** Every Push card and API payload explicitly separates:
  - `published_date` (when the company filed on BSE/NSE; `published_time` shown only when present in the PDF/RSS header, otherwise `"Date-level timestamp"`),
  - `ingested_at` (when FINN parsed the document), and
  - `data_origin` (`"Seeded Public Filing"` vs. `"Live RSS Refresh"`).

---

## 10. Financial Extraction Strategy

Pull enforces **zero secondary sources and zero pretrained LLM memory**:

1. **Two-Tier Depth Model (Honest & Generalizable):**
   - **Tier A — 3 Deep-Verified Anchor Companies (`KAYNES`, `SUNPHARMA`, `HDFCBANK`):** Multi-quarter primary results PDFs (4 quarters where accessible from BSE/company IR; exact accessible periods documented if <4) + recent earnings-call transcript PDFs + annual report links. Every headline fact and *Narrative vs. Numbers* comparison undergoes deterministic extraction followed by line-by-line page verification (`confidence = 'verified'`).
   - **Tier B — Remaining 19 Seeded Companies + Arbitrary Unseen NSE Tickers:** Generalized deterministic extractor locates primary annual report, concall transcript, and latest results/outcome PDF links, downloads the primary PDF (<8s cap at runtime), and parses structured financial statements. Successfully parsed figures carry `confidence = 'high_auto'` or `'unverified_auto'` with clickable PDF page links; figures that cannot be reliably parsed from a table (or where no results PDF is linked in the public index) display `"Unavailable in accessible primary filings"` — **never backfilled from web tables or model priors**.
2. **Deterministic PDF Financial Statement Parser (`backend/extraction/financial_parser.py`):**
   - Uses `PyMuPDF` (`page.get_text("blocks")` and `page.find_tables()`) to locate pages matching statement headers (`Statement of Consolidated Unaudited Financial Results`, `Standalone Financial Results`) while rejecting Notes/Segment sub-tables unless explicitly tagged.
   - Detects reporting unit header (`₹ in Crores`, `₹ in Millions`, `₹ in Lakhs`) and period column headers (`Quarter Ended 30.09.2026`, `30.06.2026`, `30.09.2025`).
   - Maps canonical line items:
     - *Corporate:* Revenue from Operations, Total Expenses / Finance Costs / Depreciation (to verify or compute `EBITDA = PBT + Finance Costs + Depreciation & Amortization - Other Income` when EBITDA is not a printed row, flagged `is_reported = 0` with explicit formula!), Profit Before Tax (PBT), Profit After Tax (PAT), and Operating Cash Flow (from H1/Annual Cash Flow Statement).
     - *Banking/NBFC (`HDFCBANK`, `CHOLAFIN`):* Interest Earned / Total Income, Net Interest Income, Operating Profit before Provisions (PPOP), Provisions, PBT, PAT (`EBITDA` marked `N/A`).
   - Enforces **strict basis isolation**: Consolidated rows never compute QoQ/YoY against Standalone rows.
3. **Narrative vs. Numbers Extractor (`backend/extraction/transcript_parser.py`):**
   - Chunks earnings-call transcripts by page and speaker turn (`Management` vs. `Analyst Question`), indexing all chunks into `document_chunks_fts`.
   - Identifies **Explicit Guidance** (sentences containing forward targets + numeric/directional bounds on growth, EBITDA/operating margin, order book, or capex, e.g. Kaynes FY27 revenue/margin guidance) vs. **General Commentary** (qualitative demand/macro remarks).
   - Pairs each claim against the corresponding `financial_facts` rows for subsequent quarters to assign `Delivered`, `In-Line`, `Diverged`, or `Tracking (Future Period)`.
   - **10-Minute Local Model Gate (Hour 2):** Pull and test text-only `qwen2.5:1.5b` only if download + benchmark takes ≤10 minutes and achieves ≥25 tok/s; otherwise skip completely and rely 100% on deterministic extraction.

---

## 11. Entity-Resolution & Network Graph Strategy

### 11.1 Multi-Attribute Entity Resolution (Anti-False-Merge Design)
Never merge two people on fuzzy name similarity alone. For every executive extracted from a filing (`events.person_name_raw`, `person_din`, and career orgs/tenures parsed from SEBI Reg 30 Annexures) against `persons` in the synthetic network, `backend/network/entity_resolver.py` computes structured feature signals:

- $S_{\text{id}} \in \{0, 1\}$: Exact DIN match (for director cross-filings).
- $S_{\text{name}} \in [0, 100]$: `RapidFuzz` token-sort ratio after stripping Indian honorifics (`Shri`, `Smt.`, `Mr.`, `Mrs.`, `Dr.`) and normalizing initials.
- $S_{\text{org}} \in \{0, 1\}$: Canonicalized employer match (`State Bank of India` == `SBI`, `World Bank Group` == `World Bank`).
- $S_{\text{tenure}} \in \{0, 1\}$: Overlapping `[start_year, end_year]` interval at the matched organization.
- $S_{\text{edu}} \in \{0, 1\}$: Canonical alma mater match (e.g., `Delhi School of Economics`, `Jesus College, Cambridge`).

**Deterministic Decision Matrix:**
1. **`exact`:** ($S_{\text{id}} = 1$) OR ($S_{\text{name}} \ge 93$ AND $S_{\text{org}} = 1$ AND ($S_{\text{tenure}} = 1$ OR role match)).
2. **`probable`:** ($S_{\text{name}} \ge 88$ AND ($S_{\text{org}} = 1$ OR $S_{\text{edu}} = 1$)).
3. **`ambiguous`:** ($S_{\text{name}} \ge 88$ with conflicting/missing employer & dates) — surfaced with a warning badge, **never auto-merged**.
4. **`rejected`:** High name similarity ($S_{\text{name}} \ge 85$, e.g., a synthetic contact named *"Rakesh Jain"* or *"Bharat Anand"* in an unrelated industry/tenure) with $S_{\text{org}} = 0 \land S_{\text{id}} = 0$. Stored in `entity_matches` so reviewers can inspect rejected false positives in the UI!

### 11.2 Relationship Pathfinding (`NetworkX`)
- Builds an owner-scoped graph per request (`owner_id = 'investor_demo_01'`):
  - **1st-Degree:** `Investor → Contact` where Contact worked at target company, competitor, supplier/customer, or co-worked/studied with target executive during overlapping years.
  - **2nd-Degree:** `Investor → 1st-Degree Contact → Bridge Person / Shared Board or Tenure → Target Company or Executive` (capped at max depth = 2 hops; every hop displays exact role, organization, overlap years, and edge confidence).
- **Truthfulness Guarantee:** Overlaps between synthetic investor contacts and real filing executives are explicitly framed as *"Synthetic contact overlapped at [Organization] ([Years]) per executive's SEBI Reg 30 filing disclosure"* — never claiming a real-world personal endorsement.

---

## 12. Frontend Page Structure & Design Direction

### 12.1 Visual Language ("Institutional Editorial Finance")
- **Aesthetic:** Inspired by FT / Bloomberg terminal clarity adapted for modern mobile screens — warm crisp off-white paper canvas (`#FAF9F6`) with deep slate ink (`#0F172A`), subtle hairline borders (`1px solid #E2E8F0`), restrained institutional accent (`#1E3A5F` navy, `#0F766E` emerald for verified positive delta, `#B45309` amber for anomalies/unverified, `#B91C1C` crimson for regulatory/negative alerts).
- **Typography:** High-legibility sans (`Inter` / `Plus Jakarta Sans`) for UI labels, editorial serif (`Newsreader` / `Instrument Serif`) for screen headers and company titles, and strict `tabular-nums` monospace (`JetBrains Mono`) for every price, financial table cell, percentage delta, and timestamp.
- **Anti-Slop Discipline:** Zero chat bubbles, zero purple-pink AI gradients, zero decorative gauges, zero fake sparklines, zero dead buttons.

### 12.2 Navigation & Screen Architecture
- **Persistent Top Utility Bar:** Portfolio pulse ticker count, snapshot freshness pill (`Snapshot: 17 Dec 2026 · EOD 16 Dec` + working `Refresh` action), and global `⌘K` / tap NSE Ticker Quick-Jump.
- **Responsive Navigation:** Fixed one-handed bottom tab bar on mobile (`<768px`) with 48px touch targets; clean left vertical rail on desktop (`≥768px`) across the **3 required primary destinations**:
  1. **`/push` (Push — Daily Triage, Default Route):**
     - Compact horizontal portfolio strip (18 holdings + user-pinned ad-hoc tickers, tap any chip to filter or jump to Pull) + `+ Add NSE Ticker` button.
     - Window selector (`24h` default | `48h` | `7d` | `30d`) + Category filter pills + Threshold popover (`Volume ≥ 2.0×`, `Price ±3.0%` interactive sliders).
     - **Market Anomaly Banner Cards:** Mathematical breakdown (`Vol: 2.4× 20D avg`, `Price: +3.8%`, exact trading date).
     - **Prioritized Filing Feed:** Materiality badge & rule explanation, primary-PDF summary, inline *Executive Bio Card* (on management filings) or *Headline Numbers Strip* (on results filings), embedded *Network Callout Strip* (*"2 relevant connections — 1st-deg ex-SBI colleague overlapped with Anshula Kant"*), `Open PDF` link, and `Research Company →` CTA into Pull.
     - **Collapsed Routine Filings Accordion:** Cleanly tucks low-priority compliance notices (`N routine filings collapsed`) with 1-tap expand.
  2. **`/pull` & `/pull/[ticker]` (Pull — Primary-Source Research):**
     - Search bar supporting all 22 indexed tickers + arbitrary live NSE symbol lookup (`e.g., WIPRO`).
     - Company identity header, coverage badge (`Deep Verified Primary` vs. `Auto-Extracted Primary`), and `Consolidated | Standalone` basis toggle.
     - **Financial Snapshot Grid & 4-Quarter Recharts Trajectory:** Revenue/NII, EBITDA/PPOP, PBT, PAT, QoQ %, YoY %, and Cash Quality (`OCF` & `Cash Conversion %`) — every cell clickable to open the **Primary-Source Evidence Drawer**.
     - **Narrative vs. Numbers Audit Table:** Explicit Guidance vs. General Commentary quotes with transcript page citations matched against subsequent actuals.
     - **Contextual Network Panel:** *"Who to call on [TICKER]"* (alumni, competitors, sector specialists) embedded directly on the company page.
     - **Primary Documents Shelf:** Direct links to all indexed Annual Reports, Quarterly Results PDFs, and Concall Transcripts with source retrieval metadata.
  3. **`/network` (Network — Relationship Intelligence):**
     - Prominent `[SYNTHETIC DEMO NETWORK — OWNER SCOPED]` transparency banner.
     - 4 quick-scenario tabs (*Who Knows This Company?*, *Competitor & Supply Chain*, *Reach an Executive*, *Sector Expertise Map*) + instant search input.
     - Explainable path cards (`You → [1st Deg Contact] → [2nd Deg / Executive]`) showing shared institution, tenure years, match confidence (`Exact` / `Probable`), and reason to reach out.
     - Collapsible **Entity-Resolution Integrity Drawer** showing `Ambiguous` and `Rejected` name-collision examples (proving fuzzy-name-only merges are blocked).

---

## 13. Deployment Strategy & Fallbacks

### 13.1 Primary Target: Unified Vercel Hobby Deployment (`$0`)
- **Structure:** Single repository root configured for Next.js (`src/app/...`) alongside `api/index.py` mounting the FastAPI application (`backend/app.py`).
- **Routing:** `next.config.mjs` rewrites `/api/:path*` to `http://127.0.0.1:8000/api/:path*` when `NODE_ENV === 'development'` and lets Vercel route `/api/*` natively to `api/index.py` in production (`vercel.json` includes `includeFiles: ["data/finn.db"]` so the read-only SQLite snapshot is bundled into the Python serverless function).
- **Bundle Budget Guard:** Production `requirements.txt` contains **only** `fastapi`, `pydantic`, `httpx`, `beautifulsoup4`, `pymupdf`, `rapidfuzz`, `networkx` (<100 MB uncompressed, well below Vercel's 500 MB cap). Heavy offline/QA libraries (`yfinance`, `pandas`, `pdfplumber`, `uvicorn`, `pytest`, `playwright`) live in `requirements-dev.txt`.

### 13.2 Handling Blocker B1 (Vercel CLI Authentication) & Fallbacks
Per `docs/FEASIBILITY_AUDIT.md` §3 & §7, `vercel` CLI v62.2.0 is installed locally, but its saved token is expired (`vercel login` required).
1. **Non-Blocking Build (Hours 1.25 – 9.00):** All development, seeding, unit testing, and local production-build verification (`npm run build` + `uvicorn` + Playwright tests) execute locally with zero dependency on Vercel auth.
2. **At Hour 9.00 (Deployment Step):** Test `vercel whoami`. If still unauthenticated, prompt the project owner **once** to either:
   - Complete `vercel login` (15-second browser OAuth) so AGY CLI can run `vercel deploy --prod` autonomously, **OR**
   - Import `github.com/chaitanyav23/FINN` in the Vercel web dashboard (zero env vars required for core operation!).
3. **Deterministic Fallback if Owner Prefers Zero Vercel Login:**
   - The app includes a pre-export script (`scripts/export_static_api_fallback.py`) capable of building a static Next.js export (`output: 'export'`) backed by precomputed JSON payloads for GitHub Pages, while preserving the full FastAPI + SQLite runtime for local execution (`npm run dev` / `start`). Note: Static export degrades unseen live ticker lookup to pre-indexed tickers only, so **Unified Vercel is strongly preferred**.

---

## 14. Security & Privacy Considerations

### 14.1 Implemented Prototype Controls
- **Secrets Hygiene:** Zero hardcoded keys; `.gitignore` excludes `.env*` (except `.env.example`), `.cache/`, `__pycache__/`, `.vercel/`, `node_modules/`, and runtime temp DBs.
- **Synthetic PII Only:** All 45 investor contacts are fictional (`is_synthetic = 1`), devoid of real phone numbers, personal emails, or residential addresses. Real executives appear solely via public corporate roles disclosed in SEBI Regulation 30 exchange filings.
- **Tenant Scoping & Endpoint Isolation:** `contacts`, `relationships`, `entity_matches`, `portfolio_holdings`, and `alert_rules` carry mandatory `owner_id` columns. Repository queries require an explicit `owner_id` parameter; public company metadata/document helpers cannot access contact tables.
- **Input Validation & Safe Fallbacks:** Strict NSE ticker regex (`^[A-Z0-9&-]{1,20}$`), bounded query parameters via Pydantic, parameterized SQL queries (zero SQL injection surface), 8-second upstream HTTP timeouts, and graceful cached fallback on external failures.

### 14.2 Documented Phase 2 Production Architecture (`docs/PRIVACY.md` & `docs/PHASE_2_ROADMAP.md`)
- Enterprise OAuth2/OIDC SSO + PostgreSQL Row-Level Security (`RLS`) enforcing `owner_id = auth.uid()` at the database kernel level.
- Explicit opt-in contact import consent, field-level envelope encryption (KMS), right-to-erasure (`DELETE CASCADE` + audit tombstone), retention TTLs, licensed NSE/BSE real-time feeds, and private VPC-hosted LLM inference.

---

## 15. Testing Strategy

FINN will not be declared complete until automated tests and real headless browser checks pass:

1. **Automated Backend & Math Suite (`pytest tests/`):**
   - `test_market_anomalies.py`: Verifies daily % return, 20-day trailing volume average exclusion of current bar, configurable threshold triggers, and null-bar filtering.
   - `test_materiality_and_dedup.py`: Verifies SEBI Reg 30 classification across all 10 categories, routine filing collapse flag, and idempotent SHA-256 deduplication.
   - `test_financial_extraction.py`: Verifies QoQ/YoY arithmetic, cash conversion calculation, banking `EBITDA = N/A` enforcement, and **hard failure if Consolidated and Standalone rows are ever mixed**.
   - `test_entity_resolution.py`: Verifies multi-attribute match on `HDFCBANK` filing executives, 2nd-degree path construction, and **rejection of same-name / wrong-employer collisions**.
   - `test_privacy_and_fallback.py`: Verifies tenant `owner_id` isolation (querying as a different owner returns 0 private contacts) and verifies `/api/push/refresh` & `/api/pull/{ticker}` remain usable when upstream network calls are mocked to fail (`HTTP 403` / timeout).
2. **Real Browser Mobile & Desktop Smoke Suite (`Playwright` Python):**
   - Launches local production build at **mobile viewport (`390×844`, iPhone 14 Pro)** and **desktop (`1440×900`)**.
   - Walks all 15 acceptance criteria (§18), clicks bottom-nav tabs, switches digest windows (`24h`/`48h`/`7d`), adjusts anomaly sliders, expands routine filings, follows the critical `HDFCBANK` Push → Network → Pull flow, opens the primary-source Evidence Drawer, queries an out-of-portfolio ticker, searches Network paths, asserts zero console/page errors and zero inert buttons, and captures verification screenshots for `README.md`.

---

## 16. Hour-by-Hour Execution Plan (Strict 10.0-Hour Budget)

| Hours | Duration | Phase & Priority | Concrete Engineering Deliverables | Exit Gate / Milestone |
|---|---|---|---|---|
| **0.00 – 0.50** | `0.50h` | **Phase A — Priority 1a** *(Completed)* | Repo/Git audit, full review of both PDFs, local GPU/Ollama benchmark, polite data-source & hosting probes (`docs/FEASIBILITY_AUDIT.md`). | Audit verified on disk. |
| **0.50 – 1.25** | `0.75h` | **Phase A — Priority 1b** *(Completed)* | Architecture reconciliation, SQLite+FTS5 schema, API contracts, risk/fallback plan (`docs/10_HOUR_EXECUTION_PLAN.md`). | **STOP Gate:** Owner approves Phase B. |
| **1.25 – 2.75** | `1.50h` | **Phase B — Priority 1c & 2a:** Foundation & Data Seeding | Install missing Python/Node packages (`pymupdf`, `pdfplumber`, `yfinance`, `playwright`, Next.js deps); create `.gitignore` & `.env.example`; implement SQLite+FTS5 schema (`backend/db.py`); run 10-min local `qwen2.5:1.5b` speed gate (abort if slow); execute Yahoo EOD + primary PDF discovery/download pipeline for 18 portfolio + 4 ad-hoc tickers into `data/finn.db`. | `data/finn.db` populated with 22 companies & EOD bars. **Git Commit 1.** |
| **2.75 – 4.00** | `1.25h` | **Phase B — Priority 3:** Push Engine | Implement SEBI Reg 30 announcement classifier, materiality scorer, routine collapse flag, Regulation 30 Annexure executive bio/DIN extractor, configurable EOD volume/price anomaly engine, and `/api/health`, `/api/portfolio`, `/api/push/*` endpoints (with live NSE RSS + Yahoo refresh & cached fallback). | `/api/push/digest` & `/api/push/anomalies` verified on real filings. **Git Commit 2.** |
| **4.00 – 5.75** | `1.75h` | **Phase B — Priority 4:** Pull Engine | Implement `PyMuPDF`/`pdfplumber` financial statement & concall transcript extractors; verify deep multi-quarter facts + *Narrative vs. Numbers* + Cash Conversion for `KAYNES`, `SUNPHARMA`, and `HDFCBANK`; extract primary-PDF headline facts for remaining seeded tickers; build generalized live `/api/pull/{ticker}` & `/api/pull/{ticker}/evidence/{id}` endpoints. | Deep Pull + unseen NSE ticker lookup returning cited primary facts. **Git Commit 3.** |
| **5.75 – 6.75** | `1.00h` | **Phase B — Priority 5:** Network & Entity Resolution | Author rich owner-scoped synthetic network (`data/seeds/synthetic_network.json`) overlapping portfolio, competitors, alma maters, and real filing career histories (plus deliberate collision traps); implement `RapidFuzz` + multi-attribute resolver + `NetworkX` 1st/2nd-degree path engine; wire `/api/network/*` and contextual hooks into Push & Pull payloads. | All 4 Network query modes + anti-merge audit passing. **Git Commit 4.** |
| **6.75 – 8.25** | `1.50h` | **Phase B — Priority 2b, 6 & 7a:** Mobile-First Frontend & UX | Build editorial mobile-first Next.js UI: thumb bottom-nav + desktop rail, Push screen (portfolio strip, window selector, threshold sliders, enriched filing cards, collapsed routine drawer), Pull screen (basis toggle, Recharts quarterly trajectory, Narrative vs. Numbers table, clickable Primary-Source Evidence Drawer, embedded Network panel), Network screen, and `+ Add NSE Ticker` flow. | Full Push ↔ Network ↔ Pull interactive UI running locally. **Git Commit 5.** |
| **8.25 – 9.00** | `0.75h` | **Phase B — Priority 7b:** Automated QA & Bug Fixing | Run `pytest` unit/integration suite; run Playwright headless mobile (`390×844`) & desktop (`1440×900`) smoke tests across all 15 acceptance checks; capture UI screenshots; fix any broken edge cases, layout overflows, or inert controls. | 100% `pytest` + Playwright smoke checks green. **Git Commit 6.** |
| **9.00 – 10.00** | `1.00h` | **Phase B — Priority 8:** Deployment, Docs & Release Audit | Verify Vercel serverless bundle (<100 MB) and deploy (`vercel deploy --prod` once B1 authenticated, or execute fallback); smoke-test public URL; write `README.md` (with screenshots & demo script) and `docs/ARCHITECTURE.md`, `docs/DATA_SOURCES.md`, `docs/PRIVACY.md`, `docs/IMPLEMENTATION_REPORT.md`, `docs/PHASE_2_ROADMAP.md`; final `git push origin main`. | Live URL verified, all docs complete, repo clean & pushed. **Git Commit 7.** |
| **TOTAL** | **`10.00h`** | **1.25h Phase A + 8.75h Phase B = 10.00h** | **End-to-end working, tested, documented, deployed FINN prototype** | **Release Complete** |

### Scope-Protection Circuit Breakers
- **Circuit Breaker 1 (Hour 2.00):** If local text-only Ollama pull + benchmark exceeds 10 minutes or runs <25 tok/s, drop local LLM usage immediately (0 impact — deterministic pipeline is primary).
- **Circuit Breaker 2 (Hour 5.25):** If automated table layouts vary wildly across secondary portfolio PDFs, lock deep multi-quarter verification on the 3 anchor companies (`KAYNES`, `SUNPHARMA`, `HDFCBANK`) + 2 ad-hoc tickers (`CLEAN`, `HCLTECH`), and let remaining tickers display only high-confidence parsed metrics while marking ambiguous rows `"Pending Verification"` with direct primary-PDF links.
- **Circuit Breaker 3 (Hour 9.15):** If Vercel login (Blocker B1) cannot be completed promptly, trigger owner notification immediately while completing all 6 documentation deliverables in parallel so deployment takes <5 minutes once authenticated.

---

## 17. Risks, Known Blockers, and Mitigations

| ID | Risk / Blocker | Severity | Concrete Mitigation |
|---|---|---|---|
| **R1 / B1** | **Vercel CLI Token Invalid** (`vercel login` required for public cloud deployment) | High (Deployment only) | Zero impact on Hours 1.25–9.00. Request owner 1-time `vercel login` (or GitHub repo connect in Vercel UI) for Hour 9.00. Keep static-export GitHub Pages script ready as emergency fallback. |
| **R2** | **NSE & BSE JSON Listing APIs return HTTP 403** | High | Already mitigated in Phase A: never hit 403 APIs; discover official BSE/NSE/IR PDF links politely (`≥2s` spacing) + NSE official RSS, and parse primary PDFs directly. |
| **R3** | **Screener.in Terms of Service Restrictions** | Medium | Never store or display Screener's financial numbers, ratios, commentary, or AI filing blurbs. Use `#documents` solely as a link directory to official BSE/NSE/IR PDFs; document Phase 2 switch to licensed NSE/BSE feeds in `docs/DATA_SOURCES.md`. |
| **R4** | **Local RTX 3050 (4 GB VRAM) Slow Inference** (`qwen2.5vl:3b` @ 1.7 tok/s) | Medium | Removed LLM from critical path and deployed runtime. All core classification, extraction, and anomaly math is deterministic Python. |
| **R5** | **Historical Quarterly Results PDFs (>60 days old) Rolling Off Recent Announcement Lists** | Medium | Concall transcripts (up to 24 quarters on BSE) and Annual Reports (FY19–FY26) remain directly linked; prior-year comparative quarters (`Q2 FY26`) and sequential quarters (`Q1 FY27`) are printed inside the `Q2 FY27` SEBI Reg 33 financial results table itself (giving 3 periods in a single PDF!), supplemented by one prior results PDF from company IR for a complete 4-quarter series. |
| **R6** | **Vercel Serverless Bundle >500 MB or Upstream Rate-Limiting from Cloud IPs** | Medium | Split lean `requirements.txt` (<100 MB) from `requirements-dev.txt`. Ship precomputed `data/finn.db` snapshot so the deployed app renders 100% of core flows even if Yahoo/BSE throttle cloud IPs during live refresh. |

---

## 18. Exact Definition of Done

FINN is complete **only** when every item below is verified:

### 18.1 Critical End-to-End Acceptance Walkthrough (Must Work Seamlessly)
1. User opens FINN in a mobile viewport (`390×844`) on `/push`.
2. Selects `48h` (or sees the `24h` digest + 1-tap `48h` material alert banner) and views **HDFC Bank's real 15 Dec 2026 Regulation 30 filing** (*Appointment of Independent Directors: Bharat Anand, Anshula Kant, Shanti Lal Jain*) alongside **Sun Pharma's** and **HAL's** real leadership/M&A filings and deterministic EOD volume/price anomaly alerts.
3. Card displays priority (`HIGH`/`CRITICAL`), rule-based materiality explanation, direct BSE PDF link, and **filing-sourced professional backgrounds** extracted from Annexures II–IV (e.g., Anshula Kant's World Bank MD & CFO tenure, 35-year SBI leadership, CDSL board role, and DSE/LSR education; Shanti Lal Jain's Indian Bank MD & CEO and Bank of Baroda ED tenures).
4. Embedded **Network Callout** inside the Push card highlights explainable 1st- and 2nd-degree synthetic contacts (e.g., an ex-SBI Treasury colleague overlapping Kant's tenure and a 2nd-degree Khaitan & Co / EMS board connection to Bharat Anand), showing exact path, years, confidence, and `[SYNTHETIC]` badge.
5. User taps **`Research HDFCBANK →`** (or **`Research KAYNES →` / `SUNPHARMA →`**) to enter `/pull/[ticker]`, inspects primary-source quarterly financial metrics (`Consolidated` vs. `Standalone`), views *Narrative vs. Numbers* transcript guidance vs. actuals, clicks any figure to open the **Primary-Source Evidence Drawer** (showing exact unit, basis, page number, snippet, and working BSE/NSE PDF link), and tests an unseen NSE ticker lookup.

### 18.2 15-Point Acceptance Checklist
- [ ] 1. Application loads cleanly with zero runtime errors.
- [ ] 2. Mobile thumb navigation (`<768px`) and desktop rail (`≥768px`) both work smoothly.
- [ ] 3. 18-company portfolio renders from database records (not hardcoded JSX) + supports adding an ad-hoc NSE ticker.
- [ ] 4. Real corporate announcements display with verifiable BSE/NSE PDF source attribution and honest publication vs. ingestion timestamps.
- [ ] 5. Materiality classification produces clear rule explanations and collapses routine filings by default.
- [ ] 6. Market anomaly % return and 20-day volume ratio calculations are mathematically verified and respond live to user threshold changes.
- [ ] 7. Company research displays real primary-PDF extracted financial values with Consolidated/Standalone separation.
- [ ] 8. Every financial figure and management claim exposes an accessible primary-source citation (`document + page + snippet + URL`).
- [ ] 9. Missing metrics (e.g., Bank EBITDA, unlinked results filings, HAL's missing executive bio) are handled honestly without fabrication.
- [ ] 10. Direct Network queries across company, competitor, executive, and sector return explainable 1st- and 2nd-degree paths.
- [ ] 11. Contextual Network recommendations render natively inside both Push cards and Pull company pages.
- [ ] 12. All network contacts carry explicit synthetic indicators; name-only collisions are visibly rejected rather than falsely merged.
- [ ] 13. Every visible button, tab, filter, slider, toggle, and link is functional (zero inert UI).
- [ ] 14. Application remains 100% usable via cached `data/finn.db` snapshot when live external sources fail or time out.
- [ ] 15. Publicly deployed URL runs independently of the local workstation (subject only to 1-time Vercel auth B1).

### 18.3 Required Repository Deliverables
- Working modular-monolith application (`src/`, `api/`, `backend/`, `scripts/`, `data/finn.db`, `tests/`).
- Updated [`README.md`](../README.md) (overview, screenshots, live URL, repo link, Mermaid architecture diagram, implemented features, tech stack, data sources, setup, env config, testing, privacy/security, limitations, Phase 2 roadmap, and Push → Network → Pull demo script).
- Documentation suite: `docs/ARCHITECTURE.md`, `docs/DATA_SOURCES.md`, `docs/PRIVACY.md`, `docs/IMPLEMENTATION_REPORT.md`, `docs/PHASE_2_ROADMAP.md` (alongside Phase A's `docs/FEASIBILITY_AUDIT.md` and `docs/10_HOUR_EXECUTION_PLAN.md`).
