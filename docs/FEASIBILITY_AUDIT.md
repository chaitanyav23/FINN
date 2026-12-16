# FINN — Feasibility Audit (Phase A)

**Audit date:** 17 Dec 2026, 01:16–01:30 IST
**Auditor:** AGY CLI agent (Claude Opus 5.5, High effort), Phase A — planning only
**Scope:** Read-only inspection of the repository, local machine, deployment tooling, data sources and inference options. The only files created in the repository are this document and `docs/10_HOUR_EXECUTION_PLAN.md`. Throwaway probe scripts and downloaded sample filings were kept **outside** the repository, in the agent's scratch directory.

Every finding below is marked **[Verified]** (I observed it directly in this session), **[Reported]** (it comes from a web search of vendor documentation and has not been checked in a vendor console), or **[Unverified]** (it is an assumption that Phase B must test).

---

## 1. Repository and Git state

| Item | Finding |
|---|---|
| Branch / HEAD | `main` at `ed208d9` ("Empty readme and supporting initial docs committed"), up to date with `origin/main`, working tree clean **[Verified]** |
| Remote | `origin → https://github.com/chaitanyav23/FINN.git`; `git ls-remote` succeeds, so push credentials (Git Credential Manager) are present **[Verified]** |
| Visibility | **Public**, `has_pages=false` (unauthenticated GitHub API call) **[Verified]** |
| Files | `1.%20ENAM_Founding AI Engineer Build Challenge_Main.pdf` (5 pp.), `Project Proposal_ FINN — ….pdf` (8 pp.), `README.md` (empty) **[Verified]** |
| Note | On disk, the brief's filename contains a literal `%20` (URL-encoded). It is harmless, so I will not rename it, which keeps the history untouched. |
| Missing input | The brief mentions a companion document, *"Reference: Announcement Categories & Financial Glossary"*, which is **not in the repository**. I will derive the announcement taxonomy from SEBI LODR Regulation 30 / Schedule III categories and the actual BSE subject lines seen in this audit. If you have the companion file, adding it would sharpen the taxonomy, but the plan does not depend on it. |

Both PDFs were read in full. Key requirements from the brief, in priority order:

1. Mobile-first working prototype.
2. All three layers (Push, Pull, Network) working, with Network woven into Push and Pull.
3. Pull grounded only in primary sources.
4. Research engine generalises to any NSE ticker.
5. "Thin-but-working beats broad-but-broken."
6. Architecture writeup covering pipelines, privacy, LLM use and cloud.
7. Efficiency and smart model routing earn credit.

## 2. Local environment

| Tool | Status |
|---|---|
| OS / CPU / RAM / disk | Windows; AMD Ryzen 7 6800H; 15.2 GB RAM; ~85 GB free on C: **[Verified]** |
| GPU | NVIDIA **RTX 3050 Laptop, 4 GB VRAM**, driver 596.36 (also visible inside WSL2) **[Verified]** |
| WSL2 | Ubuntu (WSL 2), Python 3.12.3 **[Verified]** |
| Python | 3.12.4 (Windows). Already installed: fastapi 0.162, uvicorn 0.54, pydantic 2.14, pandas 2.2, httpx, requests, beautifulsoup4, RapidFuzz 3.14, networkx 3.3, pytest 9.2, huggingface-hub **[Verified]** |
| Python libs **missing** | PyMuPDF (`fitz`), pdfplumber, pypdf, **yfinance**, SQLAlchemy, playwright, ollama-python. Phase B will install them; Phase A forbids it **[Verified]** |
| SQLite | 3.45.3 with **FTS5 available** **[Verified]** |
| Node / npm | Node 22.17.1, npm 10.9.2 (no pnpm/yarn/bun) **[Verified]** |
| PostgreSQL | Local `psql` 17 client present. Irrelevant to deployment **[Verified]** |
| Docker | Not installed **[Verified]** |
| Tesseract OCR | Not installed. The filings sampled all have text layers, so OCR is excluded **[Verified]** |
| Ollama | v0.40.22; only model installed: `qwen2.5vl:3b` (3.2 GB, vision-language) **[Verified]** |
| AGY CLI | `agy` present. This session has no browser-automation tool, so browser smoke tests will use Playwright (Python), installed in Phase B **[Verified]** |

## 3. Deployment tooling and authentication state

No credentials were printed or stored.

| Tool | Status | Implication |
|---|---|---|
| Vercel CLI 62.2.0 | Installed. **`vercel whoami` → "The specified token is not valid. Use `vercel login`"** **[Verified]** | **Blocker for deployment.** You need to run `vercel login` once (interactive browser OAuth, which I cannot do for you), or connect the repo to Vercel in the dashboard. |
| GitHub CLI (`gh`) | Not installed **[Verified]** | Git push works through Git Credential Manager. Repo settings (e.g. Pages) cannot be changed without your action, and I will not change them. |
| Hugging Face CLI | Installed and **authenticated** (account handle visible; not repeated here) **[Verified]** | Docker/Gradio Spaces on free CPU reportedly now require a paid PRO plan for new Spaces **[Reported]**, so they are rejected as a backend host. Static Spaces stay free but cannot run Python. |
| Render, Fly, Railway, Netlify, Supabase, Neon, Cloudflare CLIs | Not installed / not authenticated **[Verified]** | Each would need a new account login, which is no better than Vercel. |

## 4. Hosting and database feasibility (zero cost)

| Option | Free-tier facts | Verdict |
|---|---|---|
| **Vercel Hobby: Next.js + Python (FastAPI) functions in one project** | $0; non-commercial use only; 1M invocations/mo; 4 active-CPU-h/mo; 300 s max function duration; 500 MB Python bundle; FastAPI detected zero-config **[Reported]**. The `api/index.py` + Next.js rewrite pattern is an established Vercel template **[Reported]** | **Recommended.** Single deployable, no separate backend host, no sleeping container, CDN caching for free. |
| Render free web service | Spins down after 15 min idle (~1 min cold start); free Postgres **expires after 30 days** **[Reported]** | Fallback only. A cold start during a demo is a bad first impression, and the database expiry is unacceptable. |
| HF Spaces (Docker) | Paid plan reportedly required for new Docker Spaces **[Reported]** | Rejected. |
| GitHub Pages (static export) | Free for public repos; needs Pages enabled in repo settings (your action) | Emergency fallback. Precomputed data only; live ad-hoc research would not work. |
| Supabase / Neon Postgres | Free tiers exist; each needs a new account and credentials **[Unverified this session]** | **Not needed.** See below. |
| **SQLite file built by the pipeline, committed, bundled read-only into the function** | No account, no expiry, no cold-connect latency; FTS5 available | **Recommended database.** Runtime writes are not required (thresholds and watchlist live client-side; live ad-hoc results are cached in the function's `/tmp` and at the CDN). The data layer uses a `DATABASE_URL`-style abstraction, so Postgres can be swapped in for Phase 2. |

**Zero-cost verdict:** Achievable. The only external dependency is a free Vercel Hobby account, which you control.

## 5. Data-source accessibility (probed politely: single requests, ≥2 s spacing, no evasion)

| Source | Probe result | Decision |
|---|---|---|
| **NSE website and JSON API** (`nseindia.com/api/corporate-announcements`) | **HTTP 403** (anti-bot) **[Verified]** | **Will not be used or circumvented.** |
| **NSE official RSS** (`nsearchives.nseindia.com/content/RSS/Online_announcements.xml`) | **HTTP 200**, live, only ~3 latest items market-wide, each linking to a primary PDF on `nsearchives` **[Verified]** | Optional live "ticker tape" supplement; too shallow to serve as the digest source. |
| **BSE JSON API** (`api.bseindia.com/...AnnSubCategoryGetData`) | **HTTP 403** **[Verified]** | **Will not be used or circumvented.** |
| BSE notices RSS | HTTP 200, but exchange notices only, not company filings **[Verified]** | Not useful. |
| **BSE primary PDFs** (`bseindia.com/stockinfo/AnnPdfOpen.aspx?Pname=…`, `xml-data/corpfiling/AttachHis/…`) | **HTTP 200, valid PDFs** (0.2–17 MB) **[Verified]** | **Primary evidence source.** Every announcement and financial fact links here. |
| NSE archive PDFs (`nsearchives.nseindia.com/corporate/…`) | HTTP 200, valid PDF **[Verified]** | Primary evidence source. |
| **Screener.in company page** | HTTP 200. The `#documents` section lists per-company **announcements** (BSE subject + date + BSE PDF link), **annual reports** (2019–2026, BSE links), and **concall transcripts/PPTs** (BSE/IR links; 24 transcripts for Sun Pharma) **[Verified]**. `robots.txt` allows `/company/` and disallows `/company/source/quarter/*` **[Verified]** | Used **only as a document-link index** for discovery. See the terms caveat below. |
| Screener.in terms of use | Licence is for *"personal, non-commercial transitory viewing only… may not… use the materials… for any public display… or 'mirror' the materials"* **[Verified]** | **FINN will never display or store Screener's content:** no compiled numbers, ratios, or the one-line AI summaries Screener appends to announcement titles. It stores only the **primary document URLs** (BSE/NSE/IR) and the exchange subject line, and every displayed fact comes from parsing the primary PDF. Using Screener even as a link index in a public demo carries some residual terms risk. See Risk R3 in the plan. |
| **Yahoo Finance chart API** (what yfinance wraps) | HTTP 200 for `RELIANCE.NS` and `RELIANCE.BO`. Latest daily bar is 16 Dec 2026 **[Verified]** | EOD prices and volume. yfinance in the offline pipeline; a lightweight direct call for live refresh of ad-hoc tickers. Unofficial and unlicensed, labelled as such. |
| Yahoo from cloud IPs | Not tested. Yahoo commonly rate-limits datacentre IPs **[Unverified]** | Mitigation: the deployed app serves the precomputed snapshot; live refresh is best-effort with a visible cached fallback. |
| LinkedIn | Not accessed. Scraping is prohibited by its terms. | **Synthetic network only.** Real executives' backgrounds come **from the "brief profile" in the company's own Regulation 30 filing**, which is legitimate primary data. |

### 5.1 Real announcements found in the candidate portfolio (sample, last ~45 days)

The probe confirmed rich, genuinely recent material events. These were read from the primary PDFs, not from Screener summaries:

- **HDFC Bank, 15 Dec 2026: "Appointment of Independent Directors".** Bharat Anand (DIN 02806475), Anshula Kant (DIN 06998644) and Shanti Lal Jain (DIN 07692739). The PDF contains **full brief profiles** (Annexures II–IV) with employers, roles, dated tenures and education. Examples: Kant was ex-MD & CFO of the World Bank Group and spent 35 years at SBI; Jain was MD & CEO of Indian Bank from Sep 2021 to Dec 2024, before that ED at Bank of Baroda, and CFO at Allahabad Bank. **[Verified, read pp. 1–7]**
- Sun Pharma, 11 Dec: completion of the Organon & Co. acquisition (M&A). 1 Dec: cessation of S. Damodharan, CEO – API Business (resignation, letter attached) **[Verified, read]**
- HAL, 13 Nov: Shrirang Anilrao Kothe appointed CEO (Helicopter Complex). **The filing has no profile.** 4 Dec: transfers of GM (Finance) **[Verified, read]**
- Others listed in the index: ITC Infotech / Happiest Minds strategic combination (14 Dec); Apollo Hospitals land acquisition for a 500-bed hospital (14 Dec); Cholamandalam ₹5,000 cr QIP approval (10 Dec) and GST order (16 Dec); Reliance ₹1.40 cr GST penalty (1 Dec); Bharti Airtel DoT penalty (9 Dec); Navin Fluorine stock split and auditor change (11 Dec); SRF customs penalties and an independent director's resignation; Crompton solar orders; Infosys board-meeting intimation for Q3 results; Trent and Dixon director appointments. **[Verified: titles/links. Contents: only those marked "read" above]**

**Conclusion:** The critical acceptance scenario can be built on **real data**. The **HDFC Bank 15 Dec appointment filing** is the anchor: it is recent, material, and has filing-sourced backgrounds with dated employment history that synthetic contacts can overlap with. Filing text extraction works: all sampled PDFs have a text layer.

## 6. Model and inference feasibility

| Test | Result |
|---|---|
| `qwen2.5vl:3b` via Ollama HTTP API, one 95-token classification prompt | Correct JSON answer, but **model load 70.9 s, generation 1.7 tokens/s, total 190 s**; 2.8 GB VRAM used **[Verified]** |
| CLI invocation (`ollama run`) | Hung on the first attempt (killed after ~2 min) **[Verified]** |

**Assessment:** At these speeds, local LLM inference **cannot be on any critical path** and must never run in the deployed app. A text-only 3B model (e.g. `qwen2.5:3b-instruct`, ~1.9 GB) would likely be much faster on 4 GB VRAM, but that is **[Unverified]**. Phase B allows at most 10 minutes to pull and benchmark it.

**Decision: deterministic-first architecture, with the LLM optional.**
- Announcement classification, materiality, amount extraction, appointee/DIN extraction, financial table extraction and all calculations: **deterministic Python** (regex + layout rules + PyMuPDF).
- Narrative-vs-numbers: deterministic candidate-sentence retrieval from transcripts (keyword/pattern + FTS5, with page numbers). If a fast local model is available, it classifies and structures the candidates; otherwise a rule classifier does. Every interpretation is stored as an *interpretation* with `method` and `verification_status`, and the deep-dive companies get a verification pass against the source page.
- **No external LLM API at runtime.** This satisfies the $0 constraint and the "no model priors" rule for Pull.
- The coding agent's own models (Opus, Gemini) are development tools, not product dependencies. Any agent-assisted curation is labelled as such in the data (`method = "agent_assisted"`) and in `docs/IMPLEMENTATION_REPORT.md`.

## 7. Credentials and authorization blockers

| # | Blocker | Needed for | Alternative if not provided |
|---|---|---|---|
| B1 | **Vercel login** (`vercel login`, or import the GitHub repo in the Vercel dashboard) | Public deployment | (a) You enable GitHub Pages and I ship a static, precomputed build (no live ad-hoc research); or (b) local-only demo plus recorded screenshots. Both are materially worse. |
| — | No paid service, API key, database account or LinkedIn access is required. | | |

I will start Phase B without B1 and request it only at the deployment step (around hour 8), so it never blocks building.

## 8. Known limitations (to be carried into the README)

1. **No licensed exchange feed.** Announcements are discovered through a public document index and the primary PDFs are fetched from BSE/NSE. Publication **time** is usually unavailable (date only) and will be shown as such.
2. **EOD only.** Yahoo data is unofficial, delayed, and may contain gaps or adjustments. No intraday or real-time prices.
3. **Snapshot freshness.** The deployed database is a snapshot taken at the last pipeline run. The digest window is anchored to the snapshot time and labelled. Optional scheduled refresh through GitHub Actions is a stretch goal.
4. **Generalised Pull is best-effort.** For any ticker, FINN finds primary documents and attempts deterministic extraction from the latest results filing. Unverified values are labelled "auto-extracted, unverified". Where no results filing can be found in the index, metrics show "unavailable". Only the deep-dive companies carry verified facts.
5. **Banks and NBFCs** do not report EBITDA. FINN shows bank-appropriate metrics (Total income, Net interest income, Operating profit, PBT, PAT) and marks EBITDA "not applicable" rather than inventing it.
6. **Network is entirely synthetic.** Overlaps with real executives are *inferred co-employment from filing-disclosed career histories*, never presented as confirmed relationships.
7. **Local LLM is too slow** on this hardware for bulk use (§6).

## 9. Things I could not verify in Phase A

- Vercel free-tier limits and Python-runtime behaviour in a real deployment (no valid login).
- Whether Yahoo or Screener requests from Vercel's datacentre IPs are throttled.
- PyMuPDF table-extraction accuracy on the actual quarterly-results PDFs (library not installed in Phase A; the text layer was confirmed by reading the PDFs).
- Availability of older quarterly-results PDFs (Q3–Q4 FY26) for the deep-dive companies. Screener's announcement list only covers roughly the last 1–2 months. Older filings will be acquired manually from the company IR pages, recording provenance, or the 4-quarter trajectory is reduced to the periods actually evidenced.
- Speed of a text-only local model.
