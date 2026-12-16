export interface EodBar {
  trading_date: string;
  open_price?: number | null;
  high_price?: number | null;
  low_price?: number | null;
  close_price: number;
  volume: number;
  prev_close?: number | null;
  daily_return_pct?: number | null;
  avg_volume_20d?: number | null;
  volume_ratio_20d?: number | null;
  exchange: string;
}

export interface PortfolioHolding {
  company_id: string;
  nse_ticker: string;
  bse_scrip_code?: string | null;
  company_name: string;
  sector: string;
  market_cap_tier?: string | null;
  statement_template: 'corporate' | 'banking_nbfc' | string;
  is_portfolio: boolean;
  is_adhoc: boolean;
  weight_pct?: number | null;
  conviction_tier?: string | null;
  thesis_tag?: string | null;
  latest_eod?: EodBar | null;
  material_filing_count: number;
  has_anomaly?: boolean;
  anomaly_summary?: string | null;
}

export interface PortfolioResponse {
  owner_id: string;
  snapshot_at: string;
  market_as_of: string;
  market_data_note: string;
  portfolio_count: number;
  total_count: number;
  holdings: PortfolioHolding[];
}

export interface SourceRef {
  source_name: string;
  retrieval_method: string;
  original_url: string;
  retrieved_at: string;
  known_limitations?: string | null;
}

export interface ExtractedEvent {
  event_id: string;
  event_type: string;
  person_name_raw?: string | null;
  person_din?: string | null;
  role_title?: string | null;
  effective_date?: string | null;
  deal_value_inr_cr?: number | null;
  extracted_bio_snippet?: string | null;
  page_number?: number | null;
  extraction_method: string;
}

export interface PathNode {
  label: string;
  role?: string | null;
  edge_label?: string | null;
  is_synthetic: boolean;
}

export interface NetworkMatch {
  person_id: string;
  canonical_name: string;
  current_role?: string | null;
  current_organization?: string | null;
  alma_mater?: string | null;
  sector_tags?: string | null;
  relevant_experience: string;
  relationship_degree: number;
  how_known?: string | null;
  last_interaction_date?: string | null;
  overlap_reason: string;
  relationship_kind: string;
  match_status: string;
  confidence: number;
  path_nodes: PathNode[];
  is_synthetic: boolean;
}

export interface DigestAnnouncement {
  announcement_id: string;
  company_id: string;
  nse_ticker: string;
  company_name: string;
  sector: string;
  is_portfolio: boolean;
  exchange: string;
  published_date: string;
  published_time?: string | null;
  ingested_at: string;
  data_origin: string;
  raw_subject: string;
  event_category: string;
  priority: 'CRITICAL' | 'HIGH' | 'MEDIUM' | 'ROUTINE' | string;
  materiality_score: number;
  materiality_explanation: string;
  short_summary: string;
  is_routine: boolean;
  document_id?: string | null;
  source_ref: SourceRef;
  extracted_events: ExtractedEvent[];
  network_matches: NetworkMatch[];
}

export interface PushDigestResponse {
  reference_time: string;
  window: string;
  cutoff_date: string;
  window_counts: Record<string, number>;
  data_honesty_banner: string;
  priority_count: number;
  routine_count: number;
  priority_items: DigestAnnouncement[];
  routine_items: DigestAnnouncement[];
  live_rss_items: DigestAnnouncement[];
}

export interface MarketAnomaly {
  company_id: string;
  nse_ticker: string;
  company_name: string;
  sector: string;
  exchange: string;
  trading_date: string;
  close_price: number;
  prev_close?: number | null;
  daily_return_pct?: number | null;
  volume: number;
  avg_volume_20d?: number | null;
  volume_ratio_20d?: number | null;
  alert_types: string[];
  severity: 'CRITICAL' | 'HIGH' | string;
  explanation: string;
}

export interface PushAnomaliesResponse {
  snapshot_at: string;
  market_as_of: string;
  lookback_sessions: number;
  source_limitation: string;
  thresholds: {
    vol_threshold: number;
    price_threshold: number;
  };
  alert_count: number;
  alerts: MarketAnomaly[];
}

export interface RefreshResponse {
  refreshed_at: string;
  snapshot_at: string;
  rss_status: string;
  yahoo_status: string;
  used_cached_fallback: boolean;
  newly_cached_items: number;
  refreshed_tickers: number;
  status_message: string;
}

export interface QuarterlyPoint {
  period_label: string;
  period_end_date: string;
  duration_months: number;
  basis: string;
  unit: string;
  fact_ids: Record<string, string>;
  confidences: Record<string, string>;
  revenue?: number;
  ebitda?: number;
  ebitda_margin_pct?: number;
  pbt?: number;
  pat?: number;
  nii?: number;
  total_income?: number;
  ppop?: number;
  revenue_qoq_pct?: number;
  ebitda_qoq_pct?: number;
  pbt_qoq_pct?: number;
  pat_qoq_pct?: number;
  nii_qoq_pct?: number;
  total_income_qoq_pct?: number;
  ppop_qoq_pct?: number;
  revenue_yoy_pct?: number;
  ebitda_yoy_pct?: number;
  pbt_yoy_pct?: number;
  pat_yoy_pct?: number;
  nii_yoy_pct?: number;
  total_income_yoy_pct?: number;
  ppop_yoy_pct?: number;
}

export interface CashQuality {
  period_label: string;
  basis: string;
  ocf?: number | null;
  ocf_unit?: string | null;
  ocf_fact_id?: string | null;
  cash_conversion_pct?: number | null;
  cash_conversion_fact_id?: string | null;
  formula?: string | null;
  interpretation: string;
}

export interface CommentaryItem {
  commentary_id: string;
  company_id: string;
  source_period: string;
  target_period?: string | null;
  commentary_type: 'explicit_guidance' | 'general_commentary' | string;
  topic: string;
  speaker_name?: string | null;
  speaker_role?: string | null;
  verbatim_quote: string;
  interpreted_claim: string;
  actual_outcome_summary?: string | null;
  delivery_status?: string | null;
  linked_fact_id?: string | null;
  extraction_method: string;
  confidence: string;
  document_id: string;
  page_number: number;
  document_title: string;
  original_pdf_url: string;
}

export interface DocumentItem {
  document_id: string;
  doc_type: string;
  title: string;
  fiscal_year?: string | null;
  fiscal_quarter?: string | null;
  filing_date?: string | null;
  page_count?: number | null;
  parse_status: string;
  original_url: string;
  source_name: string;
  retrieved_at: string;
}

export interface PullCompanyResponse {
  company: {
    company_id: string;
    nse_ticker: string;
    bse_scrip_code?: string | null;
    company_name: string;
    sector: string;
    industry?: string | null;
    market_cap_tier?: string | null;
    statement_template: string;
    is_portfolio: boolean;
    is_preindexed_adhoc: boolean;
    business_summary?: string | null;
  };
  coverage_tier: 'deep_verified' | 'primary_headline' | 'live_auto_extracted' | 'documents_indexed' | string;
  snapshot_at: string;
  selected_basis: 'Consolidated' | 'Standalone' | string;
  available_bases: string[];
  latest_market?: EodBar | null;
  ebitda_rule?: { status: string; reason: string } | null;
  snapshot_metrics?: QuarterlyPoint | null;
  quarterly_series: QuarterlyPoint[];
  cash_quality?: CashQuality | null;
  narrative_vs_numbers: CommentaryItem[];
  documents: DocumentItem[];
  network_context: NetworkMatch[];
  missing_data_notes: string[];
}

export interface EvidenceResponse {
  kind: 'fact' | 'commentary';
  item_id: string;
  company_id: string;
  metric_or_topic: string;
  period: string;
  basis: string;
  value?: number | null;
  raw_value_text?: string | null;
  unit?: string | null;
  is_reported: boolean;
  record_layer: string;
  calculation_formula?: string | null;
  confidence: string;
  page_number: number;
  snippet: string;
  document_title: string;
  original_pdf_url: string;
  source_ref: {
    source_name: string;
    retrieval_method: string;
    retrieved_at: string;
    known_limitations?: string | null;
  };
}

export interface PullSearchResponse {
  query: string;
  indexed_matches: Array<{
    company_id: string;
    nse_ticker: string;
    company_name: string;
    sector: string;
    market_cap_tier?: string | null;
    is_portfolio: number;
  }>;
  adhoc_nse_candidate?: {
    ticker: string;
    can_live_lookup: boolean;
    note: string;
  } | null;
}

export interface CollisionAudit {
  match_id: string;
  source_entity_label: string;
  candidate_person_id: string;
  canonical_name: string;
  current_role?: string | null;
  current_organization?: string | null;
  name_similarity: number;
  employer_match: number;
  tenure_overlap: number;
  identifier_match: number;
  education_match: number;
  composite_score: number;
  resolution_decision: 'exact' | 'probable' | 'ambiguous' | 'rejected' | string;
  decision_reason: string;
}

export interface NetworkOverviewResponse {
  owner_id: string;
  synthetic_disclaimer: string;
  total_contacts: number;
  sector_clusters: Array<{
    theme: string;
    contact_count: number;
    contacts: Array<{
      person_id: string;
      canonical_name: string;
      current_role?: string | null;
      current_organization?: string | null;
      degree: number;
      strength: number;
    }>;
  }>;
  warm_reconnects: Array<{
    person_id: string;
    canonical_name: string;
    current_role?: string | null;
    current_organization?: string | null;
    last_interaction_date: string;
    trigger_company: string;
    trigger_date: string;
    trigger_headline: string;
    reconnect_reason: string;
    is_synthetic: boolean;
  }>;
  resolution_audit_samples: CollisionAudit[];
}

export interface NetworkQueryResponse {
  owner_id: string;
  synthetic_disclaimer: string;
  mode: string;
  target: string;
  match_count: number;
  matches: NetworkMatch[];
  rejected_collisions: CollisionAudit[];
  empty_reason?: string | null;
}
