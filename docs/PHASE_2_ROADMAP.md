# FINN — Phase 2 Enterprise Production Roadmap

The Phase 1 prototype validates the integrated **Push → Network → Pull** workflow on $0 infrastructure. Transitioning FINN into an institutional multi-team investment platform requires targeted infrastructure upgrades without changing the core product workflows:

## 1. Official Exchange & Financial Data Feeds
- Replace polite public-index PDF discovery and unofficial Yahoo Finance EOD endpoints with **licensed NSE/BSE corporate announcement WebSocket/XML feeds**, institutional EOD & intraday market feeds (e.g., NSE Data & Analytics / Bloomberg / FactSet), and automated company IR webhook subscriptions for guaranteed sub-minute SLAs.
- Add automated SEBI XBRL / iXBRL ingestion alongside PDF table verification so structured quarterly filings across all 2,000+ NSE-listed equities update deterministically upon release.

## 2. Persistent Managed Database & Durable Ingestion Workers
- Swap the bundled read-only SQLite snapshot (`data/finn.db`) for **managed PostgreSQL (`Supabase` / `AWS RDS`) + `pgvector`**, replacing `document_chunks_fts` with Postgres `tsvector` GIN indexes plus hybrid semantic chunk retrieval over multi-hundred-page Annual Reports.
- Move `scripts/build_snapshot.py` into **durable scheduled background queues (`Celery` / `Temporal` / `AWS ECS`)** triggered continuously by exchange announcement webhooks and market-close events, pushing real-time mobile/email/Slack alerts.

## 3. Multi-Tenant Security, Compliance & Governance
- Enforce **Enterprise OAuth2 / OIDC SSO** (`Okta`, `Entra ID`) with strict RBAC (Analyst, PM, Compliance Officer) and **PostgreSQL Row-Level Security (`RLS`)** isolating each investor's private contact graph (`owner_id`, `firm_id`).
- Add opt-in encrypted contact connectors (CRM, calendar, email headers) backed by KMS envelope encryption, consent audit logs, TTL retention policies, and right-to-erasure workflows.
- Emit **SOC 2-compliant immutable audit logs** recording every financial claim access, entity merge approval/rejection, and relationship query.

## 4. Private Managed LLM Inference & Analyst Review Loop
- Deploy **private VPC-hosted open-weights or enterprise LLM endpoints** (zero external training retention) strictly for complex multi-page Annual Report footnote parsing and cross-quarter guidance synthesis, keeping deterministic Python extraction and human analyst sign-off (`verified` vs. `unverified_auto`) as mandatory guardrails.
- Add a one-click **"Confirm / Reject Ambiguous Match"** analyst workflow on `entity_matches` and native iOS/Android push wrappers (Expo / React Native) reusing the exact FastAPI domain contracts.
