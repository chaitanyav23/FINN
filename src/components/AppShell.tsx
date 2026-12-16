'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import {
  Activity,
  BellRing,
  BookOpenCheck,
  Network,
  RefreshCw,
  Search,
  ShieldCheck,
  X,
} from 'lucide-react';
import { postPushRefresh, searchPullCompanies } from '@/lib/api';
import { loadUserPrefs } from '@/lib/storage';
import type { PullSearchResponse } from '@/lib/types';

interface AppShellProps {
  children: React.ReactNode;
  snapshotAt?: string | null;
  marketAsOf?: string | null;
  onRefreshed?: () => void;
}

export function AppShell({ children, snapshotAt, marketAsOf, onRefreshed }: AppShellProps) {
  const pathname = usePathname();
  const router = useRouter();

  const [refreshing, setRefreshing] = useState(false);
  const [refreshBanner, setRefreshBanner] = useState<{
    message: string;
    fallback: boolean;
  } | null>(null);

  const [quickJumpOpen, setQuickJumpOpen] = useState(false);
  const [query, setQuery] = useState('');
  const [searchResults, setSearchResults] = useState<PullSearchResponse | null>(null);
  const [searching, setSearching] = useState(false);

  const activeTab = pathname.startsWith('/pull')
    ? 'pull'
    : pathname.startsWith('/network')
      ? 'network'
      : 'push';

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setQuickJumpOpen(true);
      } else if (e.key === 'Escape') {
        setQuickJumpOpen(false);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  useEffect(() => {
    if (!quickJumpOpen) return;
    let cancelled = false;
    const t = setTimeout(async () => {
      setSearching(true);
      try {
        const res = await searchPullCompanies(query);
        if (!cancelled) setSearchResults(res);
      } catch {
        // ignore quick-search transient error
      } finally {
        if (!cancelled) setSearching(false);
      }
    }, 150);
    return () => {
      cancelled = true;
      clearTimeout(t);
    };
  }, [quickJumpOpen, query]);

  async function handleRefresh() {
    setRefreshing(true);
    setRefreshBanner(null);
    try {
      const prefs = loadUserPrefs();
      const res = await postPushRefresh(prefs.extraTickers);
      setRefreshBanner({
        message: res.status_message,
        fallback: res.used_cached_fallback,
      });
      if (onRefreshed) onRefreshed();
    } catch (err) {
      setRefreshBanner({
        message: err instanceof Error ? err.message : 'Live refresh failed; serving cached snapshot.',
        fallback: true,
      });
    } finally {
      setRefreshing(false);
    }
  }

  function navigateToTicker(ticker: string) {
    setQuickJumpOpen(false);
    setQuery('');
    router.push(`/pull/${encodeURIComponent(ticker)}`);
  }

  const navItems = [
    { key: 'push', href: '/push', label: 'Push', sub: 'Triage & Alerts', icon: BellRing },
    { key: 'pull', href: '/pull', label: 'Pull', sub: 'Primary Research', icon: BookOpenCheck },
    { key: 'network', href: '/network', label: 'Network', sub: 'Warm Reach', icon: Network },
  ];

  return (
    <div className="min-h-screen bg-paper text-ink md:flex">
      {/* Desktop Left Navigation Rail */}
      <aside className="hidden md:flex md:w-64 md:flex-col md:fixed md:inset-y-0 border-r border-hairline bg-white/95">
        <div className="px-6 py-5 border-b border-hairline">
          <Link href="/push" className="block group">
            <div className="flex items-center gap-2">
              <span className="inline-flex h-7 w-7 items-center justify-center rounded bg-navy text-xs font-bold tracking-wider text-white">
                FN
              </span>
              <span className="font-serif text-2xl font-semibold tracking-tight text-ink">
                FINN
              </span>
            </div>
            <p className="mt-1 text-[11px] uppercase tracking-[0.14em] text-slateMuted">
              Investment Intelligence
            </p>
          </Link>
        </div>

        <nav className="flex-1 px-3 py-4 space-y-1" aria-label="Primary Navigation">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.key;
            return (
              <Link
                key={item.key}
                href={item.href}
                className={`flex items-center gap-3 rounded-lg px-3.5 py-2.5 transition-colors ${
                  active
                    ? 'bg-navy text-white shadow-sm'
                    : 'text-ink hover:bg-slate-100'
                }`}
              >
                <Icon className={`h-4 w-4 shrink-0 ${active ? 'text-white' : 'text-navy'}`} />
                <div className="min-w-0">
                  <div className="text-sm font-semibold leading-tight">{item.label}</div>
                  <div
                    className={`text-[11px] leading-tight ${
                      active ? 'text-slate-200' : 'text-slateMuted'
                    }`}
                  >
                    {item.sub}
                  </div>
                </div>
              </Link>
            );
          })}

          <div className="pt-5 px-2">
            <div className="text-[10px] font-semibold uppercase tracking-[0.12em] text-slateMuted mb-2">
              Deep-Verified Anchors
            </div>
            <div className="space-y-1">
              {[
                { tk: 'HDFCBANK', tag: 'Dir. Change + Bank' },
                { tk: 'KAYNES', tag: '4Q + Cash Quality' },
                { tk: 'SUNPHARMA', tag: 'Organon M&A + CEO' },
              ].map((a) => (
                <Link
                  key={a.tk}
                  href={`/pull/${a.tk}`}
                  className="flex items-center justify-between rounded px-2.5 py-1.5 text-xs hover:bg-slate-100 border border-transparent hover:border-hairline"
                >
                  <span className="font-mono font-semibold text-navy">{a.tk}</span>
                  <span className="text-[11px] text-slateMuted truncate ml-2">{a.tag}</span>
                </Link>
              ))}
            </div>
          </div>
        </nav>

        <div className="p-4 border-t border-hairline bg-slate-50/70 text-[11px] text-slateMuted space-y-1.5">
          <div className="flex items-center gap-1.5 font-medium text-ink">
            <ShieldCheck className="h-3.5 w-3.5 text-emeraldVerified shrink-0" />
            <span>Primary-Source Grounded</span>
          </div>
          <p className="leading-snug">
            Pull facts link to BSE/NSE/IR PDFs. Network profiles are synthetic &amp; owner-scoped.
          </p>
        </div>
      </aside>

      {/* Main Content Column */}
      <div className="flex-1 md:pl-64 flex flex-col min-h-screen">
        {/* Top Utility Header */}
        <header className="sticky top-0 z-30 border-b border-hairline bg-paper/95 backdrop-blur-sm">
          <div className="max-w-5xl mx-auto px-4 sm:px-6 h-14 flex items-center justify-between gap-2">
            <div className="flex items-center gap-2.5 md:hidden">
              <Link href="/push" className="flex items-center gap-2">
                <span className="inline-flex h-6 w-6 items-center justify-center rounded bg-navy text-[11px] font-bold text-white">
                  FN
                </span>
                <span className="font-serif text-xl font-semibold tracking-tight">FINN</span>
              </Link>
            </div>

            {/* Snapshot / EOD Freshness Pill */}
            <div className="hidden sm:flex items-center gap-2 text-xs font-mono tabular-nums text-slateMuted bg-white border border-hairline rounded-full px-3 py-1">
              <Activity className="h-3.5 w-3.5 text-emeraldVerified" />
              <span>
                Snapshot: {snapshotAt ? snapshotAt.slice(0, 10) : '2026-12-17'} · EOD{' '}
                {marketAsOf || '2026-12-15'}
              </span>
            </div>

            <div className="flex items-center gap-2 ml-auto">
              <button
                type="button"
                onClick={() => setQuickJumpOpen(true)}
                aria-label="Search NSE ticker"
                className="inline-flex items-center gap-2 rounded-lg border border-hairline bg-white px-3 py-1.5 text-xs font-medium text-slateMuted hover:border-navy hover:text-ink transition-colors"
              >
                <Search className="h-3.5 w-3.5" />
                <span className="hidden xs:inline sm:inline">Jump to NSE Ticker</span>
                <kbd className="hidden md:inline-block rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-mono">
                  ⌘K
                </kbd>
              </button>

              <button
                type="button"
                onClick={handleRefresh}
                disabled={refreshing}
                aria-label="Refresh live RSS and Yahoo EOD"
                className="inline-flex items-center gap-1.5 rounded-lg border border-hairline bg-white px-3 py-1.5 text-xs font-medium text-ink hover:border-navy disabled:opacity-60 transition-colors"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? 'animate-spin text-navy' : ''}`} />
                <span className="hidden sm:inline">{refreshing ? 'Checking…' : 'Refresh'}</span>
              </button>
            </div>
          </div>

          {refreshBanner && (
            <div
              className={`border-t border-hairline px-4 py-2 text-xs flex items-center justify-between gap-3 ${
                refreshBanner.fallback
                  ? 'bg-amber-50 text-amberWarn'
                  : 'bg-emerald-50 text-emeraldVerified'
              }`}
            >
              <span className="max-w-5xl mx-auto flex-1">{refreshBanner.message}</span>
              <button
                type="button"
                onClick={() => setRefreshBanner(null)}
                aria-label="Dismiss refresh notice"
                className="p-0.5 hover:opacity-75"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
          )}
        </header>

        <main className="flex-1 max-w-5xl w-full mx-auto px-4 sm:px-6 pt-5 pb-24 md:pb-12">
          {children}
        </main>
      </div>

      {/* Mobile Bottom Thumb Navigation */}
      <nav
        aria-label="Mobile Navigation"
        className="md:hidden fixed bottom-0 inset-x-0 z-40 border-t border-hairline bg-white/95 backdrop-blur-sm"
      >
        <div className="grid grid-cols-3 h-16">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.key;
            return (
              <Link
                key={item.key}
                href={item.href}
                className={`flex flex-col items-center justify-center gap-1 min-h-[48px] text-xs font-medium transition-colors ${
                  active ? 'text-navy font-semibold bg-slate-50' : 'text-slateMuted'
                }`}
              >
                <Icon className={`h-5 w-5 ${active ? 'text-navy' : 'text-slateMuted'}`} />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </div>
      </nav>

      {/* Global NSE Ticker Quick-Jump Modal */}
      {quickJumpOpen && (
        <div
          className="fixed inset-0 z-50 flex items-start justify-center bg-slate-900/40 p-4 pt-16 sm:pt-24"
          onClick={() => setQuickJumpOpen(false)}
        >
          <div
            className="w-full max-w-lg rounded-xl border border-hairline bg-white shadow-xl overflow-hidden"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center gap-2 border-b border-hairline px-4 py-3">
              <Search className="h-4 w-4 text-slateMuted shrink-0" />
              <input
                autoFocus
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && query.trim()) {
                    const first = searchResults?.indexed_matches?.[0];
                    if (first && first.nse_ticker === query.trim().toUpperCase()) {
                      navigateToTicker(first.nse_ticker);
                    } else if (searchResults?.adhoc_nse_candidate) {
                      navigateToTicker(searchResults.adhoc_nse_candidate.ticker);
                    } else if (first) {
                      navigateToTicker(first.nse_ticker);
                    }
                  }
                }}
                placeholder="Type company or any NSE symbol (e.g. HDFCBANK, KAYNES, WIPRO)…"
                className="flex-1 text-sm bg-transparent outline-none placeholder:text-slate-400"
              />
              <button
                type="button"
                onClick={() => setQuickJumpOpen(false)}
                aria-label="Close search"
                className="rounded p-1 text-slateMuted hover:bg-slate-100"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="max-h-80 overflow-y-auto divide-y divide-hairline">
              {searching && (
                <div className="px-4 py-3 text-xs text-slateMuted">Searching NSE universe…</div>
              )}
              {searchResults?.adhoc_nse_candidate && (
                <button
                  type="button"
                  onClick={() => navigateToTicker(searchResults.adhoc_nse_candidate!.ticker)}
                  className="w-full text-left px-4 py-3 bg-slate-50 hover:bg-slate-100 flex items-center justify-between"
                >
                  <div>
                    <div className="text-sm font-mono font-semibold text-navy">
                      Lookup {searchResults.adhoc_nse_candidate.ticker}.NS Live →
                    </div>
                    <div className="text-xs text-slateMuted">
                      Fetch EOD market data &amp; discover primary exchange PDFs
                    </div>
                  </div>
                  <span className="rounded bg-navy/10 px-2 py-0.5 text-[11px] font-medium text-navy">
                    Ad-Hoc NSE
                  </span>
                </button>
              )}

              {(searchResults?.indexed_matches || []).map((m) => (
                <button
                  key={m.company_id}
                  type="button"
                  onClick={() => navigateToTicker(m.nse_ticker)}
                  className="w-full text-left px-4 py-2.5 hover:bg-slate-50 flex items-center justify-between gap-3"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-sm font-semibold text-ink">
                        {m.nse_ticker}
                      </span>
                      <span className="text-xs text-slateMuted truncate">{m.company_name}</span>
                    </div>
                    <div className="text-[11px] text-slateMuted">{m.sector}</div>
                  </div>
                  <span
                    className={`shrink-0 rounded px-2 py-0.5 text-[10px] font-medium ${
                      m.is_portfolio
                        ? 'bg-emerald-50 text-emeraldVerified'
                        : 'bg-slate-100 text-slateMuted'
                    }`}
                  >
                    {m.is_portfolio ? 'Portfolio' : 'Indexed'}
                  </span>
                </button>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
