'use client';

export interface UserPrefs {
  extraTickers: string[];
  volThreshold: number;
  priceThreshold: number;
}

const PREFS_KEY = 'finn_user_prefs_v1';

const DEFAULT_PREFS: UserPrefs = {
  extraTickers: [],
  volThreshold: 2.0,
  priceThreshold: 3.0,
};

export function loadUserPrefs(): UserPrefs {
  if (typeof window === 'undefined') return DEFAULT_PREFS;
  try {
    const raw = window.localStorage.getItem(PREFS_KEY);
    if (!raw) return DEFAULT_PREFS;
    const parsed = JSON.parse(raw);
    return {
      extraTickers: Array.isArray(parsed.extraTickers)
        ? parsed.extraTickers.filter((x: unknown) => typeof x === 'string')
        : [],
      volThreshold: typeof parsed.volThreshold === 'number' ? parsed.volThreshold : 2.0,
      priceThreshold: typeof parsed.priceThreshold === 'number' ? parsed.priceThreshold : 3.0,
    };
  } catch {
    return DEFAULT_PREFS;
  }
}

export function saveUserPrefs(next: UserPrefs): void {
  if (typeof window === 'undefined') return;
  window.localStorage.setItem(PREFS_KEY, JSON.stringify(next));
  window.dispatchEvent(new Event('finn-prefs-changed'));
}

export function addExtraTicker(ticker: string): UserPrefs {
  const clean = ticker.trim().toUpperCase().replace(/\.(NS|BO)$/i, '');
  const cur = loadUserPrefs();
  if (!clean || cur.extraTickers.includes(clean)) return cur;
  const next = { ...cur, extraTickers: [...cur.extraTickers, clean].slice(0, 10) };
  saveUserPrefs(next);
  return next;
}

export function removeExtraTicker(ticker: string): UserPrefs {
  const clean = ticker.trim().toUpperCase();
  const cur = loadUserPrefs();
  const next = { ...cur, extraTickers: cur.extraTickers.filter((t) => t !== clean) };
  saveUserPrefs(next);
  return next;
}
