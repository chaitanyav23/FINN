import type {
  EvidenceResponse,
  NetworkOverviewResponse,
  NetworkQueryResponse,
  PortfolioResponse,
  PullCompanyResponse,
  PullSearchResponse,
  PushAnomaliesResponse,
  PushDigestResponse,
  RefreshResponse,
} from './types';

async function apiFetch<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    ...init,
    cache: 'no-store',
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers || {}),
    },
  });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.detail) detail = String(body.detail);
    } catch {
      // ignore non-json error body
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export function getHealth() {
  return apiFetch<{
    status: string;
    db_mode: string;
    snapshot_at: string;
    counts: Record<string, number>;
    live_sources_hint: string;
  }>('/api/health');
}

export function getPortfolio(extraTickers: string[], volThreshold: number, priceThreshold: number) {
  const p = new URLSearchParams();
  if (extraTickers.length) p.set('extra_tickers', extraTickers.join(','));
  p.set('vol_threshold', String(volThreshold));
  p.set('price_threshold', String(priceThreshold));
  return apiFetch<PortfolioResponse>(`/api/portfolio?${p.toString()}`);
}

export function getPushDigest(
  window: string,
  category: string,
  includeRoutine: boolean,
  extraTickers: string[],
) {
  const p = new URLSearchParams();
  p.set('window', window);
  if (category && category !== 'all') p.set('category', category);
  p.set('include_routine', String(includeRoutine));
  if (extraTickers.length) p.set('extra_tickers', extraTickers.join(','));
  return apiFetch<PushDigestResponse>(`/api/push/digest?${p.toString()}`);
}

export function getPushAnomalies(
  volThreshold: number,
  priceThreshold: number,
  extraTickers: string[],
  lookbackDays = 5,
) {
  const p = new URLSearchParams();
  p.set('vol_threshold', String(volThreshold));
  p.set('price_threshold', String(priceThreshold));
  p.set('lookback_days', String(lookbackDays));
  if (extraTickers.length) p.set('extra_tickers', extraTickers.join(','));
  return apiFetch<PushAnomaliesResponse>(`/api/push/anomalies?${p.toString()}`);
}

export function postPushRefresh(tickers?: string[]) {
  return apiFetch<RefreshResponse>('/api/push/refresh', {
    method: 'POST',
    body: JSON.stringify({ tickers: tickers && tickers.length ? tickers : null }),
  });
}

export function searchPullCompanies(q: string) {
  const p = new URLSearchParams({ q });
  return apiFetch<PullSearchResponse>(`/api/pull/search?${p.toString()}`);
}

export function getPullCompany(ticker: string, basis?: string) {
  const p = new URLSearchParams();
  if (basis) p.set('basis', basis);
  const qs = p.toString() ? `?${p.toString()}` : '';
  return apiFetch<PullCompanyResponse>(`/api/pull/${encodeURIComponent(ticker)}${qs}`);
}

export function getPullEvidence(ticker: string, itemId: string, kind: 'fact' | 'commentary') {
  const p = new URLSearchParams({ kind });
  return apiFetch<EvidenceResponse>(
    `/api/pull/${encodeURIComponent(ticker)}/evidence/${encodeURIComponent(itemId)}?${p.toString()}`,
  );
}

export function getNetworkOverview() {
  return apiFetch<NetworkOverviewResponse>('/api/network/overview');
}

export function queryNetwork(mode: string, target: string) {
  const p = new URLSearchParams({ mode, target });
  return apiFetch<NetworkQueryResponse>(`/api/network/query?${p.toString()}`);
}
