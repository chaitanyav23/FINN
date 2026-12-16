# FINN — Implementation Report & AI Build Record

**Project:** FINN — Mobile-First Financial Investment Intelligence Agent  
**Delivery Budget:** 10.0 Hours (1.25h Phase A Audit & Plan + 8.75h Phase B Autonomous Implementation)  
**Environment:** Windows 11, Python 3.12.4, Node.js 22.17.1, Vercel CLI 62.2.0 (`chaitanyav23` Hobby)

---

## 1. Phase & Milestone Execution Record

| Milestone | Scope Delivered | Commit |
|---|---|---|
| **Phase A — Audit & Plan** | Empirical environment/data-source/hosting audit (`FEASIBILITY_AUDIT.md`) and reconciled 10-hour execution plan (`10_HOUR_EXECUTION_PLAN.md`) | `4ba9766` |
| **M1 — Foundation & Seed** | Monorepo config (`vercel.json`, lean `requirements.txt`), 19-object SQLite+FTS5 schema, 22 companies, 18 holdings, 1,364 Yahoo EOD `.NS`/`.BO` bars, 220 doc links | `7fda12e` |
| **M2 — Push Engine** | Deterministic SEBI Reg 30 10-category classifier, routine collapse, 110 parsed Reg 30 PDFs, Annexure executive bio extraction, configurable EOD anomalies, live refresh + fallback | `64b22bb` |
| **M3 — Pull Engine** | Multi-quarter primary-PDF extraction (`KAYNES`, `SUNPHARMA`, `HDFCBANK` 4Q deep-verified + `CLEAN`, `ITC`, `CDSL`, `CHOLAFIN`, `HCLTECH`, `APOLLOHOSP`), Cash Quality, Narrative vs. Numbers, Evidence API, generalized live `WIPRO` lookup | `801d64e` |
| **M4 — Network Engine** | 42 synthetic profiles (39 active + 3 collision traps), multi-attribute entity resolution (`exact`/`probable`/`ambiguous`/`rejected`), owner-scoped `NetworkX` 1st/2nd-deg paths wired into Push & Pull | `97b746b` |
| **M5 — Mobile-First UI** | Institutional editorial Next.js App Router UI (`Push`, `Pull`, `Network`, Evidence Drawer, `+ Add Ticker`, threshold sliders, zero-error `next build`) | `362f227` |
| **M6 — QA & Screenshots** | 13 `pytest` backend/privacy tests + Playwright real-browser mobile (`390×844`) & desktop (`1440×900`) tests + 5 UI screenshots | `7521e11` |
| **M7 — Deploy & Docs** | Unified Vercel production deployment (`https://finn-three-rho.vercel.app`), live API + Playwright E2E verification, `README.md`, and complete docs suite | *(Final Commit on `main`)* |

---

## 1A. Live Production Deployment Verification (`https://finn-three-rho.vercel.app`)

- **Deployment Platform:** Vercel Hobby (`chaitanyav23s-projects/finn`, `framework: nextjs`, Node.js `22.x`, Python `3.12` Serverless Function via `api/index.py` with read-only `data/finn.db` bundled via `includeFiles`).
- **Anonymous Public Access Verified:**
  - `GET /api/health` -> `200 OK` (`companies: 22`, `portfolio_holdings: 18`, `market_observations: 1364`, `announcements: 110`, `financial_facts: 139`, `management_commentary: 13`, `synthetic_contacts: 42`)
  - `GET /api/portfolio` -> `200 OK` (`18` portfolio holdings)
  - `GET /api/push/digest?window=48h` -> `200 OK` (`priority_count: 6`, `routine_count: 15`, `HDFCBANK` Reg 30 director appointments with `Bharat Anand`, `Anshula Kant`, `Shanti Lal Jain` & `4` embedded synthetic network paths)
  - `GET /api/push/anomalies` -> `200 OK` (`5` deterministic EOD alerts)
  - `GET /api/pull/HDFCBANK`, `KAYNES`, `SUNPHARMA`, `CLEAN` -> `200 OK` (verified multi-quarter metrics, Consolidated/Standalone isolation, `#page=N` evidence endpoint `fact_c42b523dd3475bd1` -> `p.23`)
  - `GET /api/pull/WIPRO` -> `200 OK` (`live_auto_extracted` directly on Vercel Serverless Lambda: fetched live `.NS` EOD close `194.19` as of `2026-12-15`, linked `6` primary documents, parsed `3` BSE Q2 transcript commentary quotes, and left unparsed quantitative table metrics honestly blank with an explicit note)
  - `GET /api/network/overview` & `/api/network/query?mode=executive&target=Anshula%20Kant` -> `200 OK` (`39` active synthetic contacts, `6` clusters, `12` entity-resolution audit samples, `4` contextual matches)
- **Live Browser E2E Verification (`FINN_BASE_URL=https://finn-three-rho.vercel.app`):**
  - `python -m pytest -v tests/test_browser_smoke.py` -> `2 passed in 21.71s` (mobile `390×844` + desktop `1440×900`, zero console/page errors, zero horizontal overflow). (Updated line 101 in `tests/test_browser_smoke.py` from synchronous `.is_visible()` to `.wait_for(state="visible")` to accommodate real cloud latency when opening the Evidence Drawer.)

---

## 2. Key Engineering Deviations & Honest Corrections Made During Build

1. **Local Ollama Abandoned (Per Phase A Gate):** Testing `qwen2.5vl:3b` on the local 4 GB RTX 3050 yielded 70.9s load time and 1.7 tok/s generation (190s for 1 prompt). Rather than burning engineering budget tuning slow local GPU models, FINN uses 100% deterministic `PyMuPDF` + regex/table parsers with zero runtime LLM dependency.
2. **Unified Vercel Serverless Instead of HF Docker / Render:** Hugging Face Docker Spaces require a paid PRO plan for new creations and Render free Postgres expires in 30 days. Bundling Next.js + FastAPI (`api/index.py`) + read-only `data/finn.db` (1.56 MB) + `/tmp` live cache eliminated CORS, sleeping containers, and separate hosting accounts.
3. **HAL Tabular Name Extraction & HDFCBANK Bio Slicing Fixes (M2):** Initial Push parsing truncated multi-line table cells on HAL's CEO appointment (`Shrirang` instead of `Shrirang Anilrao Kothe`) and clipped HDFC Bank Annexure education paragraphs at 950 chars. Switched tabular management disclosures to `pymupdf.find_tables()` and extended Annexure bio extraction to 1,750 chars, capturing `Delhi School of Economics`, `Lady Shri Ram College`, `Jesus College, Cambridge`, and `Hans Raj College`.
4. **BSE Persistent HTTP Client & Retry Backoff (M2):** Opening fresh `httpx.Client` connections every 0.25s triggered `ConnectError` after ~59 BSE PDFs. Reusing a single persistent session with 0.5s pacing and exponential backoff achieved **110/110 parsed PDFs (0 fetch errors)**.
5. **Network SQL Projection & Spacing-Variant Fuzzy Trap Catch (M4):** Initial verification caught `p.person_kind` missing from `_load_owner_graph` SQL `SELECT` (causing 0 matches) and `token_sort_ratio` scoring `"Shantilal Jain"` vs `"Shanti Lal Jain"` at 75.9% due to whitespace difference. Adding `p.person_kind` and taking `max(token_sort_ratio, ratio)` resolved all 42 contacts and cleanly flagged `"Shantilal Jain"` as `ambiguous` (96.6%) and `"Bharat Ananth"` as `rejected` (88.0%).
6. **Windows `cmd.exe` Caret Path Workaround (M5):** Because the local working path contains `^^` (`Desktop\^^\FINN`), `npm run build` failed inside Windows `cmd.exe` (`^` stripped to `^`). Invoking `node node_modules/next/dist/bin/next build` directly bypassed `cmd.exe` cleanly while preserving standard `npm run build` compatibility on Vercel's Linux build servers.
7. **Clean Science Scanned Reg 33 Handling (M3):** Clean Science's raw Reg 33 PDF contains a noisy OCR scan layer; FINN verified Clean Science's Consolidated & Standalone Q2 FY27 figures directly from its digital Q2 Investor Presentation (`p.6`) and surfaces an explicit note in the UI.

---

## 3. AI-Assisted Development Record

- **Phase A Planning & Feasibility:** Conducted with Claude Opus 5.5 (High) and Gemini 4 Carbon (High) — strictly read-only inspection, PDF reading, data/hosting probes, and planning documentation.
- **Phase B Autonomous Orchestration & Execution:** Executed under the approved Phase A plan across Orchestrator / Gemini 4 Neon, performing deterministic verification after every milestone (`TestClient`, SQLite integrity assertions, `pytest`, and Playwright real-browser mobile/desktop runs) and visually inspecting generated PNG screenshots before release.
- **Human Judgment / Verification Gates:** Every verified anchor financial metric (`KAYNES`, `SUNPHARMA`, `HDFCBANK`, `CLEAN`, `ITC`, `CDSL`, `CHOLAFIN`, `HCLTECH`, `APOLLOHOSP`) and executive biography (`HDFCBANK` Annexures II–IV) was cross-checked directly against cached primary PDF page text and page numbers before committing.
