# FINN — System Architecture

## 1. Architectural Pattern: Unified Modular Monolith

FINN is built as a **single-deployable modular monolith** uniting a mobile-first Next.js App Router frontend with a Python FastAPI serverless backend, backed by a pre-seeded read-only SQLite + FTS5 snapshot and an ephemeral runtime cache.

```mermaid
flowchart LR
    subgraph Offline["Local Preprocessing ETL (scripts/build_snapshot.py)"]
        YF["Yahoo Finance EOD (.NS/.BO)"] --> MM["market_math.py\n(20D Vol & Daily % Return)"]
        IDX["Public Document Index\n(Polite >=2s Discovery + NSE RSS)"] --> PDF["Official BSE/NSE/IR PDFs\n(.cache/pdfs/, SHA-256)"]
        PDF --> PARSER["PyMuPDF Parsers\n(Reg 30 Bios · Tables · Transcripts)"]
        SYN["Synthetic Network Seed\n(data/seeds/synthetic_network.json)"] --> ER["entity_resolver.py\n(RapidFuzz + Multi-Attribute Rules)"]
        MM --> DB[("data/finn.db\nSQLite 3.45 + FTS5")]
        PARSER --> DB
        ER --> DB
    end

    subgraph Runtime["Unified Vercel Hobby Deployment ($0)"]
        UI["Next.js App Router (Tailwind + Recharts)\n/push · /pull · /network · Evidence Drawer"]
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

### Why This Architecture
1. **Single Vercel Deployment (No CORS, No Cold-Sleeping Containers):** Vercel routes `/api/*` natively to `api/index.py` (FastAPI ASGI) and all page routes to Next.js. Alternatives rejected in Phase A (`docs/FEASIBILITY_AUDIT.md`): Hugging Face Docker Spaces (now requires paid PRO) and Render Free (15-min idle sleep + 30-day Postgres expiry).
2. **Lean Serverless Footprint (<100 MB Python Bundle):** Production `requirements.txt` contains only `fastapi`, `pydantic`, `httpx`, `beautifulsoup4`, `pymupdf`, `rapidfuzz`, and `networkx`. Heavy batch/QA libraries (`yfinance`, `pandas`, `pdfplumber`, `uvicorn`, `pytest`, `playwright`) stay isolated in `requirements-dev.txt`.
3. **Read-Only Snapshot + Ephemeral `/tmp` Cache:** Opening `data/finn.db` with `?mode=ro` URI guarantees compatibility with read-only serverless filesystems, while user watchlist pins and alert thresholds persist in browser `localStorage`, and live unseen NSE ticker lookups or RSS refreshes cache cleanly in `/tmp/finn_live_cache.db`.
4. **PostgreSQL Migration Seam:** All DDL avoids SQLite-proprietary syntax outside `document_chunks_fts` (replaceable with Postgres `tsvector` + GIN index in Phase 2), and every private table carries explicit `owner_id` scoping ready for Postgres Row-Level Security (RLS).

---

## 2. Deterministic-First Pipeline & Provenance Layers

Per the Phase A benchmark (`qwen2.5vl:3b` on RTX 3050 Laptop 4 GB VRAM required 70.9s model load and generated 1.7 tok/s), local LLM inference was excluded from both offline critical paths and runtime execution. All extraction, classification, and quantitative logic is 100% deterministic Python:

- **Push (`backend/extraction/announcement_classifier.py`, `market_math.py`, `pdf_parser.py`):**
  - Maps exchange filings + page-1 PDF prose into 10 SEBI LODR categories (`kmp_appointment_resignation`, `management_change`, `mna_acquisitions`, `financial_results`, `fundraising`, `major_capex`, `litigation_regulatory`, `board_meeting`, `investor_meeting`, `routine_admin`).
  - Collapses routine administrative filings (`is_routine = 1`) behind an expandable UI drawer.
  - Computes EOD daily returns and trailing 20-day average volume ratios **strictly excluding session $t$** from its own baseline (`mean(volume[t-20 : t])`), dropping unsettled/null bars (`close IS NULL OR volume <= 0`).
- **Pull (`backend/extraction/pull_parser.py`, `pull_builder.py`, `backend/routers/pull.py`):**
  - Enforces strict `Consolidated` vs. `Standalone` isolation; QoQ and YoY deltas refuse cross-basis comparisons.
  - Enforces domain-accurate accounting templates: Banks/NBFCs (`HDFCBANK`, `CHOLAFIN`) display `Net Interest Income`, `Net Revenue`, `PPOP`, `PBT`, `PAT` and mark `EBITDA` as `Not Applicable` rather than fabricating it.
  - Preserves five provenance layers (`raw_extracted`, `derived_calculation`, `manually_verified`, `deterministic_rule`, `verified_primary`) with verbatim PDF page excerpts and clickable `#page=N` links.
- **Network (`backend/network/entity_resolver.py`, `graph_service.py`):**
  - Evaluates multi-attribute match evidence across DIN (`S_id`), normalized `RapidFuzz` similarity (`S_name`), canonicalized employer (`S_org`), overlapping tenure intervals (`S_tenure`), and alma mater (`S_edu`) to emit `exact`, `probable`, `ambiguous`, or `rejected` decisions—strictly blocking name-only merges.
  - Constructs an owner-scoped `NetworkX` graph surfacing 1st- and 2nd-degree paths natively inside Push filing cards and Pull company views.

---

## 3. Repository Layout

```text
FINN/
├── api/index.py                 # Vercel Python Serverless entrypoint
├── backend/
│   ├── app.py                   # FastAPI application + /api/health
│   ├── config.py                # Paths, timeouts, owner defaults
│   ├── db.py                    # 19-object SQLite + FTS5 schema & /tmp live cache
│   ├── models.py                # Pydantic request/response schemas
│   ├── extraction/              # Market math, classifiers, Reg 30 & Pull PDF parsers
│   ├── network/                 # Multi-attribute entity resolver, NetworkX graph service
│   └── routers/                 # portfolio, push, pull, network REST APIs
├── data/
│   ├── finn.db                  # Committed read-only SQLite snapshot (~1.6 MB)
│   └── seeds/                   # companies.json (22 tickers) & synthetic_network.json (42 profiles)
├── docs/                        # Phase A audit/plan, screenshots, architecture, privacy & roadmap docs
├── scripts/build_snapshot.py    # Idempotent multi-stage snapshot ETL
├── src/                         # Next.js 15 App Router mobile-first editorial UI
├── tests/                       # pytest backend unit/privacy suite + Playwright mobile/desktop E2E
├── next.config.mjs              # Local dev/start FastAPI proxy rewrite
├── requirements.txt             # Lean Vercel Python runtime (<100 MB)
├── requirements-dev.txt         # Local ETL, Playwright & pytest dependencies
└── vercel.json                  # Unified Next.js + FastAPI serverless deployment config
```
