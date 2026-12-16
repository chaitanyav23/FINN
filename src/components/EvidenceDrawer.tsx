'use client';

import React, { useEffect } from 'react';
import { CheckCircle2, ExternalLink, FileText, Info, X } from 'lucide-react';
import type { EvidenceResponse } from '@/lib/types';

interface EvidenceDrawerProps {
  open: boolean;
  loading: boolean;
  error: string | null;
  evidence: EvidenceResponse | null;
  onClose: () => void;
}

export function EvidenceDrawer({
  open,
  loading,
  error,
  evidence,
  onClose,
}: EvidenceDrawerProps) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-end sm:items-stretch sm:justify-end bg-slate-900/45"
      onClick={onClose}
    >
      <div
        role="dialog"
        aria-label="Primary-Source Evidence Drawer"
        className="w-full sm:max-w-lg bg-white rounded-t-2xl sm:rounded-none sm:rounded-l-xl border-t sm:border-l border-hairline shadow-2xl flex flex-col max-h-[88vh] sm:max-h-full"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between px-5 py-4 border-b border-hairline bg-paper">
          <div>
            <span className="text-[10px] font-semibold uppercase tracking-[0.14em] text-navy">
              Primary-Source Evidence Trail
            </span>
            <h3 className="font-serif text-lg font-semibold text-ink">
              {evidence ? `${evidence.company_id} · ${evidence.metric_or_topic}` : 'Loading Citation…'}
            </h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close Evidence Drawer"
            className="rounded-lg p-1.5 text-slateMuted hover:bg-slate-200/70"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-5 space-y-4">
          {loading && (
            <div className="space-y-3 animate-pulse">
              <div className="h-16 rounded-lg bg-slate-100" />
              <div className="h-28 rounded-lg bg-slate-100" />
              <div className="h-12 rounded-lg bg-slate-100" />
            </div>
          )}

          {!loading && error && (
            <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-xs text-crimsonAlert">
              {error}
            </div>
          )}

          {!loading && evidence && (
            <>
              {/* Value & Metadata Grid */}
              <div className="grid grid-cols-2 gap-3 rounded-lg border border-hairline bg-slate-50/70 p-3.5 text-xs">
                <div>
                  <div className="text-[10px] uppercase tracking-wider text-slateMuted">Period</div>
                  <div className="font-mono font-semibold text-ink mt-0.5">{evidence.period}</div>
                </div>
                <div>
                  <div className="text-[10px] uppercase tracking-wider text-slateMuted">
                    Reporting Basis
                  </div>
                  <div className="font-semibold text-ink mt-0.5">{evidence.basis}</div>
                </div>
                {evidence.value !== null && evidence.value !== undefined && (
                  <div>
                    <div className="text-[10px] uppercase tracking-wider text-slateMuted">
                      Extracted Value
                    </div>
                    <div className="font-mono font-bold text-base text-navy tabular-nums mt-0.5">
                      {evidence.value.toLocaleString('en-IN')} {evidence.unit}
                    </div>
                  </div>
                )}
                <div>
                  <div className="text-[10px] uppercase tracking-wider text-slateMuted">
                    Status &amp; Confidence
                  </div>
                  <div className="flex items-center gap-1 mt-0.5 font-medium">
                    <CheckCircle2
                      className={`h-3.5 w-3.5 ${
                        evidence.confidence === 'verified'
                          ? 'text-emeraldVerified'
                          : 'text-amberWarn'
                      }`}
                    />
                    <span className="capitalize">
                      {evidence.is_reported ? 'Reported' : 'Derived'} ·{' '}
                      {evidence.confidence.replace('_', ' ')}
                    </span>
                  </div>
                </div>
              </div>

              {/* Calculation Formula if Derived */}
              {evidence.calculation_formula && (
                <div className="rounded-lg border border-amber-200 bg-amber-50/60 p-3 text-xs">
                  <div className="font-semibold text-amberWarn flex items-center gap-1.5 mb-1">
                    <Info className="h-3.5 w-3.5" />
                    <span>
                      {evidence.kind === 'commentary'
                        ? 'Realized Financial Outcome'
                        : 'Deterministic Calculation Formula'}
                    </span>
                  </div>
                  <p className="font-mono text-[11px] text-ink leading-relaxed">
                    {evidence.calculation_formula}
                  </p>
                </div>
              )}

              {/* Verbatim Evidence Snippet */}
              <div>
                <div className="text-[11px] font-semibold uppercase tracking-wider text-slateMuted mb-1.5">
                  Primary Document Excerpt (Page {evidence.page_number})
                </div>
                <blockquote className="rounded-lg border-l-4 border-navy bg-slate-50 p-3.5 text-xs sm:text-sm text-ink leading-relaxed">
                  &ldquo;{evidence.snippet}&rdquo;
                </blockquote>
              </div>

              {/* Source Document Card */}
              <div className="rounded-lg border border-hairline p-3.5 space-y-2 text-xs">
                <div className="flex items-start gap-2">
                  <FileText className="h-4 w-4 text-navy shrink-0 mt-0.5" />
                  <div className="min-w-0">
                    <div className="font-semibold text-ink">{evidence.document_title}</div>
                    <div className="text-[11px] text-slateMuted mt-0.5">
                      Source: {evidence.source_ref.source_name} · Method:{' '}
                      <span className="font-mono">{evidence.source_ref.retrieval_method}</span>
                    </div>
                    <div className="text-[11px] text-slateMuted font-mono">
                      Retrieved: {evidence.source_ref.retrieved_at.slice(0, 16).replace('T', ' ')} IST
                    </div>
                  </div>
                </div>

                {evidence.source_ref.known_limitations && (
                  <p className="text-[11px] text-slateMuted bg-slate-50 rounded p-2">
                    Limitation: {evidence.source_ref.known_limitations}
                  </p>
                )}

                {evidence.original_pdf_url && (
                  <a
                    href={evidence.original_pdf_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="mt-2 w-full inline-flex items-center justify-center gap-2 rounded-lg bg-navy px-4 py-2.5 text-xs font-semibold text-white hover:bg-navy/90 transition-colors"
                  >
                    <span>Open Official Primary PDF (Page {evidence.page_number})</span>
                    <ExternalLink className="h-3.5 w-3.5" />
                  </a>
                )}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
