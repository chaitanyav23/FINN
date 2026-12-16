# FINN — Privacy, Security & Data Governance

## 1. Core Principle: Private Network Capital vs. Public Market Data

FINN handles two fundamentally different data classes:
- **Public Regulatory & Market Data:** NSE/BSE corporate filings, primary PDFs, financial facts, and EOD OHLCV bars.
- **Investor-Owned Relationship Data:** Contact records, how the investor knows each person, relationship strength, interaction recency, and entity-resolution match logs.

Private relationship records are **never** leaked onto public company or portfolio endpoints.

---

## 2. Prototype Security & Privacy Controls Implemented

1. **100% Synthetic PII Boundary:**
   - All 42 profiles in `data/seeds/synthetic_network.json` carry `is_synthetic = 1` and fictional identities.
   - Zero real personal phone numbers, residential addresses, personal emails, or scraped social-network credentials/sessions exist anywhere in the codebase or database.
   - Real executives (`Bharat Anand`, `Anshula Kant`, `Shanti Lal Jain`, `S. Damodharan`, `Shrirang Anilrao Kothe`, etc.) appear solely as public regulatory `filing_executive_real` nodes (`is_synthetic = 0`) derived strictly from official BSE/NSE Regulation 30 PDFs.
2. **Owner / Tenant Scoping (`owner_id`):**
   - Private tables (`contacts`, `relationships`, `entity_matches`, `portfolio_holdings`, `alert_rules`, `alerts`) enforce a mandatory `owner_id` column.
   - Every query in `backend/network/graph_service.py` requires an explicit `owner_id` parameter (`WHERE owner_id = ?`). Querying with any non-matching `owner_id` returns zero contacts and zero collision logs (verified by `tests/test_privacy_and_fallback.py`).
3. **Endpoint & Cache Isolation:**
   - Public endpoints (`/api/portfolio`, `/api/push/anomalies`, `/api/pull/{ticker}/evidence/{id}`) never query `contacts` or `relationships`.
   - Contextual network recommendations are computed server-side inside owner-scoped helper functions (`get_contextual_matches_for_filing`, `get_contextual_matches_for_company`) without caching personal relationship edges inside shared LLM prompts or public document caches.
4. **Anti-False-Merge Entity Resolution:**
   - `backend/network/entity_resolver.py` requires multi-attribute corroboration (DIN, normalized name, canonicalized employer, overlapping tenure interval, and alma mater).
   - High-similarity name-only matches without corroborating attributes are deterministically marked `rejected` or `ambiguous` (e.g., `"Bharat Ananth"` at 88.0% similarity -> `rejected`; `"Shantilal Jain"` at 96.6% with missing dates -> `ambiguous`) and never merged into investor profiles.
5. **Runtime & Input Safety:**
   - Read-only SQLite access (`?mode=ro`), parameterized SQL statements (preventing SQL injection), strict NSE symbol validation (`^[A-Z0-9&-]{1,20}$`), Pydantic query bounds, bounded 6–8s upstream HTTP timeouts, `.env` exclusion in `.gitignore`, and zero hardcoded API keys.

---

## 3. Production Security, Consent & Retention Architecture (Phase 2)

Transitioning FINN from a single-tenant prototype to an institutional multi-advisor deployment requires:
- **Authentication & RBAC:** Enterprise OAuth2 / OIDC SSO (`Okta` / `Microsoft Entra ID` / `Google Workspace`) binding an immutable verified `owner_id` and `firm_tenant_id` from signed JWT claims rather than a prototype default constant.
- **Database Kernel Isolation:** PostgreSQL **Row-Level Security (RLS)** policies (`CREATE POLICY owner_isolation ON contacts USING (owner_id = current_setting('app.current_owner_id'))`) so isolation holds even on raw SQL access.
- **Explicit Consent & Revocable Connectors:** Explicit user opt-in before importing calendar/email/CRM metadata; OAuth tokens stored in cloud KMS / Vault with envelope encryption and one-click revocation.
- **Minimal Retention & Right to Erasure:** Persist only career-overlap tuples (`name`, `org`, `role`, `tenure_years`, `alma_mater`) with configurable TTLs on interaction logs, full GDPR/DPDP-compliant `DELETE CASCADE` + cryptographic audit tombstones on user offboarding, and private VPC-hosted inference so proprietary relationship graphs never traverse third-party LLM training endpoints.
