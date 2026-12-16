'use client';

import React, { useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import {
  AlertTriangle,
  ArrowRight,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  Filter,
  Network,
  Plus,
  SlidersHorizontal,
  UserCheck,
  X,
} from 'lucide-react';
import { getPortfolio, getPushAnomalies, getPushDigest } from '@/lib/api';
import { loadUserPrefs, removeExtraTicker, saveUserPrefs } from '@/lib/storage';
import type {
  DigestAnnouncement,
  PortfolioResponse,
  PushAnomaliesResponse,
  PushDigestResponse,
} from '@/lib/types';
import { AddTickerModal } from './AddTickerModal';
import { AppShell } from './AppShell';

const CATEGORY_OPTIONS = [
  { value: 'all', label: 'All Events' },
  { value: 'kmp_appointment_resignation', label: 'KMP / Board' },
  { value: 'management_change', label: 'Management' },
  { value: 'mna_acquisitions', label: 'M&A' },
  { value: 'financial_results', label: 'Results' },
  { value: 'fundraising', label: 'Fundraising / Split' },
  { value: 'major_capex', label: 'Capex & Orders' },
  { value: 'litigation_regulatory', label: 'Litigation / Reg' },
  { value: 'board_meeting', label: 'Board Meets' },
];

const PRIORITY_STYLES: Record<string, string> = {
  CRITICAL: 'bg-red-50 text-crimsonAlert border-red-200',
  HIGH: 'bg-amber-50 text-amberWarn border-amber-200',
  MEDIUM: 'bg-slate-100 text-navy border-slate-200',
  ROUTINE: 'bg-slate-50 text-slateMuted border-hairline',
};

function formatCategory(cat: string): string {
  return cat
    .replace(/_/g, ' ')
    .replace(/\b\w/g, (m) => m.toUpperCase())
    .replace('Kmp', 'KMP')
    .replace('Mna', 'M&A');
}

export function PushView() {
  const [windowKey, setWindowKey] = useState<string>('24h');
  const [category, setCategory] = useState<string>('all');
  const [routineExpanded, setRoutineExpanded] = useState<boolean>(false);
  const [thresholdsOpen, setThresholdsOpen] = useState<boolean>(false);
  const [addModalOpen, setAddModalOpen] = useState<boolean>(false);

  const [extraTickers, setExtraTickers] = useState<string[]>([]);
  const [volThreshold, setVolThreshold] = useState<number>(2.0);
  const [priceThreshold, setPriceThreshold] = useState<number>(3.0);
  const [prefsLoaded, setPrefsLoaded] = useState<boolean>(false);

  const [portfolio, setPortfolio] = useState<PortfolioResponse | null>(null);
  const [digest, setDigest] = useState<PushDigestResponse | null>(null);
  const [anomalies, setAnomalies] = useState<PushAnomaliesResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const [expandedNetworkIds, setExpandedNetworkIds] = useState<Record<string, boolean>>({});

  useEffect(() => {
    const prefs = loadUserPrefs();
    setExtraTickers(prefs.extraTickers);
    setVolThreshold(prefs.volThreshold);
    setPriceThreshold(prefs.priceThreshold);
    setPrefsLoaded(true);
  }, []);

  const fetchAll = useCallback(async () => {
    if (!prefsLoaded) return;
    setLoading(true);
    setError(null);
    try {
      const [pRes, dRes, aRes] = await Promise.all([
        getPortfolio(extraTickers, volThreshold, priceThreshold),
        getPushDigest(windowKey, category, routineExpanded, extraTickers),
        getPushAnomalies(volThreshold, priceThreshold, extraTickers),
      ]);
      setPortfolio(pRes);
      setDigest(dRes);
      setAnomalies(aRes);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load Push intelligence feed.');
    } finally {
      setLoading(false);
    }
  }, [prefsLoaded, extraTickers, volThreshold, priceThreshold, windowKey, category, routineExpanded]);

  useEffect(() => {
    fetchAll();
  }, [fetchAll]);

  function updateThresholds(nextVol: number, nextPrice: number) {
    setVolThreshold(nextVol);
    setPriceThreshold(nextPrice);
    saveUserPrefs({ extraTickers, volThreshold: nextVol, priceThreshold: nextPrice });
  }

  function handleRemoveAdhoc(tk: string) {
    const updated = removeExtraTicker(tk);
    setExtraTickers(updated.extraTickers);
  }

  function toggleCardNetwork(annId: string) {
    setExpandedNetworkIds((prev) => ({ ...prev, [annId]: !prev[annId] }));
  }

  return (
    <AppShell
      snapshotAt={portfolio?.snapshot_at || digest?.reference_time}
      marketAsOf={portfolio?.market_as_of || anomalies?.market_as_of}
      onRefreshed={fetchAll}
    >
      <div className="space-y-6">
        {/* Editorial Screen Header */}
        <section className="flex flex-col sm:flex-row sm:items-end justify-between gap-3 border-b border-hairline pb-4">
          <div>
            <div className="text-[11px] font-semibold uppercase tracking-[0.14em] text-navy">
              Proactive Daily Triage
            </div>
            <h1 className="font-serif text-2xl sm:text-3xl font-semibold tracking-tight text-ink mt-0.5">
              Push Intelligence Digest
            </h1>
            <p className="text-xs sm:text-sm text-slateMuted mt-1">
              Material SEBI Regulation 30 disclosures and EOD price/volume anomalies across your{' '}
              {portfolio?.portfolio_count ?? 18}-stock Indian equity portfolio.
            </p>
          </div>
          <button
            type="button"
            onClick={() => setAddModalOpen(true)}
            className="self-start sm:self-auto inline-flex items-center gap-1.5 rounded-lg bg-navy px-3.5 py-2 text-xs font-semibold text-white hover:bg-navy/90 transition-colors shrink-0"
          >
            <Plus className="h-3.5 w-3.5" />
            <span>Add NSE Ticker</span>
          </button>
        </section>

        {/* Horizontal Portfolio Strip */}
        <section aria-label="Portfolio Watchlist Strip" className="space-y-2">
          <div className="flex items-center justify-between text-xs">
            <span className="font-semibold text-ink">
              Coverage Strip ({portfolio?.total_count ?? '…'} tickers)
            </span>
            <span className="text-[11px] text-slateMuted font-mono">
              EOD as of {portfolio?.market_as_of || '2026-12-15'} · Tap any stock for Pull
            </span>
          </div>

          <div className="flex gap-2.5 overflow-x-auto no-scrollbar pb-1">
            {(portfolio?.holdings || []).map((h) => {
              const ret = h.latest_eod?.daily_return_pct;
              const isPos = (ret ?? 0) >= 0;
              return (
                <div
                  key={h.company_id}
                  className={`shrink-0 w-36 rounded-lg border bg-white p-2.5 transition-colors hover:border-navy ${
                    h.has_anomaly ? 'border-amber-300 bg-amber-50/30' : 'border-hairline'
                  }`}
                >
                  <div className="flex items-center justify-between gap-1">
                    <Link
                      href={`/pull/${h.nse_ticker}`}
                      className="font-mono text-xs font-bold text-navy hover:underline truncate"
                    >
                      {h.nse_ticker}
                    </Link>
                    <div className="flex items-center gap-1">
                      {h.has_anomaly && (
                        <span
                          title={h.anomaly_summary || 'EOD anomaly'}
                          className="h-2 w-2 rounded-full bg-amberWarn"
                        />
                      )}
                      {h.is_adhoc && (
                        <button
                          type="button"
                          onClick={() => handleRemoveAdhoc(h.nse_ticker)}
                          aria-label={`Remove ${h.nse_ticker} from watchlist`}
                          className="text-slateMuted hover:text-crimsonAlert"
                        >
                          <X className="h-3 w-3" />
                        </button>
                      )}
                    </div>
                  </div>
                  <Link href={`/pull/${h.nse_ticker}`} className="block mt-1">
                    <div className="font-mono text-xs font-semibold tabular-nums text-ink">
                      {h.latest_eod ? `₹${h.latest_eod.close_price.toLocaleString('en-IN')}` : 'Pending'}
                    </div>
                    <div className="flex items-center justify-between text-[11px] font-mono tabular-nums mt-0.5">
                      <span
                        className={
                          ret == null
                            ? 'text-slateMuted'
                            : isPos
                              ? 'text-emeraldVerified'
                              : 'text-crimsonAlert'
                        }
                      >
                        {ret != null ? `${isPos ? '+' : ''}${ret.toFixed(2)}%` : '—'}
                      </span>
                      <span className="text-slateMuted">
                        {h.latest_eod?.volume_ratio_20d != null
                          ? `${h.latest_eod.volume_ratio_20d.toFixed(1)}×v`
                          : ''}
                      </span>
                    </div>
                  </Link>
                </div>
              );
            })}
          </div>
        </section>

        {/* Window & Threshold Controls */}
        <section className="rounded-xl border border-hairline bg-white p-3.5 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            {/* Window Tabs */}
            <div className="inline-flex rounded-lg border border-hairline bg-paper p-0.5" role="tablist">
              {(['24h', '48h', '7d', '30d'] as const).map((w) => {
                const cnt = digest?.window_counts?.[w];
                const active = windowKey === w;
                return (
                  <button
                    key={w}
                    type="button"
                    role="tab"
                    aria-selected={active}
                    onClick={() => setWindowKey(w)}
                    className={`px-3 py-1.5 rounded-md text-xs font-medium transition-colors flex items-center gap-1.5 ${
                      active
                        ? 'bg-navy text-white shadow-sm'
                        : 'text-slateMuted hover:text-ink'
                    }`}
                  >
                    <span className="uppercase">{w}</span>
                    {typeof cnt === 'number' && (
                      <span
                        className={`font-mono text-[10px] px-1.5 py-0.2 rounded-full ${
                          active ? 'bg-white/20 text-white' : 'bg-slate-200 text-ink'
                        }`}
                      >
                        {cnt}
                      </span>
                    )}
                  </button>
                );
              })}
            </div>

            <div className="flex items-center gap-2">
              <div className="flex items-center gap-1.5 rounded-lg border border-hairline bg-paper px-2.5 py-1.5">
                <Filter className="h-3.5 w-3.5 text-slateMuted" />
                <select
                  aria-label="Filter filing category"
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                  className="bg-transparent text-xs font-medium text-ink outline-none"
                >
                  {CATEGORY_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </select>
              </div>

              <button
                type="button"
                onClick={() => setThresholdsOpen((v) => !v)}
                aria-expanded={thresholdsOpen}
                className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors ${
                  thresholdsOpen
                    ? 'border-navy bg-navy text-white'
                    : 'border-hairline bg-paper text-ink hover:border-navy'
                }`}
              >
                <SlidersHorizontal className="h-3.5 w-3.5" />
                <span>
                  Alerts ({volThreshold.toFixed(1)}× / ±{priceThreshold.toFixed(1)}%)
                </span>
              </button>
            </div>
          </div>

          {/* Configurable Threshold Sliders */}
          {thresholdsOpen && (
            <div className="border-t border-hairline pt-3 grid grid-cols-1 sm:grid-cols-2 gap-4 bg-slate-50/70 rounded-lg p-3">
              <div>
                <div className="flex items-center justify-between text-xs mb-1">
                  <label htmlFor="vol-slider" className="font-medium text-ink">
                    Unusual Volume Threshold (vs 20D avg)
                  </label>
                  <span className="font-mono font-bold text-navy">{volThreshold.toFixed(1)}×</span>
                </div>
                <input
                  id="vol-slider"
                  type="range"
                  min={1.2}
                  max={4.0}
                  step={0.1}
                  value={volThreshold}
                  onChange={(e) => updateThresholds(parseFloat(e.target.value), priceThreshold)}
                  className="w-full accent-navy cursor-pointer"
                />
              </div>

              <div>
                <div className="flex items-center justify-between text-xs mb-1">
                  <label htmlFor="price-slider" className="font-medium text-ink">
                    Daily Price Move Threshold (±%)
                  </label>
                  <span className="font-mono font-bold text-navy">±{priceThreshold.toFixed(1)}%</span>
                </div>
                <input
                  id="price-slider"
                  type="range"
                  min={1.0}
                  max={8.0}
                  step={0.5}
                  value={priceThreshold}
                  onChange={(e) => updateThresholds(volThreshold, parseFloat(e.target.value))}
                  className="w-full accent-navy cursor-pointer"
                />
              </div>
            </div>
          )}

          {/* Data Honesty & Quick-Expand Banner */}
          {digest && (
            <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-slateMuted border-t border-hairline pt-2.5">
              <span>{digest.data_honesty_banner}</span>
              {windowKey === '24h' && (digest.window_counts['48h'] || 0) > digest.priority_count && (
                <button
                  type="button"
                  onClick={() => setWindowKey('48h')}
                  className="font-semibold text-navy hover:underline"
                >
                  Expand to 48h ({digest.window_counts['48h']} material, incl. HDFCBANK Dir. Change) →
                </button>
              )}
            </div>
          )}
        </section>

        {error && (
          <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-xs text-crimsonAlert">
            {error}
          </div>
        )}

        {/* EOD Market Anomaly Alerts */}
        <section aria-label="Market Anomaly Alerts" className="space-y-2.5">
          <div className="flex items-center justify-between">
            <h2 className="font-serif text-lg font-semibold text-ink flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 text-amberWarn" />
              <span>Triggered EOD Market Anomalies ({anomalies?.alert_count ?? 0})</span>
            </h2>
            <span className="text-[11px] text-slateMuted font-mono">
              Trailing 5 sessions · 20D baseline excl. day t
            </span>
          </div>

          {anomalies && anomalies.alerts.length === 0 ? (
            <div className="rounded-xl border border-hairline bg-white p-4 text-xs text-slateMuted">
              No portfolio holdings breached Vol ≥ {volThreshold.toFixed(1)}× or Price ±
              {priceThreshold.toFixed(1)}% in the trailing 5 sessions. Lower thresholds above to inspect milder moves.
            </div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              {(anomalies?.alerts || []).slice(0, 6).map((al) => {
                const isUp = (al.daily_return_pct ?? 0) >= 0;
                return (
                  <Link
                    key={`${al.company_id}_${al.trading_date}`}
                    href={`/pull/${al.nse_ticker}`}
                    className="block rounded-xl border border-amber-200 bg-white p-3.5 hover:border-navy transition-colors"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-sm font-bold text-ink">{al.nse_ticker}</span>
                        <span
                          className={`rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase ${
                            al.severity === 'CRITICAL'
                              ? 'bg-red-100 text-crimsonAlert'
                              : 'bg-amber-100 text-amberWarn'
                          }`}
                        >
                          {al.severity}
                        </span>
                      </div>
                      <span className="font-mono text-xs text-slateMuted">{al.trading_date}</span>
                    </div>

                    <div className="mt-2 flex items-baseline gap-4 font-mono tabular-nums">
                      <span className="text-sm font-semibold text-ink">
                        ₹{al.close_price.toLocaleString('en-IN')}
                      </span>
                      {al.daily_return_pct != null && (
                        <span
                          className={`text-xs font-bold ${
                            isUp ? 'text-emeraldVerified' : 'text-crimsonAlert'
                          }`}
                        >
                          {isUp ? '+' : ''}
                          {al.daily_return_pct.toFixed(2)}%
                        </span>
                      )}
                      {al.volume_ratio_20d != null && (
                        <span className="text-xs font-semibold text-amberWarn">
                          Vol {al.volume_ratio_20d.toFixed(2)}× 20D avg
                        </span>
                      )}
                    </div>

                    <p className="mt-1.5 text-[11px] text-slateMuted leading-snug">
                      {al.explanation}
                    </p>
                  </Link>
                );
              })}
            </div>
          )}
        </section>

        {/* Prioritized Corporate Announcements */}
        <section aria-label="Prioritized Filing Feed" className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="font-serif text-lg font-semibold text-ink">
              Prioritized Disclosures ({digest?.priority_count ?? 0})
            </h2>
            <span className="text-[11px] text-slateMuted">
              Routine filings collapsed below ({digest?.routine_count ?? 0})
            </span>
          </div>

          {loading && !digest && (
            <div className="space-y-3">
              {[1, 2, 3].map((k) => (
                <div key={k} className="h-36 rounded-xl border border-hairline bg-white animate-pulse" />
              ))}
            </div>
          )}

          {!loading && digest && digest.priority_items.length === 0 && (
            <div className="rounded-xl border border-hairline bg-white p-5 text-xs text-slateMuted space-y-2">
              <p>
                No material filings matched window <strong>{windowKey}</strong> and category{' '}
                <strong>{category}</strong>.
              </p>
              <button
                type="button"
                onClick={() => {
                  setWindowKey('7d');
                  setCategory('all');
                }}
                className="font-semibold text-navy hover:underline"
              >
                Show 7-day all material events →
              </button>
            </div>
          )}

          {(digest?.priority_items || []).map((item: DigestAnnouncement) => {
            const pStyle = PRIORITY_STYLES[item.priority] || PRIORITY_STYLES.MEDIUM;
            const netOpen = !!expandedNetworkIds[item.announcement_id];
            return (
              <article
                key={item.announcement_id}
                className="rounded-xl border border-hairline bg-white p-4 sm:p-5 space-y-3.5 shadow-sm"
              >
                {/* Top Metadata Row */}
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className={`rounded border px-2 py-0.5 text-[10px] font-bold ${pStyle}`}>
                      {item.priority}
                    </span>
                    <span className="font-mono text-sm font-bold text-navy">{item.nse_ticker}</span>
                    <span className="text-xs font-medium text-ink">{item.company_name}</span>
                    <span className="rounded bg-slate-100 px-2 py-0.5 text-[10px] font-medium text-slateMuted">
                      {formatCategory(item.event_category)}
                    </span>
                  </div>

                  <div className="flex items-center gap-2 text-[11px] font-mono text-slateMuted">
                    <span>
                      Pub: {item.published_date}
                      {item.published_time ? ` ${item.published_time}` : ' (Date-level)'}
                    </span>
                    <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px]">
                      {item.data_origin === 'live_rss_refresh' ? 'Live RSS' : 'Seeded Filing'}
                    </span>
                  </div>
                </div>

                {/* Subject & Primary Summary */}
                <div>
                  <h3 className="text-sm font-semibold text-ink">{item.raw_subject}</h3>
                  <p className="mt-1 text-xs sm:text-sm text-slateMuted leading-relaxed">
                    {item.short_summary}
                  </p>
                </div>

                {/* Materiality Explanation */}
                <div className="rounded-lg border border-slate-200 bg-paper px-3 py-2 text-xs text-ink">
                  <span className="font-semibold text-navy">Why it matters: </span>
                  {item.materiality_explanation}
                </div>

                {/* Extracted Leadership / Executive Background Enrichment */}
                {item.extracted_events.some((ev) => ev.person_name_raw) && (
                  <div className="rounded-lg border border-hairline bg-slate-50/70 p-3 space-y-2.5">
                    <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-navy">
                      <UserCheck className="h-3.5 w-3.5" />
                      <span>Leadership Disclosure (Primary Reg 30 Filing)</span>
                    </div>
                    <div className="space-y-2.5">
                      {item.extracted_events
                        .filter((ev) => ev.person_name_raw)
                        .map((ev) => (
                          <div key={ev.event_id} className="text-xs border-l-2 border-navy pl-2.5">
                            <div className="flex flex-wrap items-center gap-2 font-semibold text-ink">
                              <span>{ev.person_name_raw}</span>
                              {ev.person_din && (
                                <span className="font-mono text-[10px] text-slateMuted bg-white border border-hairline rounded px-1.5 py-0.2">
                                  DIN {ev.person_din}
                                </span>
                              )}
                              {ev.role_title && (
                                <span className="text-navy font-medium">· {ev.role_title}</span>
                              )}
                              {ev.effective_date && (
                                <span className="font-mono text-[10px] text-slateMuted">
                                  (w.e.f. {ev.effective_date})
                                </span>
                              )}
                            </div>
                            {ev.extracted_bio_snippet ? (
                              <p className="mt-1 text-[11px] text-slateMuted leading-relaxed">
                                {ev.extracted_bio_snippet.slice(0, 320)}
                                {ev.extracted_bio_snippet.length > 320 ? '…' : ''}
                                <span className="ml-1 font-mono text-[10px] text-navy">
                                  [Annexure p.{ev.page_number}]
                                </span>
                              </p>
                            ) : (
                              <p className="mt-1 text-[11px] italic text-slateMuted">
                                Biographical profile not disclosed in this exchange filing (honest primary record).
                              </p>
                            )}
                          </div>
                        ))}
                    </div>
                  </div>
                )}

                {/* Contextual Network Enrichment */}
                {item.network_matches && item.network_matches.length > 0 && (
                  <div className="rounded-lg border border-teal-200 bg-teal-50/40 p-3 space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-1.5 text-xs font-semibold text-emeraldVerified">
                        <Network className="h-3.5 w-3.5 shrink-0" />
                        <span>
                          {item.network_matches.length} Relevant Network Connection
                          {item.network_matches.length > 1 ? 's' : ''}
                        </span>
                        <span className="rounded bg-white border border-teal-200 px-1.5 py-0.2 text-[9px] font-mono uppercase text-emeraldVerified">
                          Synthetic Demo
                        </span>
                      </div>
                      <button
                        type="button"
                        onClick={() => toggleCardNetwork(item.announcement_id)}
                        className="text-[11px] font-semibold text-navy hover:underline"
                      >
                        {netOpen ? 'Hide paths' : 'Inspect paths'}
                      </button>
                    </div>

                    <div className="space-y-1.5">
                      {(netOpen ? item.network_matches : item.network_matches.slice(0, 2)).map((m) => (
                        <div key={m.person_id} className="text-xs bg-white rounded border border-teal-100 p-2">
                          <div className="flex flex-wrap items-center justify-between gap-1">
                            <div className="font-semibold text-ink">
                              {m.canonical_name}{' '}
                              <span className="font-normal text-slateMuted">
                                — {m.current_role} ({m.current_organization})
                              </span>
                            </div>
                            <span className="font-mono text-[10px] rounded bg-slate-100 px-1.5 py-0.5 text-navy">
                              {m.relationship_degree === 1 ? '1st-Degree' : '2nd-Degree'} ·{' '}
                              {m.match_status}
                            </span>
                          </div>
                          <p className="mt-0.5 text-[11px] text-slateMuted">{m.overlap_reason}</p>
                          {netOpen && m.path_nodes.length > 0 && (
                            <div className="mt-1.5 flex flex-wrap items-center gap-1 text-[10px] font-mono text-navy">
                              {m.path_nodes.map((node, i) => (
                                <React.Fragment key={`${node.label}_${i}`}>
                                  <span className="rounded bg-slate-100 px-1.5 py-0.5">
                                    {node.label}
                                  </span>
                                  {i < m.path_nodes.length - 1 && <span>→</span>}
                                </React.Fragment>
                              ))}
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Action Footer */}
                <div className="flex flex-wrap items-center justify-between gap-2 pt-1 border-t border-hairline text-xs">
                  <div className="flex items-center gap-3">
                    <a
                      href={item.source_ref.original_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 font-medium text-navy hover:underline"
                    >
                      <span>Primary {item.exchange} PDF</span>
                      <ExternalLink className="h-3 w-3" />
                    </a>
                    <span className="text-[11px] font-mono text-slateMuted hidden sm:inline">
                      Ingested {item.ingested_at.slice(0, 10)}
                    </span>
                  </div>

                  <div className="flex items-center gap-3">
                    {item.network_matches?.length > 0 && (
                      <Link
                        href={`/network?mode=company&target=${encodeURIComponent(item.nse_ticker)}`}
                        className="text-xs font-medium text-emeraldVerified hover:underline"
                      >
                        Open in Network
                      </Link>
                    )}
                    <Link
                      href={`/pull/${item.nse_ticker}`}
                      className="inline-flex items-center gap-1 rounded-lg border border-navy px-3 py-1.5 text-xs font-semibold text-navy hover:bg-navy hover:text-white transition-colors"
                    >
                      <span>Research {item.nse_ticker}</span>
                      <ArrowRight className="h-3.5 w-3.5" />
                    </Link>
                  </div>
                </div>
              </article>
            );
          })}
        </section>

        {/* Collapsed Routine Filings Accordion */}
        {digest && digest.routine_count > 0 && (
          <section className="rounded-xl border border-hairline bg-white overflow-hidden">
            <button
              type="button"
              onClick={() => setRoutineExpanded((v) => !v)}
              aria-expanded={routineExpanded}
              className="w-full px-4 py-3 flex items-center justify-between text-xs font-medium text-slateMuted hover:bg-slate-50 transition-colors"
            >
              <span>
                {digest.routine_count} routine administrative / compliance filings collapsed (newspaper ads, trading windows, PR)
              </span>
              {routineExpanded ? (
                <ChevronUp className="h-4 w-4 text-ink" />
              ) : (
                <ChevronDown className="h-4 w-4 text-ink" />
              )}
            </button>

            {routineExpanded && (
              <div className="border-t border-hairline divide-y divide-hairline">
                {digest.routine_items.map((r) => (
                  <div
                    key={r.announcement_id}
                    className="px-4 py-2.5 flex flex-wrap items-center justify-between gap-2 text-xs"
                  >
                    <div className="min-w-0 flex-1">
                      <span className="font-mono font-semibold text-ink mr-2">{r.nse_ticker}</span>
                      <span className="text-slateMuted">{r.raw_subject}</span>
                      <span className="ml-2 font-mono text-[10px] text-slate-400">
                        ({r.published_date})
                      </span>
                    </div>
                    <a
                      href={r.source_ref.original_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 text-[11px] font-medium text-navy hover:underline shrink-0"
                    >
                      <span>PDF</span>
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  </div>
                ))}
              </div>
            )}
          </section>
        )}
      </div>

      <AddTickerModal
        open={addModalOpen}
        onClose={() => setAddModalOpen(false)}
        onAdded={() => {
          const prefs = loadUserPrefs();
          setExtraTickers(prefs.extraTickers);
        }}
      />
    </AppShell>
  );
}
