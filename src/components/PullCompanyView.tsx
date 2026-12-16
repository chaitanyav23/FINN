'use client';

import React, { useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import {
  AlertCircle,
  CheckCircle2,
  ExternalLink,
  FileSearch,
  FileText,
  Network,
  Search,
  ShieldAlert,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { getPullCompany, getPullEvidence, searchPullCompanies } from '@/lib/api';
import type { EvidenceResponse, PullCompanyResponse, PullSearchResponse } from '@/lib/types';
import { AppShell } from './AppShell';
import { EvidenceDrawer } from './EvidenceDrawer';

interface PullCompanyViewProps {
  ticker: string;
}

const COVERAGE_BADGE: Record<string, { label: string; style: string }> = {
  deep_verified: {
    label: 'Deep Verified Primary',
    style: 'bg-emerald-50 text-emeraldVerified border-emerald-200',
  },
  primary_headline: {
    label: 'Verified Primary Headlines',
    style: 'bg-slate-100 text-navy border-slate-300',
  },
  live_auto_extracted: {
    label: 'Live Auto-Extracted (Verify PDF)',
    style: 'bg-amber-50 text-amberWarn border-amber-200',
  },
  documents_indexed: {
    label: 'Primary Docs Indexed',
    style: 'bg-slate-100 text-slateMuted border-hairline',
  },
};

function DeltaPill({ label, value }: { label: string; value?: number | null }) {
  if (value === undefined || value === null) return null;
  const pos = value >= 0;
  return (
    <span
      className={`inline-flex items-center rounded px-1.5 py-0.5 text-[10px] font-mono tabular-nums font-semibold ${
        pos ? 'bg-emerald-50 text-emeraldVerified' : 'bg-red-50 text-crimsonAlert'
      }`}
    >
      {label} {pos ? '+' : ''}
      {value.toFixed(1)}%
    </span>
  );
}

export function PullCompanyView({ ticker }: PullCompanyViewProps) {
  const router = useRouter();
  const [basis, setBasis] = useState<'Consolidated' | 'Standalone' | undefined>(undefined);
  const [data, setData] = useState<PullCompanyResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const [searchTerm, setSearchTerm] = useState<string>('');
  const [searchResults, setSearchResults] = useState<PullSearchResponse | null>(null);

  const [drawerOpen, setDrawerOpen] = useState<boolean>(false);
  const [drawerLoading, setDrawerLoading] = useState<boolean>(false);
  const [drawerError, setDrawerError] = useState<string | null>(null);
  const [evidence, setEvidence] = useState<EvidenceResponse | null>(null);

  const loadCompany = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await getPullCompany(ticker, basis);
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : `Unable to load primary research for ${ticker}.`);
    } finally {
      setLoading(false);
    }
  }, [ticker, basis]);

  useEffect(() => {
    loadCompany();
  }, [loadCompany]);

  useEffect(() => {
    if (!searchTerm.trim()) {
      setSearchResults(null);
      return;
    }
    let cancelled = false;
    const t = setTimeout(async () => {
      try {
        const res = await searchPullCompanies(searchTerm);
        if (!cancelled) setSearchResults(res);
      } catch {
        // ignore transient search error
      }
    }, 150);
    return () => {
      cancelled = true;
      clearTimeout(t);
    };
  }, [searchTerm]);

  async function openEvidence(itemId: string | undefined, kind: 'fact' | 'commentary') {
    if (!itemId || !data) return;
    setDrawerOpen(true);
    setDrawerLoading(true);
    setDrawerError(null);
    setEvidence(null);
    try {
      const res = await getPullEvidence(data.company.nse_ticker, itemId, kind);
      setEvidence(res);
    } catch (err) {
      setDrawerError(err instanceof Error ? err.message : 'Unable to load source citation.');
    } finally {
      setDrawerLoading(false);
    }
  }

  function handleSearchSubmit(e: React.FormEvent) {
    e.preventDefault();
    const cleaned = searchTerm.trim().toUpperCase().replace(/\.(NS|BO)$/i, '');
    if (cleaned) {
      setSearchTerm('');
      setSearchResults(null);
      setBasis(undefined);
      router.push(`/pull/${encodeURIComponent(cleaned)}`);
    }
  }

  const badge = data
    ? COVERAGE_BADGE[data.coverage_tier] || COVERAGE_BADGE.documents_indexed
    : COVERAGE_BADGE.documents_indexed;
  const isBank = data?.company.statement_template === 'banking_nbfc';
  const snap = data?.snapshot_metrics;

  const metricCards = !data
    ? []
    : isBank
      ? [
          {
            key: 'nii',
            label: 'Net Interest Income',
            val: snap?.nii,
            qoq: snap?.nii_qoq_pct,
            yoy: snap?.nii_yoy_pct,
            fid: snap?.fact_ids?.nii,
          },
          {
            key: 'total_income',
            label: 'Net Revenue / Income',
            val: snap?.total_income,
            qoq: snap?.total_income_qoq_pct,
            yoy: snap?.total_income_yoy_pct,
            fid: snap?.fact_ids?.total_income,
          },
          {
            key: 'ppop',
            label: 'Operating Profit (PPOP)',
            val: snap?.ppop,
            qoq: snap?.ppop_qoq_pct,
            yoy: snap?.ppop_yoy_pct,
            fid: snap?.fact_ids?.ppop,
          },
          {
            key: 'pbt',
            label: 'Profit Before Tax',
            val: snap?.pbt,
            qoq: snap?.pbt_qoq_pct,
            yoy: snap?.pbt_yoy_pct,
            fid: snap?.fact_ids?.pbt,
          },
          {
            key: 'pat',
            label: 'Profit After Tax',
            val: snap?.pat,
            qoq: snap?.pat_qoq_pct,
            yoy: snap?.pat_yoy_pct,
            fid: snap?.fact_ids?.pat,
          },
        ]
      : [
          {
            key: 'revenue',
            label: 'Revenue from Ops',
            val: snap?.revenue,
            qoq: snap?.revenue_qoq_pct,
            yoy: snap?.revenue_yoy_pct,
            fid: snap?.fact_ids?.revenue,
          },
          {
            key: 'ebitda',
            label: 'EBITDA',
            val: snap?.ebitda,
            qoq: snap?.ebitda_qoq_pct,
            yoy: snap?.ebitda_yoy_pct,
            fid: snap?.fact_ids?.ebitda,
          },
          {
            key: 'pbt',
            label: 'Profit Before Tax',
            val: snap?.pbt,
            qoq: snap?.pbt_qoq_pct,
            yoy: snap?.pbt_yoy_pct,
            fid: snap?.fact_ids?.pbt,
          },
          {
            key: 'pat',
            label: 'Net Profit (PAT)',
            val: snap?.pat,
            qoq: snap?.pat_qoq_pct,
            yoy: snap?.pat_yoy_pct,
            fid: snap?.fact_ids?.pat,
          },
        ];

  const chartData = (data?.quarterly_series || []).map((q) => ({
    period: q.period_label,
    primary: isBank ? q.nii ?? q.total_income : q.revenue,
    secondary: isBank ? q.pat : q.ebitda,
    pat: q.pat,
  }));

  return (
    <AppShell snapshotAt={data?.snapshot_at} marketAsOf={data?.latest_market?.trading_date}>
      <div className="space-y-6">
        {/* Pull Search & Quick-Switch Bar */}
        <section className="rounded-xl border border-hairline bg-white p-3.5 space-y-2.5">
          <form onSubmit={handleSearchSubmit} className="flex gap-2">
            <div className="flex-1 flex items-center gap-2 rounded-lg border border-hairline bg-paper px-3 py-2 focus-within:border-navy">
              <Search className="h-4 w-4 text-slateMuted shrink-0" />
              <input
                type="text"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder="Research any NSE ticker (e.g. KAYNES, SUNPHARMA, HDFCBANK, CLEAN, WIPRO)…"
                className="flex-1 bg-transparent text-xs sm:text-sm outline-none placeholder:text-slate-400"
              />
            </div>
            <button
              type="submit"
              className="rounded-lg bg-navy px-4 py-2 text-xs font-semibold text-white hover:bg-navy/90 transition-colors shrink-0"
            >
              Research
            </button>
          </form>

          {searchResults && (
            <div className="border border-hairline rounded-lg divide-y divide-hairline bg-white max-h-56 overflow-y-auto">
              {searchResults.adhoc_nse_candidate && (
                <button
                  type="button"
                  onClick={() => {
                    const tk = searchResults.adhoc_nse_candidate!.ticker;
                    setSearchTerm('');
                    setSearchResults(null);
                    setBasis(undefined);
                    router.push(`/pull/${tk}`);
                  }}
                  className="w-full text-left px-3 py-2 text-xs bg-slate-50 hover:bg-slate-100 font-mono font-semibold text-navy"
                >
                  Run Generalized Live Lookup for {searchResults.adhoc_nse_candidate.ticker}.NS →
                </button>
              )}
              {searchResults.indexed_matches.slice(0, 6).map((m) => (
                <button
                  key={m.company_id}
                  type="button"
                  onClick={() => {
                    setSearchTerm('');
                    setSearchResults(null);
                    setBasis(undefined);
                    router.push(`/pull/${m.nse_ticker}`);
                  }}
                  className="w-full text-left px-3 py-2 text-xs hover:bg-slate-50 flex items-center justify-between"
                >
                  <span>
                    <strong className="font-mono text-navy mr-2">{m.nse_ticker}</strong>
                    {m.company_name}
                  </span>
                  <span className="text-[11px] text-slateMuted">{m.sector}</span>
                </button>
              ))}
            </div>
          )}

          <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
            <span className="text-slateMuted mr-1">Quick Research:</span>
            {['KAYNES', 'SUNPHARMA', 'HDFCBANK', 'CLEAN', 'ITC', 'CDSL', 'HCLTECH', 'WIPRO'].map(
              (tk) => (
                <Link
                  key={tk}
                  href={`/pull/${tk}`}
                  onClick={() => setBasis(undefined)}
                  className={`rounded border px-2 py-0.5 font-mono transition-colors ${
                    ticker.toUpperCase() === tk
                      ? 'border-navy bg-navy text-white font-semibold'
                      : 'border-hairline bg-paper text-ink hover:border-navy'
                  }`}
                >
                  {tk}
                </Link>
              ),
            )}
          </div>
        </section>

        {loading && (
          <div className="space-y-4">
            <div className="h-28 rounded-xl border border-hairline bg-white animate-pulse" />
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              {[1, 2, 3, 4].map((k) => (
                <div key={k} className="h-24 rounded-xl border border-hairline bg-white animate-pulse" />
              ))}
            </div>
          </div>
        )}

        {!loading && error && (
          <div className="rounded-xl border border-red-200 bg-red-50 p-5 space-y-2">
            <div className="flex items-center gap-2 text-sm font-semibold text-crimsonAlert">
              <AlertCircle className="h-4 w-4" />
              <span>Primary Research Unavailable for {ticker}</span>
            </div>
            <p className="text-xs text-ink">{error}</p>
          </div>
        )}

        {!loading && data && (
          <>
            {/* Company Identity & Basis Header */}
            <section className="rounded-xl border border-hairline bg-white p-4 sm:p-5 space-y-4">
              <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-sm font-bold text-navy bg-slate-100 px-2 py-0.5 rounded">
                      NSE: {data.company.nse_ticker}
                    </span>
                    {data.company.bse_scrip_code && (
                      <span className="font-mono text-xs text-slateMuted">
                        BSE: {data.company.bse_scrip_code}
                      </span>
                    )}
                    <span className={`rounded border px-2 py-0.5 text-[10px] font-semibold ${badge.style}`}>
                      {badge.label}
                    </span>
                  </div>
                  <h1 className="font-serif text-2xl sm:text-3xl font-semibold text-ink mt-1.5">
                    {data.company.company_name}
                  </h1>
                  <p className="text-xs text-slateMuted mt-0.5">
                    {data.company.sector}
                    {data.company.industry ? ` · ${data.company.industry}` : ''}
                    {data.company.market_cap_tier ? ` · ${data.company.market_cap_tier} Cap` : ''}
                  </p>
                </div>

                {/* EOD Market Quote + Basis Toggle */}
                <div className="flex flex-col sm:items-end gap-2">
                  {data.latest_market && (
                    <div className="font-mono tabular-nums text-left sm:text-right">
                      <div className="text-lg font-bold text-ink">
                        ₹{data.latest_market.close_price.toLocaleString('en-IN')}
                        {data.latest_market.daily_return_pct != null && (
                          <span
                            className={`ml-2 text-xs font-semibold ${
                              data.latest_market.daily_return_pct >= 0
                                ? 'text-emeraldVerified'
                                : 'text-crimsonAlert'
                            }`}
                          >
                            {data.latest_market.daily_return_pct >= 0 ? '+' : ''}
                            {data.latest_market.daily_return_pct.toFixed(2)}%
                          </span>
                        )}
                      </div>
                      <div className="text-[11px] text-slateMuted">
                        EOD {data.latest_market.trading_date}
                        {data.latest_market.volume_ratio_20d != null
                          ? ` · Vol ${data.latest_market.volume_ratio_20d.toFixed(2)}× 20D avg`
                          : ''}
                      </div>
                    </div>
                  )}

                  {/* Strict Consolidated / Standalone Toggle */}
                  <div
                    className="inline-flex rounded-lg border border-hairline bg-paper p-0.5"
                    role="group"
                    aria-label="Statement Basis Toggle"
                  >
                    {(['Consolidated', 'Standalone'] as const).map((b) => {
                      const active = data.selected_basis === b;
                      return (
                        <button
                          key={b}
                          type="button"
                          onClick={() => setBasis(b)}
                          className={`px-3 py-1 rounded-md text-xs font-semibold transition-colors ${
                            active ? 'bg-navy text-white' : 'text-slateMuted hover:text-ink'
                          }`}
                        >
                          {b}
                        </button>
                      );
                    })}
                  </div>
                </div>
              </div>

              {data.company.business_summary && (
                <div className="border-t border-hairline pt-3 text-xs sm:text-sm text-ink leading-relaxed">
                  <span className="text-[10px] font-semibold uppercase tracking-wider text-navy mr-2">
                    Business Snapshot:
                  </span>
                  {data.company.business_summary}
                </div>
              )}
            </section>

            {/* Primary Discipline Notice / Missing Data Notes */}
            {data.missing_data_notes.length > 0 && (
              <div className="rounded-xl border border-amber-200 bg-amber-50/60 p-3.5 space-y-1 text-xs text-amberWarn">
                <div className="font-semibold flex items-center gap-1.5">
                  <ShieldAlert className="h-4 w-4 shrink-0" />
                  <span>Primary-Source Transparency Notice</span>
                </div>
                {data.missing_data_notes.map((n, i) => (
                  <p key={i} className="text-ink/90 leading-snug">
                    • {n}
                  </p>
                ))}
              </div>
            )}

            {/* Financial Snapshot Cards */}
            <section aria-label="Financial Snapshot" className="space-y-2.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="font-serif text-lg font-semibold text-ink">
                  Financial Snapshot ({data.selected_basis}
                  {snap ? ` · ${snap.period_label} · ${snap.unit}` : ''})
                </h2>
                <span className="text-[11px] text-slateMuted">
                  Tap any metric card to inspect page-level primary PDF proof
                </span>
              </div>

              {data.ebitda_rule && (
                <div className="rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2 text-xs text-slateMuted">
                  <strong className="text-ink">EBITDA: Not Applicable</strong> — {data.ebitda_rule.reason}
                </div>
              )}

              {snap ? (
                <div className={`grid grid-cols-2 ${isBank ? 'sm:grid-cols-5' : 'sm:grid-cols-4'} gap-3`}>
                  {metricCards.map((mc) => (
                    <button
                      key={mc.key}
                      type="button"
                      disabled={!mc.fid}
                      onClick={() => openEvidence(mc.fid, 'fact')}
                      className="text-left rounded-xl border border-hairline bg-white p-3.5 hover:border-navy transition-colors disabled:opacity-60 group"
                    >
                      <div className="text-[11px] font-medium text-slateMuted">{mc.label}</div>
                      <div className="mt-1 font-mono text-lg font-bold tabular-nums text-ink">
                        {mc.val !== undefined && mc.val !== null
                          ? mc.val.toLocaleString('en-IN')
                          : 'Unavailable'}
                      </div>
                      <div className="mt-1 flex flex-wrap gap-1">
                        <DeltaPill label="QoQ" value={mc.qoq} />
                        <DeltaPill label="YoY" value={mc.yoy} />
                      </div>
                      {mc.fid && (
                        <div className="mt-2 inline-flex items-center gap-1 text-[10px] font-semibold text-navy group-hover:underline">
                          <FileSearch className="h-3 w-3" />
                          <span>Inspect proof</span>
                        </div>
                      )}
                    </button>
                  ))}
                </div>
              ) : (
                <div className="rounded-xl border border-hairline bg-white p-5 text-xs text-slateMuted">
                  No structured {data.selected_basis} quarterly figures parsed for this ticker. See linked primary documents below.
                </div>
              )}
            </section>

            {/* Quarterly Trajectory Chart + Cash Quality Grid */}
            {(chartData.length >= 2 || data.cash_quality) && (
              <section className="grid grid-cols-1 lg:grid-cols-3 gap-4">
                {chartData.length >= 2 && (
                  <div className="lg:col-span-2 rounded-xl border border-hairline bg-white p-4">
                    <div className="flex items-center justify-between mb-3">
                      <div>
                        <h3 className="font-serif text-base font-semibold text-ink">
                          Quarterly Trajectory ({data.selected_basis})
                        </h3>
                        <p className="text-[11px] text-slateMuted font-mono">
                          Unit: {snap?.unit} · Primary reported &amp; restated quarters only
                        </p>
                      </div>
                    </div>
                    <div className="h-60 w-full">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={chartData} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                          <XAxis dataKey="period" tick={{ fontSize: 11, fill: '#475569' }} />
                          <YAxis tick={{ fontSize: 11, fill: '#475569' }} width={58} />
                          <Tooltip
                            contentStyle={{
                              backgroundColor: '#FFFFFF',
                              borderColor: '#E2E8F0',
                              fontSize: '12px',
                            }}
                          />
                          <Legend wrapperStyle={{ fontSize: '11px' }} />
                          <Bar
                            dataKey="primary"
                            name={isBank ? 'Net Interest Income' : 'Revenue'}
                            fill="#1E3A5F"
                            radius={[4, 4, 0, 0]}
                          />
                          <Bar
                            dataKey="secondary"
                            name={isBank ? 'PAT' : 'EBITDA'}
                            fill="#0F766E"
                            radius={[4, 4, 0, 0]}
                          />
                          {!isBank && (
                            <Bar dataKey="pat" name="PAT" fill="#64748B" radius={[4, 4, 0, 0]} />
                          )}
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </div>
                )}

                {data.cash_quality && (
                  <div
                    className={`rounded-xl border border-hairline bg-white p-4 flex flex-col justify-between ${
                      chartData.length < 2 ? 'lg:col-span-3' : ''
                    }`}
                  >
                    <div>
                      <span className="text-[10px] font-semibold uppercase tracking-wider text-navy">
                        Cash Quality ({data.cash_quality.period_label})
                      </span>
                      <h3 className="font-serif text-base font-semibold text-ink mt-0.5">
                        Cash Flow &amp; Conversion
                      </h3>

                      <div className="mt-3 space-y-2.5">
                        {data.cash_quality.ocf !== null &&
                          data.cash_quality.ocf !== undefined && (
                            <button
                              type="button"
                              onClick={() =>
                                openEvidence(data.cash_quality?.ocf_fact_id || undefined, 'fact')
                              }
                              className="w-full text-left rounded-lg border border-hairline bg-paper p-3 hover:border-navy"
                            >
                              <div className="text-[11px] text-slateMuted">
                                Operating Cash Flow (OCF)
                              </div>
                              <div
                                className={`font-mono text-lg font-bold tabular-nums ${
                                  data.cash_quality.ocf >= 0
                                    ? 'text-emeraldVerified'
                                    : 'text-crimsonAlert'
                                }`}
                              >
                                {data.cash_quality.ocf.toLocaleString('en-IN')}{' '}
                                {data.cash_quality.ocf_unit}
                              </div>
                              <span className="text-[10px] font-semibold text-navy">
                                Inspect statement proof →
                              </span>
                            </button>
                          )}

                        {data.cash_quality.cash_conversion_pct !== null &&
                          data.cash_quality.cash_conversion_pct !== undefined && (
                            <button
                              type="button"
                              onClick={() =>
                                openEvidence(
                                  data.cash_quality?.cash_conversion_fact_id || undefined,
                                  'fact',
                                )
                              }
                              className="w-full text-left rounded-lg border border-hairline bg-paper p-3 hover:border-navy"
                            >
                              <div className="text-[11px] text-slateMuted">Cash Conversion</div>
                              <div
                                className={`font-mono text-lg font-bold tabular-nums ${
                                  data.cash_quality.cash_conversion_pct >= 50
                                    ? 'text-emeraldVerified'
                                    : 'text-amberWarn'
                                }`}
                              >
                                {data.cash_quality.cash_conversion_pct.toFixed(1)}%
                              </div>
                              {data.cash_quality.formula && (
                                <div className="text-[10px] font-mono text-slateMuted mt-0.5">
                                  {data.cash_quality.formula}
                                </div>
                              )}
                            </button>
                          )}
                      </div>
                    </div>
                    <p className="mt-3 text-xs text-slateMuted leading-snug">
                      {data.cash_quality.interpretation}
                    </p>
                  </div>
                )}
              </section>
            )}

            {/* Narrative vs. Numbers */}
            <section aria-label="Narrative vs Numbers" className="space-y-2.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="font-serif text-lg font-semibold text-ink">
                  Narrative vs. Numbers (Transcript Audit)
                </h2>
                <span className="text-[11px] text-slateMuted">
                  Distinguishes explicit guidance from general commentary
                </span>
              </div>

              {data.narrative_vs_numbers.length === 0 ? (
                <div className="rounded-xl border border-hairline bg-white p-4 text-xs text-slateMuted">
                  No structured transcript commentary extracted yet for {data.company.nse_ticker}. Open the indexed concall transcripts below to inspect primary dialogue directly.
                </div>
              ) : (
                <div className="space-y-3">
                  {data.narrative_vs_numbers.map((cm) => {
                    const isExplicit = cm.commentary_type === 'explicit_guidance';
                    const statusStyle =
                      cm.delivery_status === 'delivered'
                        ? 'bg-emerald-50 text-emeraldVerified border-emerald-200'
                        : cm.delivery_status === 'diverged'
                          ? 'bg-red-50 text-crimsonAlert border-red-200'
                          : 'bg-slate-100 text-navy border-slate-200';
                    return (
                      <div
                        key={cm.commentary_id}
                        className="rounded-xl border border-hairline bg-white p-4 space-y-2.5"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex flex-wrap items-center gap-2">
                            <span
                              className={`rounded px-2 py-0.5 text-[10px] font-bold uppercase ${
                                isExplicit
                                  ? 'bg-navy text-white'
                                  : 'bg-slate-100 text-slateMuted'
                              }`}
                            >
                              {isExplicit ? 'Explicit Guidance' : 'General Commentary'}
                            </span>
                            <span className="font-mono text-xs font-semibold text-ink">
                              {cm.source_period}
                            </span>
                            {cm.speaker_name && (
                              <span className="text-xs text-slateMuted">· {cm.speaker_name}</span>
                            )}
                          </div>

                          {cm.delivery_status && (
                            <span
                              className={`rounded border px-2 py-0.5 text-[10px] font-semibold uppercase ${statusStyle}`}
                            >
                              {cm.delivery_status.replace('_', ' ')}
                            </span>
                          )}
                        </div>

                        <blockquote className="border-l-2 border-navy pl-3 text-xs sm:text-sm text-ink italic leading-relaxed">
                          &ldquo;{cm.verbatim_quote}&rdquo;
                        </blockquote>

                        {cm.actual_outcome_summary && (
                          <div className="rounded-lg bg-paper border border-hairline p-2.5 text-xs text-ink">
                            <span className="font-semibold text-navy">Vs. Actual Numbers: </span>
                            {cm.actual_outcome_summary}
                          </div>
                        )}

                        <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
                          <button
                            type="button"
                            onClick={() => openEvidence(cm.commentary_id, 'commentary')}
                            className="inline-flex items-center gap-1 font-semibold text-navy hover:underline"
                          >
                            <FileSearch className="h-3.5 w-3.5" />
                            <span>
                              Inspect Transcript Citation ({cm.document_title}, p.{cm.page_number})
                            </span>
                          </button>
                          <a
                            href={`${cm.original_pdf_url}#page=${cm.page_number}`}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 text-slateMuted hover:text-navy"
                          >
                            <span>Open PDF p.{cm.page_number}</span>
                            <ExternalLink className="h-3 w-3" />
                          </a>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </section>

            {/* Contextual Network Panel inside Pull */}
            <section className="rounded-xl border border-teal-200 bg-teal-50/35 p-4 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Network className="h-4 w-4 text-emeraldVerified" />
                  <h2 className="font-serif text-base font-semibold text-ink">
                    Who to Call on {data.company.nse_ticker}
                  </h2>
                  <span className="rounded bg-white border border-teal-200 px-1.5 py-0.5 text-[10px] font-mono uppercase text-emeraldVerified">
                    Synthetic Demo Graph
                  </span>
                </div>
                <Link
                  href={`/network?mode=company&target=${encodeURIComponent(data.company.nse_ticker)}`}
                  className="text-xs font-semibold text-navy hover:underline"
                >
                  Open full Network view →
                </Link>
              </div>

              {data.network_context.length === 0 ? (
                <p className="text-xs text-slateMuted">
                  No direct or competitor synthetic contact mapped to {data.company.nse_ticker}. Query sector expertise in the Network tab.
                </p>
              ) : (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                  {data.network_context.map((m) => (
                    <div key={m.person_id} className="rounded-lg border border-teal-100 bg-white p-3 text-xs">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-ink">{m.canonical_name}</span>
                        <span className="font-mono text-[10px] rounded bg-slate-100 px-1.5 py-0.5 text-navy">
                          {m.relationship_degree === 1 ? '1st-Deg' : '2nd-Deg'}
                        </span>
                      </div>
                      <div className="text-[11px] text-slateMuted mt-0.5">
                        {m.current_role} · {m.current_organization}
                      </div>
                      <p className="mt-1.5 text-[11px] text-ink/90 leading-snug">
                        {m.overlap_reason}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </section>

            {/* Primary Documents Shelf */}
            <section className="rounded-xl border border-hairline bg-white p-4 space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="font-serif text-base font-semibold text-ink flex items-center gap-2">
                  <FileText className="h-4 w-4 text-navy" />
                  <span>Primary Regulatory &amp; Investor Documents ({data.documents.length})</span>
                </h2>
              </div>
              <div className="divide-y divide-hairline">
                {data.documents.slice(0, 14).map((doc) => (
                  <div
                    key={doc.document_id}
                    className="py-2.5 flex flex-wrap items-center justify-between gap-2 text-xs"
                  >
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2">
                        <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-mono uppercase text-navy">
                          {doc.doc_type.replace('_', ' ')}
                        </span>
                        <span className="font-medium text-ink truncate">{doc.title}</span>
                      </div>
                      <div className="text-[10px] font-mono text-slateMuted mt-0.5">
                        {doc.filing_date ? `Filed ${doc.filing_date} · ` : ''}
                        {doc.page_count ? `${doc.page_count} pp. · ` : ''}
                        {doc.parse_status === 'parsed' ? (
                          <span className="text-emeraldVerified inline-flex items-center gap-0.5">
                            <CheckCircle2 className="h-2.5 w-2.5" /> Parsed
                          </span>
                        ) : (
                          <span>Indexed PDF link</span>
                        )}
                      </div>
                    </div>
                    <a
                      href={doc.original_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 rounded border border-hairline px-2.5 py-1 text-[11px] font-medium text-navy hover:border-navy shrink-0"
                    >
                      <span>Open PDF</span>
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  </div>
                ))}
              </div>
            </section>
          </>
        )}
      </div>

      <EvidenceDrawer
        open={drawerOpen}
        loading={drawerLoading}
        error={drawerError}
        evidence={evidence}
        onClose={() => setDrawerOpen(false)}
      />
    </AppShell>
  );
}
