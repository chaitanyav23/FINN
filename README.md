# FINN — Mobile-First Financial Investment Intelligence Agent

**FINN** is a mobile-first investment intelligence application for Indian public-market investors that unifies three daily workflows inside one cohesive modular monolith:

- **Push** — *"What happened, why should I care, and who should I investigate?"* Windowed SEBI Regulation 30 corporate announcement triage, materiality ranking, collapsible routine filings, deterministic EOD price/volume anomalies, and inline executive & network enrichment.
- **Pull** — *"What did the company actually report, and does its narrative agree with its numbers?"* On-demand company research strictly grounded in primary exchange filings, quarterly presentations, and earnings-call transcripts with page-level PDF provenance (`#page=N`), strict `Consolidated` vs. `Standalone` isolation, Cash Quality, and generalized live lookup for unseen NSE tickers.
- **Network** — *"Who do I know who can help me understand this filing, executive, or company?"* An owner-scoped synthetic relationship graph and multi-attribute entity resolution engine surfaced directly inside Push cards and Pull company research pages.

---

## Live Deployment & Repository

- **Live Web App (Vercel Production):** [https://finn-three-rho.vercel.app](https://finn-three-rho.vercel.app)
- **GitHub Repository:** [https://github.com/chaitanyav23/FINN](https://github.com/chaitanyav23/FINN)

---

## Product Screenshots

| Mobile Push Digest (`390×844`) | Mobile Pull + Evidence Drawer (`390×844`) | Mobile Network & Entity Audit (`390×844`) |
| :---: | :---: | :---: |
| ![Mobile Push](docs/screenshots/mobile_push.png) | ![Mobile Pull Evidence](docs/screenshots/mobile_pull_evidence.png) | ![Mobile Network](docs/screenshots/mobile_network.png) |

| Desktop Push Workspace (`1440×900`) | Desktop Pull Workspace (`1440×900`) |
| :---: | :---: |
| ![Desktop Push](docs/screenshots/desktop_push.png) | ![Desktop Pull](docs/screenshots/desktop_pull.png) |

---

## System Architecture

FINN is deployed as a single-project **Next.js App Router + FastAPI Python Serverless modular monolith** on Vercel Hobby (`$0` incremental cost), eliminating cross-origin latency, sleeping containers, and external paid inference dependencies.

```mermaid
flowchart LR
    subgraph Offline["Local Snapshot Pipeline (scripts/build_snapshot.py)"]
        YF["Yahoo Finance EOD (.NS/.BO)"] --> MM["market_math.py\n(20D Vol & Daily % Return)"]
        IDX["Public Document Index\n(Polite >=2s Discovery + NSE RSS)"] --> PDF["Official BSE/NSE/IR PDFs\n(.cache/pdfs/, SHA-256)"]
        PDF --> PARSER["PyMuPDF Parsers\n(Reg 30 Bios · Tables · Transcripts)"]
        SYN["Synthetic Network Seed\n(data/seeds/synthetic_network.json)"] --> ER["entity_resolver.py\n(RapidFuzz + Multi-Attribute Rules)"]
        MM --> DB[("data/finn.db\nSQLite + FTS5")]
        PARSER --> DB
        ER --> DB
    end

    subgraph Runtime["Unified Vercel Hobby Deployment ($0)"]
        UI["Next.js 15 App Router (Tailwind + Recharts)\n/push · /pull · /network · Evidence Drawer"]
        API["FastAPI Serverless (api/index.py -> backend/app.py)\nportfolio · push · pull · network routers"]
        RO[("Bundled data/finn.db\n(mode=ro, 1.56 MB)")]
        TMP[("/tmp/finn_live_cache.db\nLive Ticker & RSS Cache")]

        UI -->|"/api/*"| API
        API --> RO
        API <--> TMP
    end

    DB ==>|"Git & Vercel Build"| RO
    API -.->|"Best-Effort Live Lookup / Fallback"| YF
    API -.->|"Bounded 8s Live PDF Parse"| PDF
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for full details on schema layers, provenance separation, and PostgreSQL/FTS migration seams.

---

## Features Implemented

### 1. Push — Proactive Investment Intelligence (`/`, `/push`)
- **Portfolio Watchlist Strip:** Data-driven demonstration portfolio of **18 NSE/BSE companies** across Banking, IT, Pharma, EMS, Defence, Consumer, Chemicals, and Market Infra, plus **4 pre-indexed ad-hoc tickers** (`22` seeded companies total) and `+ Add NSE Ticker` watchlist pinning in browser `localStorage`.
- **Windowed SEBI Reg 30 Digest (`24h` / `48h` / `7d` / `30d`):** Anchored cleanly to snapshot `2026-12-17 02:32 IST` across **110 parsed primary BSE/NSE Reg 30 PDFs** with explicit `published_date`, `ingested_at`, and `data_origin` badges (`seeded_historical` vs. `live_rss_refresh`).
- **10-Category Classifier & Routine Collapse:** Categorizes disclosures across `kmp_appointment_resignation`, `management_change`, `mna_acquisitions`, `financial_results`, `fundraising`, `major_capex`, `litigation_regulatory`, `board_meeting`, `investor_meeting`, and `routine_admin`, collapsing low-signal routine admin filings behind an expandable drawer (`6` priority / `15` routine in `48h`; `18` priority / `31` routine in `7d`).
- **Reg 30 Executive Bio Extraction & Enrichment:** Uses `PyMuPDF` + `find_tables()` to extract Annexure director credentials (e.g., `HDFCBANK` 15 Dec 2026 Directorate Change capturing `Bharat Anand`, `Anshula Kant`, and `Shanti Lal Jain` with DINs, alma maters, prior roles, and pages `5`–`7`; `HAL` full multi-line name extraction with honest `Bio not disclosed` notice) and links them directly to network overlaps.
- **Deterministic Market Anomalies:** Computes daily `%` price return and trailing 20-session volume ratio (`volume[t] / mean(volume[t-20:t])`, strictly excluding session `t` and dropping null/unsettled bars) across `1,364` `.NS`/`.BO` EOD observations, with live interactive volume (`1.5x`–`5.0x`) and return (`±2%`–`±10%`) sliders (`5` baseline EOD alerts).
- **Best-Effort Live RSS Refresh (`POST /api/push/refresh`):** Fetches NSE `Online_announcements.xml` and falls back cleanly to the cached snapshot on upstream timeout/throttle.

### 2. Pull — On-Demand Primary-Source Research (`/pull`, `/pull/[ticker]`)
- **Zero Non-Primary Contamination:** All displayed fundamentals and management guidance quotes trace exclusively to official quarterly results, investor presentations, and concall transcripts (`#page=N`), never broker reports, news summaries, Screener ratios, or AI priors.
- **Deep-Verified Multi-Quarter Anchors (`KAYNES`, `SUNPHARMA`, `HDFCBANK`):** `139` verified financial facts and `186` SQLite FTS5 transcript chunks across 30 parsed primary PDFs, with `4Q` interactive charts, YoY/QoQ variance, Cash Quality (`OCF` & `OCF/EBITDA %`, e.g., `KAYNES` H1 FY27 OCF `-2,784 INR Mn`), and **Narrative vs. Numbers** guidance tracking (`13` linked guidance claims).
- **Domain-Accurate Statement Isolation:** Strict `Consolidated` vs. `Standalone` toggle (`HDFCBANK` refuses to mix Standalone numbers when Consolidated is selected; `CLEAN` and `ITC` render isolated Consolidated and Standalone series). Banking/NBFC entities (`HDFCBANK`, `CHOLAFIN`) display `Net Interest Income`, `Net Revenue`, `PPOP`, `PBT`, `PAT` and mark `EBITDA` as `Not Applicable`.
- **Primary-Source Evidence Drawer:** Every metric pill and chart card opens an audit drawer showing `raw_extracted` / `manually_verified` / `derived_calculation` status, verbatim excerpt, PDF page number, and direct external PDF `#page=N` link.
- **Generalized Ad-Hoc NSE Lookup (`/pull/{TICKER}`):** Dynamically queries live Yahoo `.NS` EOD data and attempts bounded (`8s`) primary PDF discovery & parsing for any valid NSE symbol into `/tmp/finn_live_cache.db` (e.g., live `WIPRO` lookup returns `.NS` EOD `194.19`, `6` linked primary documents, and `3` live-parsed BSE transcript commentary quotes, while leaving unparsed table rows honestly blank).

### 3. Network — Owner-Scoped Relationship Intelligence (`/network`)
- **42 Synthetic Demonstration Profiles:** `39` active synthetic contacts (`is_synthetic = 1`) grouped across 6 sector themes plus `3` intentional fuzzy-name collision traps. Zero real personal emails, phones, or scraped social profiles.
- **Multi-Attribute Entity Resolution (`exact` / `probable` / `ambiguous` / `rejected`):** Scores DIN, normalized `RapidFuzz` similarity (`max(token_sort_ratio, ratio)`), canonicalized employer, overlapping tenure windows, and alma mater (`12` audit records blocking false merges such as `"Bharat Ananth"` at `88.0%` `rejected` and `"Shantilal Jain"` at `96.6%` with missing dates marked `ambiguous`).
- **Explainable 1st- & 2nd-Degree `NetworkX` Paths:** Surfaces warm paths (e.g., `You -> Karthik Balasubramanian -> Syrma SGS (2021–2024) -> Bharat Anand` and `You -> Lakshmi Narayan -> CDSL (2015–2019) -> Anshula Kant`) natively inside Push alerts, Pull company pages, and dedicated executive/sector/company search queries.

---

## Technology Stack

- **Frontend:** Next.js 15 (App Router), TypeScript, Tailwind CSS, Recharts, Lucide Icons
- **Backend:** Python 3.12, FastAPI, Pydantic, `PyMuPDF` (`fitz`), `RapidFuzz`, `NetworkX`, `httpx`, `BeautifulSoup4`
- **Storage & Search:** SQLite 3 with FTS5 (`data/finn.db`, `1.56 MB` read-only bundled snapshot) + `/tmp/finn_live_cache.db` + browser `localStorage`
- **Batch Ingestion & QA:** `yfinance`, `pandas`, `pdfplumber`, `pytest`, Playwright (Chromium headless)
- **Hosting:** Vercel Hobby unified deployment (`vercel.json` + `api/index.py`) — `$0` infrastructure cost

---

## Data Sources & Integrity

| Source | Usage | Notes & Compliance |
|---|---|---|
| **BSE Corporate Archives** (`bseindia.com/stockinfo/...`) | Reg 30 PDFs, Annexure bios, transcripts, results | Direct PDF HTTP fetch; blocked BSE JSON API (`HTTP 403`) is never circumvented |
| **NSE Archives & RSS** (`nsearchives.nseindia.com`, `Online_announcements.xml`) | Live market RSS + primary exchange PDFs | Direct HTTP fetch; blocked `nseindia.com/api/*` (`HTTP 403`) is never bypassed |
| **Company IR PDFs** (`hdfc.bank.in`, `apollohospitals.com`, etc.) | Earnings presentations & shareholder letters | Direct HTTP PDF fetch; gracefully falls back on corporate WAF `403`s |
| **Public Document Link Index** (`screener.in/company/*/`) | URL discovery of primary PDF anchors only | Polite `>=2s` pacing in batch; Screener ratios & AI blurbs are stripped and never stored |
| **Yahoo Finance EOD Chart** (`yfinance` / v8 chart JSON) | `.NS` and `.BO` historical OHLCV bars | Unofficial delayed EOD source; timestamps and unsettled-bar drops clearly labeled |
| **Synthetic Network Seed** (`data/seeds/synthetic_network.json`) | Fictional contacts & employment histories | `100%` synthetic (`is_synthetic=1`); clearly distinguished from real Reg 30 officers |

Detailed provenance rules, snapshot caveats, and per-source notes live in [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md).

---

## Local Setup Instructions

### Prerequisites
- Python `3.12+`
- Node.js `20+` / `22+` and `npm`

### 1. Clone & Configure Environment
```bash
git clone https://github.com/chaitanyav23/FINN.git
cd FINN
cp .env.example .env
```

Contents of [`.env.example`](.env.example):
```dotenv
FINN_OWNER_ID=investor_demo_01
FINN_DB_PATH=data/finn.db
LOCAL_API_PROXY=http://127.0.0.1:8000
FINN_HTTP_TIMEOUT_SEC=8
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt -r requirements-dev.txt
npm install
```

*(Optional: to rebuild `data/finn.db` from seeds and cached/public sources, run `python scripts/build_snapshot.py --stage=all`. A complete pre-built verified `data/finn.db` is already committed.)*

### 3. Run Locally (Backend + Frontend)
Start FastAPI in terminal 1:
```bash
python -m uvicorn api.index:app --host 127.0.0.1 --port 8000
```

Start Next.js in terminal 2:
```bash
# macOS / Linux:
LOCAL_API_PROXY=http://127.0.0.1:8000 npm run dev

# Windows PowerShell (note: if the parent path contains `^^`, invoke Next directly to avoid cmd.exe caret escaping):
$env:LOCAL_API_PROXY="http://127.0.0.1:8000"
node node_modules/next/dist/bin/next dev
```

Open `http://127.0.0.1:3000`.

---

## Testing Instructions

### Backend Unit, Calculation & Privacy Suite (`13 tests`)
Covers market anomaly math (session-`t` exclusion & unsettled bar filtering), SEBI Reg 30 classification & deduplication, consolidated/standalone statement isolation & banking EBITDA rules, multi-attribute entity resolution & fuzzy collision rejection, owner-scoped privacy isolation, and upstream fallback safety:
```bash
python -m pytest -v tests/ --ignore=tests/test_browser_smoke.py
```

### Real-Browser End-to-End Suite (Playwright Mobile `390×844` + Desktop `1440×900`)
Install Playwright Chromium once if not present:
```bash
python -m playwright install chromium
```

Run directly against the live production deployment:
```powershell
# PowerShell
$env:FINN_BASE_URL="https://finn-three-rho.vercel.app"
$env:CAPTURE_SCREENSHOTS="0"
python -m pytest -v tests/test_browser_smoke.py
```

Or run against local production servers (`uvicorn` on `:8000` + `next build` & `next start` on `:3000` with `LOCAL_API_PROXY=http://127.0.0.1:8000`):
```powershell
$env:FINN_BASE_URL="http://127.0.0.1:3000"
$env:CAPTURE_SCREENSHOTS="0"
python -m pytest -v tests/test_browser_smoke.py
```

---

## Privacy & Security Approach

- **Owner Isolation (`owner_id`):** Private tables (`contacts`, `relationships`, `entity_matches`, `portfolio_holdings`, `alert_rules`, `alerts`) enforce explicit `WHERE owner_id = ?` scoping.
- **Public/Private Boundary:** Public company/portfolio endpoints (`/api/portfolio`, `/api/push/anomalies`, `/api/pull/{ticker}/evidence/{id}`) never expose private network tables.
- **Synthetic Demo Boundary:** All personal contact profiles are fictional (`is_synthetic = 1`); real executives appear solely as public regulatory entities (`filing_executive_real`) extracted from official exchange disclosures.
- **Input & Runtime Safety:** Parameterized SQL queries, strict NSE ticker regex (`^[A-Z0-9&-]{1,20}$`), read-only snapshot mode (`?mode=ro`), bounded upstream timeouts, and zero secrets committed to Git.

Full security controls and GDPR/DPDP retention design live in [docs/PRIVACY.md](docs/PRIVACY.md).

---

## Known Limitations

1. **Snapshot History vs. Real-Time Tick-by-Tick Feed:** Corporate filings and EOD market bars rely on an offline verified snapshot (latest settled EOD bar `2026-12-15`, latest Reg 30 anchor `2026-12-17 02:32 IST`) plus best-effort live NSE RSS and Yahoo Finance EOD chart refreshes (`yfinance`/v8 is unofficial/delayed).
2. **Ad-Hoc Corporate PDF Coverage Variance:** For unseen live tickers (e.g., `WIPRO`), FinTech/IT corporate sites (`wipro.com`, `tcs.com`) may enforce WAF `HTTP 403` and quarterly financial tables vary in layout; FINN extracts primary exchange transcripts/documents where accessible (`3` transcript quotes + `6` primary PDF links on live `WIPRO`) and honestly omits unparsed tabular metrics rather than fabricating values.
3. **Scanned or Non-Bio Disclosures:** Clean Science's raw Reg 33 filing embeds a noisy OCR scan layer, so Q2 FY27 numbers are verified from its digital Q2 Presentation (`p.6`) with a UI notice; HAL's 13 Nov executive appointment disclosure contains no biographical annexure and displays an explicit unavailable notice.
4. **Ephemeral Serverless Cache & Browser Persistence:** On Vercel Serverless, unseen ticker caches write to ephemeral `/tmp/finn_live_cache.db`, while custom watchlist pins and alert slider thresholds persist per browser in `localStorage`.
5. **No Runtime LLM Calls:** Deterministic `PyMuPDF` + regex/table parsers run in production after local `qwen2.5vl:3b` (`RTX 3050 4 GB`) benchmarked at `70.9s` model load / `1.7 tok/s`.

---

## Phase 2 Production Roadmap

Transitioning FINN to an enterprise multi-analyst platform replaces public discovery and bundled SQLite with licensed exchange WebSocket/XBRL feeds, managed PostgreSQL (`RLS`) + `pgvector`, durable `Celery`/`Temporal` ingestion workers, OAuth2/OIDC SSO, and private VPC-hosted LLM extraction with human analyst verification workflows. See [docs/PHASE_2_ROADMAP.md](docs/PHASE_2_ROADMAP.md).

---

## End-to-End Demo Script (`Push → Network → Pull`)

1. **Open FINN on Mobile or Desktop:** Visit [https://finn-three-rho.vercel.app](https://finn-three-rho.vercel.app) (`Push` tab). Note the Watchlist Strip (`18` portfolio holdings), latest settled EOD date (`2026-12-15`), and `+ Add NSE Ticker` modal (pin `WIPRO` to customize the watchlist).
2. **Inspect Material Push Triage (`48h` Window):** Tap the **`48h`** filter tab. Expand the **Collapsed Routine Administrative Filings** section at the bottom to see how low-signal filings are separated from high-materiality disclosures, and toggle **Alerts** to adjust the Volume (`1.5x`–`5.0x`) and Price (`%`) anomaly sliders live.
3. **Trigger Push → Network Enrichment (`HDFCBANK` Directorate Change):** Locate the **15 Dec 2026 HDFCBANK Critical** announcement (*Appointment of Additional Independent Directors*). Inspect the verbatim Annexure bios extracted from pages `5`–`7` (`Bharat Anand`, `Anshula Kant`, `Shanti Lal Jain`) alongside the embedded **`Relevant Network Connection`** cards (`Karthik Balasubramanian` via *Syrma SGS 2021–2024* and `Lakshmi Narayan` via *CDSL 2015–2019*), tagged `[SYNTHETIC NETWORK PROFILE]`.
4. **Pivot Push → Pull (`Research HDFCBANK`):** Tap **`Research HDFCBANK`**. Confirm the Bank/NBFC template shows `Net Interest Income`, `PPOP`, `PAT`, and `EBITDA: Not Applicable`. Toggle **Consolidated** to confirm FINN refuses to silently substitute Standalone figures when Consolidated tables were not published.
5. **Audit Narrative vs. Numbers & Page Provenance (`KAYNES`):** Navigate to **`/pull/KAYNES`**. Inspect the 4-quarter Consolidated chart (`Q3 FY26`–`Q2 FY27`), Cash Quality alert (`H1 FY27 OCF -2,784 INR Mn`), and **Narrative vs. Numbers** quotes. Tap **`Revenue from Ops`** to open the **Primary-Source Evidence Drawer** and click the direct `#page=23` PDF citation link.
6. **Inspect Generalized Live Lookup & Entity-Resolution Guardrails (`/pull/WIPRO` & `/network`):** Open `/pull/WIPRO` to inspect live Yahoo `.NS` EOD data (`194.19`), primary BSE document links, and live-extracted Q2 transcript commentary; then tap **`Network`** in the navigation bar and expand **Entity-Resolution Integrity Audit** to review why fuzzy lookalikes (`Bharat Ananth` at `88.0%`, `Shantilal Jain` at `96.6%`) are deterministically rejected or held ambiguous.

---

## Documentation Index

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — System topology, SQLite+FTS5 layers, and deterministic pipeline rules
- [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md) — Exchange/IR/Yahoo source inventory, ToS boundaries, and honest coverage notes
- [docs/PRIVACY.md](docs/PRIVACY.md) — `owner_id` tenant scoping, synthetic PII boundary, and Phase 2 GDPR/DPDP governance
- [docs/IMPLEMENTATION_REPORT.md](docs/IMPLEMENTATION_REPORT.md) — Milestone commit log (`4ba9766` → final), deviations, live Vercel checks, and AI engineering record
- [docs/PHASE_2_ROADMAP.md](docs/PHASE_2_ROADMAP.md) — Licensed feeds, PostgreSQL RLS + `pgvector`, durable queues, and VPC LLM roadmap
- [docs/FEASIBILITY_AUDIT.md](docs/FEASIBILITY_AUDIT.md) & [docs/10_HOUR_EXECUTION_PLAN.md](docs/10_HOUR_EXECUTION_PLAN.md) — Frozen Phase A baseline audit and execution plan
