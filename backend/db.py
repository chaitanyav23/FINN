"""SQLite + FTS5 database schema, connection helpers, and live ephemeral cache."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from backend.config import DEFAULT_DB_PATH, LIVE_CACHE_DB_PATH

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS ingestion_runs (
    run_id TEXT PRIMARY KEY,
    started_at TEXT NOT NULL,
    completed_at TEXT,
    pipeline_mode TEXT NOT NULL,
    status TEXT NOT NULL,
    notes TEXT
);

CREATE TABLE IF NOT EXISTS source_references (
    source_id TEXT PRIMARY KEY,
    source_name TEXT NOT NULL,
    retrieval_method TEXT NOT NULL,
    original_url TEXT NOT NULL,
    retrieved_at TEXT NOT NULL,
    sha256_hash TEXT,
    data_coverage TEXT,
    known_limitations TEXT,
    ingestion_run_id TEXT REFERENCES ingestion_runs(run_id)
);

CREATE TABLE IF NOT EXISTS companies (
    company_id TEXT PRIMARY KEY,
    nse_ticker TEXT UNIQUE NOT NULL,
    bse_scrip_code TEXT,
    company_name TEXT NOT NULL,
    sector TEXT NOT NULL,
    industry TEXT,
    market_cap_tier TEXT,
    statement_template TEXT NOT NULL DEFAULT 'corporate',
    is_portfolio INTEGER NOT NULL DEFAULT 0,
    is_preindexed_adhoc INTEGER NOT NULL DEFAULT 0,
    business_summary TEXT,
    summary_source_id TEXT REFERENCES source_references(source_id)
);

CREATE TABLE IF NOT EXISTS portfolio_holdings (
    holding_id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    company_id TEXT NOT NULL REFERENCES companies(company_id),
    weight_pct REAL,
    conviction_tier TEXT,
    thesis_tag TEXT,
    added_at TEXT NOT NULL,
    UNIQUE(owner_id, company_id)
);

CREATE TABLE IF NOT EXISTS market_observations (
    obs_id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL REFERENCES companies(company_id),
    exchange TEXT NOT NULL,
    trading_date TEXT NOT NULL,
    open_price REAL,
    high_price REAL,
    low_price REAL,
    close_price REAL NOT NULL,
    volume INTEGER NOT NULL,
    prev_close REAL,
    daily_return_pct REAL,
    avg_volume_20d REAL,
    volume_ratio_20d REAL,
    source_id TEXT NOT NULL REFERENCES source_references(source_id),
    UNIQUE(company_id, exchange, trading_date)
);

CREATE TABLE IF NOT EXISTS financial_documents (
    document_id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL REFERENCES companies(company_id),
    doc_type TEXT NOT NULL,
    title TEXT NOT NULL,
    fiscal_year TEXT,
    fiscal_quarter TEXT,
    period_end_date TEXT,
    filing_date TEXT,
    page_count INTEGER,
    parse_status TEXT NOT NULL,
    source_id TEXT NOT NULL REFERENCES source_references(source_id)
);

CREATE TABLE IF NOT EXISTS announcements (
    announcement_id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL REFERENCES companies(company_id),
    exchange TEXT NOT NULL,
    published_date TEXT NOT NULL,
    published_time TEXT,
    ingested_at TEXT NOT NULL,
    data_origin TEXT NOT NULL,
    raw_subject TEXT NOT NULL,
    event_category TEXT NOT NULL,
    priority TEXT NOT NULL,
    materiality_score INTEGER NOT NULL,
    materiality_explanation TEXT NOT NULL,
    short_summary TEXT NOT NULL,
    is_routine INTEGER NOT NULL DEFAULT 0,
    dedup_fingerprint TEXT UNIQUE NOT NULL,
    document_id TEXT REFERENCES financial_documents(document_id),
    source_id TEXT NOT NULL REFERENCES source_references(source_id)
);

CREATE TABLE IF NOT EXISTS events (
    event_id TEXT PRIMARY KEY,
    announcement_id TEXT NOT NULL REFERENCES announcements(announcement_id),
    company_id TEXT NOT NULL REFERENCES companies(company_id),
    event_type TEXT NOT NULL,
    person_name_raw TEXT,
    person_din TEXT,
    role_title TEXT,
    effective_date TEXT,
    deal_value_inr_cr REAL,
    extracted_bio_snippet TEXT,
    page_number INTEGER,
    extraction_method TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS alert_rules (
    rule_id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    rule_type TEXT NOT NULL,
    volume_multiplier_threshold REAL DEFAULT 2.0,
    price_change_pct_threshold REAL DEFAULT 3.0,
    min_priority TEXT DEFAULT 'HIGH',
    is_active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS alerts (
    alert_id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    company_id TEXT NOT NULL REFERENCES companies(company_id),
    alert_type TEXT NOT NULL,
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

CREATE TABLE IF NOT EXISTS document_chunks (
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

CREATE VIRTUAL TABLE IF NOT EXISTS document_chunks_fts USING fts5(
    chunk_id UNINDEXED,
    company_id UNINDEXED,
    chunk_text,
    section_heading
);

CREATE TABLE IF NOT EXISTS financial_facts (
    fact_id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL REFERENCES companies(company_id),
    metric TEXT NOT NULL,
    period_label TEXT NOT NULL,
    period_end_date TEXT NOT NULL,
    duration_months INTEGER NOT NULL,
    basis TEXT NOT NULL,
    raw_value_text TEXT,
    value REAL NOT NULL,
    unit TEXT NOT NULL,
    normalized_inr_cr REAL,
    record_layer TEXT NOT NULL,
    is_reported INTEGER NOT NULL,
    calculation_formula TEXT,
    confidence TEXT NOT NULL,
    document_id TEXT NOT NULL REFERENCES financial_documents(document_id),
    page_number INTEGER NOT NULL,
    evidence_snippet TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS management_commentary (
    commentary_id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL REFERENCES companies(company_id),
    source_period TEXT NOT NULL,
    target_period TEXT,
    commentary_type TEXT NOT NULL,
    topic TEXT NOT NULL,
    speaker_name TEXT,
    speaker_role TEXT,
    verbatim_quote TEXT NOT NULL,
    interpreted_claim TEXT NOT NULL,
    actual_outcome_summary TEXT,
    delivery_status TEXT,
    linked_fact_id TEXT REFERENCES financial_facts(fact_id),
    extraction_method TEXT NOT NULL,
    confidence TEXT NOT NULL,
    document_id TEXT NOT NULL REFERENCES financial_documents(document_id),
    page_number INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS persons (
    person_id TEXT PRIMARY KEY,
    canonical_name TEXT NOT NULL,
    normalized_name TEXT NOT NULL,
    person_kind TEXT NOT NULL,
    is_synthetic INTEGER NOT NULL,
    din TEXT,
    current_role TEXT,
    current_organization TEXT,
    alma_mater TEXT,
    sector_tags TEXT,
    bio_summary TEXT,
    source_id TEXT REFERENCES source_references(source_id)
);

CREATE TABLE IF NOT EXISTS employment_history (
    employment_id TEXT PRIMARY KEY,
    person_id TEXT NOT NULL REFERENCES persons(person_id),
    organization_name TEXT NOT NULL,
    normalized_org TEXT NOT NULL,
    mapped_company_id TEXT REFERENCES companies(company_id),
    org_relationship_to_portfolio TEXT,
    related_portfolio_company_id TEXT REFERENCES companies(company_id),
    role_title TEXT NOT NULL,
    start_year INTEGER,
    end_year INTEGER,
    source_type TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS contacts (
    contact_id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    person_id TEXT NOT NULL REFERENCES persons(person_id),
    relationship_degree INTEGER NOT NULL,
    bridge_contact_id TEXT REFERENCES contacts(contact_id),
    how_known TEXT NOT NULL,
    relationship_strength REAL NOT NULL,
    last_interaction_date TEXT,
    is_synthetic INTEGER NOT NULL DEFAULT 1,
    UNIQUE(owner_id, person_id)
);

CREATE TABLE IF NOT EXISTS relationships (
    relationship_id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    from_person_id TEXT NOT NULL REFERENCES persons(person_id),
    to_person_id TEXT NOT NULL REFERENCES persons(person_id),
    edge_type TEXT NOT NULL,
    shared_context TEXT NOT NULL,
    overlap_start_year INTEGER,
    overlap_end_year INTEGER,
    confidence_score REAL NOT NULL,
    match_status TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS entity_matches (
    match_id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    source_entity_label TEXT NOT NULL,
    candidate_person_id TEXT NOT NULL REFERENCES persons(person_id),
    name_similarity REAL NOT NULL,
    employer_match INTEGER NOT NULL,
    tenure_overlap INTEGER NOT NULL,
    identifier_match INTEGER NOT NULL,
    education_match INTEGER NOT NULL,
    composite_score REAL NOT NULL,
    resolution_decision TEXT NOT NULL,
    decision_reason TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_market_company_date ON market_observations(company_id, trading_date DESC);
CREATE INDEX IF NOT EXISTS idx_ann_company_date ON announcements(company_id, published_date DESC);
CREATE INDEX IF NOT EXISTS idx_facts_company_basis ON financial_facts(company_id, basis, period_end_date DESC);
CREATE INDEX IF NOT EXISTS idx_contacts_owner ON contacts(owner_id);
CREATE INDEX IF NOT EXISTS idx_rel_owner ON relationships(owner_id);
CREATE INDEX IF NOT EXISTS idx_emp_person ON employment_history(person_id);
"""

LIVE_CACHE_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS live_ticker_cache (
    ticker TEXT PRIMARY KEY,
    fetched_at TEXT NOT NULL,
    payload_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS live_rss_cache (
    fingerprint TEXT PRIMARY KEY,
    company_id TEXT,
    title TEXT NOT NULL,
    description TEXT,
    link TEXT NOT NULL,
    pub_date TEXT,
    fetched_at TEXT NOT NULL,
    payload_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS live_market_cache (
    ticker TEXT PRIMARY KEY,
    fetched_at TEXT NOT NULL,
    payload_json TEXT NOT NULL
);
"""


def init_schema(conn: sqlite3.Connection) -> None:
    """Create all canonical FINN tables and FTS5 index."""
    conn.executescript(SCHEMA_SQL)
    conn.commit()


def get_write_connection(db_path: Path | None = None) -> sqlite3.Connection:
    """Open a read-write SQLite connection for offline seeding or tests."""
    target = Path(db_path) if db_path else DEFAULT_DB_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = DELETE;")
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def get_read_connection(db_path: Path | None = None) -> sqlite3.Connection:
    """Open the snapshot SQLite database strictly read-only for serverless safety."""
    target = Path(db_path) if db_path else DEFAULT_DB_PATH
    if not target.exists():
        raise FileNotFoundError(f"FINN snapshot database not found at {target}")
    uri = target.resolve().as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


@contextmanager
def read_db(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    """Context manager yielding a read-only SQLite connection."""
    conn = get_read_connection(db_path)
    try:
        yield conn
    finally:
        conn.close()


def get_live_cache_connection(cache_path: Path | None = None) -> sqlite3.Connection:
    """Open ephemeral /tmp SQLite cache for live ad-hoc tickers and RSS refresh."""
    target = Path(cache_path) if cache_path else LIVE_CACHE_DB_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.executescript(LIVE_CACHE_SCHEMA_SQL)
    return conn


def get_latest_snapshot_timestamp(conn: sqlite3.Connection) -> str:
    """Return latest completed ingestion timestamp from snapshot metadata."""
    row = conn.execute(
        "SELECT COALESCE(MAX(completed_at), MAX(started_at)) AS ts FROM ingestion_runs WHERE status IN ('completed', 'partial_fallback')"
    ).fetchone()
    if row and row["ts"]:
        return str(row["ts"])
    row2 = conn.execute("SELECT MAX(ingested_at) AS ts FROM announcements").fetchone()
    if row2 and row2["ts"]:
        return str(row2["ts"])
    return "2026-12-17T02:15:00+05:30"
