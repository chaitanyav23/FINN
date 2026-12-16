'use client';

import React, { useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import {
  ArrowRight,
  ChevronDown,
  ChevronUp,
  Network,
  Search,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  UserCheck,
} from 'lucide-react';
import { getNetworkOverview, queryNetwork } from '@/lib/api';
import type { NetworkOverviewResponse, NetworkQueryResponse } from '@/lib/types';
import { AppShell } from './AppShell';

const MODE_TABS = [
  { key: 'executive', label: 'Path to Executive', placeholder: 'e.g. Anshula Kant, Bharat Anand, Shanti Lal Jain' },
  { key: 'company', label: 'Who Knows Company', placeholder: 'e.g. HDFCBANK, KAYNES, SUNPHARMA, HAL' },
  { key: 'competitor', label: 'Competitors & Chain', placeholder: 'e.g. KAYNES, SUNPHARMA, APOLLOHOSP' },
  { key: 'sector', label: 'Sector Expertise', placeholder: 'e.g. Banking, Specialty Chemicals, Electronics' },
  { key: 'search', label: 'Free Search', placeholder: 'Search name, org, or test collision e.g. Bharat Ananth' },
];

const QUICK_PRESETS = [
  { mode: 'executive', target: 'Anshula Kant', label: 'Anshula Kant (HDFC)' },
  { mode: 'executive', target: 'Bharat Anand', label: 'Bharat Anand (HDFC)' },
  { mode: 'executive', target: 'Shanti Lal Jain', label: 'Shanti Lal Jain (HDFC)' },
  { mode: 'competitor', target: 'KAYNES', label: 'KAYNES Value Chain' },
  { mode: 'company', target: 'SUNPHARMA', label: 'SUNPHARMA Alumni' },
  { mode: 'sector', target: 'Specialty Chemicals', label: 'Specialty Chemicals' },
  { mode: 'search', target: 'Bharat Ananth', label: 'Test Name Collision' },
];

interface NetworkViewProps {
  initialMode?: string;
  initialTarget?: string;
}

export function NetworkView({
  initialMode = 'executive',
  initialTarget = 'Anshula Kant',
}: NetworkViewProps) {
  const [mode, setMode] = useState<string>(initialMode);
  const [target, setTarget] = useState<string>(initialTarget);
  const [inputVal, setInputVal] = useState<string>(initialTarget);

  const [overview, setOverview] = useState<NetworkOverviewResponse | null>(null);
  const [queryRes, setQueryRes] = useState<NetworkQueryResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [auditOpen, setAuditOpen] = useState<boolean>(false);

  useEffect(() => {
    getNetworkOverview()
      .then(setOverview)
      .catch(() => {});
  }, []);

  const runQuery = useCallback(async (m: string, t: string) => {
    setLoading(true);
    try {
      const res = await queryNetwork(m, t);
      setQueryRes(res);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    runQuery(mode, target);
  }, [mode, target, runQuery]);

  function handleSearchSubmit(e: React.FormEvent) {
    e.preventDefault();
    setTarget(inputVal.trim());
  }

  function applyPreset(nextMode: string, nextTarget: string) {
    setMode(nextMode);
    setTarget(nextTarget);
    setInputVal(nextTarget);
  }

  const activeModeObj = MODE_TABS.find((t) => t.key === mode) || MODE_TABS[0];

  return (
    <AppShell>
      <div className="space-y-6">
        {/* Header & Synthetic Privacy Banner */}
        <section className="space-y-3 border-b border-hairline pb-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <div className="text-[11px] font-semibold uppercase tracking-[0.14em] text-emeraldVerified">
                Relationship Intelligence Layer
              </div>
              <h1 className="font-serif text-2xl sm:text-3xl font-semibold text-ink mt-0.5">
                Investor Network Graph
              </h1>
            </div>
            <span className="inline-flex items-center gap-1.5 rounded-full border border-teal-200 bg-teal-50 px-3 py-1 text-[11px] font-mono text-emeraldVerified">
              <ShieldCheck className="h-3.5 w-3.5" />
              <span>Owner-Scoped: {overview?.owner_id || 'investor_demo_01'} · Synthetic</span>
            </span>
          </div>

          <div className="rounded-xl border border-teal-200 bg-teal-50/40 px-4 py-3 text-xs text-ink leading-relaxed">
            <strong>Synthetic Demonstration Network:</strong> All{' '}
            {overview?.total_contacts ?? 39} investor contacts are explicitly synthetic profiles (
            <code className="font-mono text-[11px]">is_synthetic=1</code>). Co-employment and
            board overlaps against real executives (e.g., HDFC Bank&apos;s Dec 15 appointees) are
            derived solely from career histories disclosed in official SEBI Regulation 30 filings.
          </div>
        </section>

        {/* Query Mode Tabs + Search */}
        <section className="rounded-xl border border-hairline bg-white p-4 space-y-3">
          <div className="flex flex-wrap gap-1.5" role="tablist">
            {MODE_TABS.map((t) => {
              const active = mode === t.key;
              return (
                <button
                  key={t.key}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  onClick={() => setMode(t.key)}
                  className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
                    active
                      ? 'bg-navy text-white'
                      : 'bg-paper text-slateMuted border border-hairline hover:text-ink'
                  }`}
                >
                  {t.label}
                </button>
              );
            })}
          </div>

          <form onSubmit={handleSearchSubmit} className="flex gap-2">
            <div className="flex-1 flex items-center gap-2 rounded-lg border border-hairline bg-paper px-3 py-2 focus-within:border-navy">
              <Search className="h-4 w-4 text-slateMuted shrink-0" />
              <input
                type="text"
                value={inputVal}
                onChange={(e) => setInputVal(e.target.value)}
                placeholder={activeModeObj.placeholder}
                className="flex-1 bg-transparent text-xs sm:text-sm outline-none"
              />
            </div>
            <button
              type="submit"
              className="rounded-lg bg-navy px-4 py-2 text-xs font-semibold text-white hover:bg-navy/90 transition-colors"
            >
              Query Graph
            </button>
          </form>

          <div className="flex flex-wrap gap-1.5">
            {QUICK_PRESETS.map((p) => (
              <button
                key={`${p.mode}_${p.target}`}
                type="button"
                onClick={() => applyPreset(p.mode, p.target)}
                className={`rounded border px-2 py-0.5 text-[11px] transition-colors ${
                  mode === p.mode && target.toLowerCase() === p.target.toLowerCase()
                    ? 'border-navy bg-navy/10 text-navy font-semibold'
                    : 'border-hairline bg-paper text-slateMuted hover:text-ink'
                }`}
              >
                {p.label}
              </button>
            ))}
          </div>
        </section>

        {/* Query Results */}
        <section aria-label="Network Path Results" className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="font-serif text-lg font-semibold text-ink">
              Explainable Paths ({queryRes?.match_count ?? 0})
            </h2>
            <span className="text-[11px] font-mono text-slateMuted">
              Mode: {mode} · Target: &ldquo;{target || 'All'}&rdquo;
            </span>
          </div>

          {loading && (
            <div className="space-y-3">
              {[1, 2].map((i) => (
                <div key={i} className="h-32 rounded-xl border border-hairline bg-white animate-pulse" />
              ))}
            </div>
          )}

          {!loading && queryRes && queryRes.empty_reason && (
            <div className="rounded-xl border border-hairline bg-white p-5 text-xs text-slateMuted">
              {queryRes.empty_reason}
            </div>
          )}

          {!loading &&
            (queryRes?.matches || []).map((m) => (
              <article
                key={`${m.person_id}_${m.relationship_kind}`}
                className="rounded-xl border border-hairline bg-white p-4 space-y-3 shadow-sm"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-base font-semibold text-ink">{m.canonical_name}</h3>
                      <span className="rounded border border-teal-200 bg-teal-50 px-1.5 py-0.5 text-[10px] font-mono uppercase text-emeraldVerified">
                        Synthetic
                      </span>
                      <span className="rounded bg-slate-100 px-2 py-0.5 text-[10px] font-mono font-semibold text-navy">
                        {m.relationship_degree === 1 ? '1st-Degree' : '2nd-Degree'} ·{' '}
                        {m.match_status} ({Math.round(m.confidence * 100)}%)
                      </span>
                    </div>
                    <p className="text-xs text-slateMuted mt-0.5">
                      {m.current_role} · {m.current_organization}
                      {m.alma_mater ? ` · ${m.alma_mater}` : ''}
                    </p>
                  </div>

                  {m.last_interaction_date && (
                    <span className="font-mono text-[11px] text-slateMuted">
                      Last spoke: {m.last_interaction_date}
                    </span>
                  )}
                </div>

                {/* Visual Hop Path Chain */}
                {m.path_nodes.length > 0 && (
                  <div className="rounded-lg border border-slate-200 bg-paper p-3">
                    <div className="text-[10px] font-semibold uppercase tracking-wider text-navy mb-2">
                      Relationship Path
                    </div>
                    <div className="flex flex-wrap items-center gap-1.5 text-xs">
                      {m.path_nodes.map((node, idx) => (
                        <React.Fragment key={`${node.label}_${idx}`}>
                          <div className="rounded-md border border-hairline bg-white px-2.5 py-1.5">
                            <div className="font-semibold text-ink text-xs">{node.label}</div>
                            {node.role && (
                              <div className="text-[10px] text-slateMuted">{node.role}</div>
                            )}
                          </div>
                          {idx < m.path_nodes.length - 1 && (
                            <ArrowRight className="h-3.5 w-3.5 text-navy shrink-0" />
                          )}
                        </React.Fragment>
                      ))}
                    </div>
                  </div>
                )}

                <div className="text-xs text-ink leading-relaxed">
                  <span className="font-semibold text-navy">Why relevant: </span>
                  {m.overlap_reason}
                </div>

                {m.relevant_experience && (
                  <div className="text-[11px] text-slateMuted border-t border-hairline pt-2">
                    <span className="font-medium text-ink">Career Context: </span>
                    {m.relevant_experience}
                  </div>
                )}
              </article>
            ))}

          {/* Surface Rejected / Ambiguous Name Collisions Caught During This Query */}
          {!loading && queryRes && queryRes.rejected_collisions.length > 0 && (
            <div className="rounded-xl border border-amber-200 bg-amber-50/60 p-4 space-y-2">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-amberWarn">
                <ShieldAlert className="h-4 w-4" />
                <span>
                  Name-Only Collisions Blocked ({queryRes.rejected_collisions.length})
                </span>
              </div>
              {queryRes.rejected_collisions.map((c) => (
                <div key={c.match_id} className="rounded-lg border border-amber-200 bg-white p-3 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold text-ink">
                      {c.canonical_name} ({c.current_organization})
                    </span>
                    <span className="rounded bg-red-50 px-2 py-0.5 font-mono text-[10px] font-bold uppercase text-crimsonAlert">
                      {c.resolution_decision} · Name Sim {c.name_similarity.toFixed(1)}%
                    </span>
                  </div>
                  <p className="mt-1 text-[11px] text-slateMuted">{c.decision_reason}</p>
                </div>
              ))}
            </div>
          )}
        </section>

        {/* Keeping the Network Warm + Sector Expertise Map */}
        {overview && (
          <section className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="rounded-xl border border-hairline bg-white p-4 space-y-3">
              <div className="flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-amberWarn" />
                <h2 className="font-serif text-base font-semibold text-ink">
                  Keeping the Network Warm
                </h2>
              </div>
              <div className="space-y-2.5">
                {overview.warm_reconnects.slice(0, 4).map((w) => (
                  <div key={w.person_id} className="rounded-lg border border-hairline bg-paper p-3 text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-ink">{w.canonical_name}</span>
                      <Link
                        href={`/pull/${w.trigger_company}`}
                        className="font-mono text-[11px] font-bold text-navy hover:underline"
                      >
                        {w.trigger_company} ({w.trigger_date}) →
                      </Link>
                    </div>
                    <p className="mt-1 text-[11px] text-slateMuted leading-snug">
                      {w.reconnect_reason}
                    </p>
                  </div>
                ))}
              </div>
            </div>

            <div className="rounded-xl border border-hairline bg-white p-4 space-y-3">
              <div className="flex items-center gap-2">
                <Network className="h-4 w-4 text-navy" />
                <h2 className="font-serif text-base font-semibold text-ink">
                  Sector Expertise Map
                </h2>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                {overview.sector_clusters.map((cl) => (
                  <button
                    key={cl.theme}
                    type="button"
                    onClick={() => applyPreset('sector', cl.theme.split(' ')[0])}
                    className="text-left rounded-lg border border-hairline bg-paper p-3 hover:border-navy transition-colors"
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-semibold text-ink">{cl.theme}</span>
                      <span className="font-mono text-[11px] font-bold text-navy">
                        {cl.contact_count}
                      </span>
                    </div>
                    <div className="mt-1 text-[11px] text-slateMuted truncate">
                      {cl.contacts.map((c) => c.canonical_name).join(', ')}
                    </div>
                  </button>
                ))}
              </div>
            </div>
          </section>
        )}

        {/* Collapsible Entity-Resolution Integrity Audit Drawer */}
        {overview && (
          <section className="rounded-xl border border-hairline bg-white overflow-hidden">
            <button
              type="button"
              onClick={() => setAuditOpen((v) => !v)}
              aria-expanded={auditOpen}
              className="w-full px-4 py-3 flex items-center justify-between text-xs font-semibold text-ink hover:bg-slate-50"
            >
              <span className="flex items-center gap-2">
                <UserCheck className="h-4 w-4 text-navy" />
                <span>
                  Entity-Resolution Integrity Audit ({overview.resolution_audit_samples.length}{' '}
                  Exact / Ambiguous / Rejected checks)
                </span>
              </span>
              {auditOpen ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
            </button>

            {auditOpen && (
              <div className="border-t border-hairline divide-y divide-hairline">
                {overview.resolution_audit_samples.map((a) => (
                  <div key={a.match_id} className="px-4 py-3 text-xs space-y-1">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <span className="font-semibold text-ink">{a.source_entity_label}</span>
                        <span className="text-slateMuted mx-2">vs</span>
                        <span className="font-semibold text-navy">{a.canonical_name}</span>
                      </div>
                      <span
                        className={`rounded px-2 py-0.5 font-mono text-[10px] font-bold uppercase ${
                          a.resolution_decision === 'exact'
                            ? 'bg-emerald-50 text-emeraldVerified'
                            : a.resolution_decision === 'ambiguous'
                              ? 'bg-amber-50 text-amberWarn'
                              : 'bg-red-50 text-crimsonAlert'
                        }`}
                      >
                        {a.resolution_decision} ({a.name_similarity.toFixed(0)}%)
                      </span>
                    </div>
                    <p className="text-[11px] text-slateMuted">{a.decision_reason}</p>
                  </div>
                ))}
              </div>
            )}
          </section>
        )}
      </div>
    </AppShell>
  );
}
