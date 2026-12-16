'use client';

import React, { useState } from 'react';
import { Plus, Search, X } from 'lucide-react';
import { searchPullCompanies } from '@/lib/api';
import { addExtraTicker } from '@/lib/storage';

interface AddTickerModalProps {
  open: boolean;
  onClose: () => void;
  onAdded: (ticker: string) => void;
}

export function AddTickerModal({ open, onClose, onAdded }: AddTickerModalProps) {
  const [tickerInput, setTickerInput] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!open) return null;

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const cleaned = tickerInput.trim().toUpperCase().replace(/\.(NS|BO)$/i, '');
    if (!/^[A-Z0-9&-]{1,20}$/.test(cleaned)) {
      setError('Enter a valid NSE symbol (e.g. WIPRO, MARUTI, TITAN, HCLTECH).');
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      await searchPullCompanies(cleaned);
      addExtraTicker(cleaned);
      setTickerInput('');
      onAdded(cleaned);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to add ticker.');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4"
      onClick={onClose}
    >
      <div
        className="w-full max-w-md rounded-xl border border-hairline bg-white shadow-xl p-5"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between mb-3">
          <div>
            <h2 className="font-serif text-lg font-semibold text-ink">Add Ad-Hoc NSE Ticker</h2>
            <p className="text-xs text-slateMuted">
              Pin any NSE-listed company to track EOD anomalies and open primary Pull research.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close Add Ticker dialog"
            className="rounded p-1.5 text-slateMuted hover:bg-slate-100"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-3">
          <div className="flex items-center gap-2 rounded-lg border border-hairline px-3 py-2 focus-within:border-navy">
            <Search className="h-4 w-4 text-slateMuted" />
            <input
              autoFocus
              type="text"
              value={tickerInput}
              onChange={(e) => setTickerInput(e.target.value.toUpperCase())}
              placeholder="e.g. WIPRO, HCLTECH, ETERNAL, CDSL"
              className="flex-1 text-sm font-mono uppercase outline-none"
            />
          </div>

          <div className="flex flex-wrap gap-1.5">
            {['HCLTECH', 'ETERNAL', 'CDSL', 'CLEAN', 'WIPRO', 'MARUTI'].map((preset) => (
              <button
                key={preset}
                type="button"
                onClick={() => setTickerInput(preset)}
                className="rounded border border-hairline bg-slate-50 px-2 py-0.5 text-[11px] font-mono text-navy hover:border-navy"
              >
                {preset}
              </button>
            ))}
          </div>

          {error && <p className="text-xs text-crimsonAlert">{error}</p>}

          <div className="flex items-center justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-hairline px-3.5 py-2 text-xs font-medium text-slateMuted hover:text-ink"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-1.5 rounded-lg bg-navy px-4 py-2 text-xs font-semibold text-white hover:bg-navy/90 disabled:opacity-60"
            >
              <Plus className="h-3.5 w-3.5" />
              {submitting ? 'Pinning…' : 'Pin to Watchlist'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
