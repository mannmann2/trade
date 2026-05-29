/** Thin fetch wrapper. Token loaded from localStorage and injected as Bearer. */
import { browser } from '$app/environment';

const STORAGE_KEY = 'trade-dash-token';

export function getToken(): string | null {
  if (!browser) return null;
  return localStorage.getItem(STORAGE_KEY);
}

export function setToken(token: string | null) {
  if (!browser) return;
  if (token) localStorage.setItem(STORAGE_KEY, token);
  else localStorage.removeItem(STORAGE_KEY);
}

export class APIError extends Error {
  constructor(public status: number, public body: unknown) {
    super(`API ${status}`);
  }
}

async function request<T>(method: string, path: string, body?: unknown, query?: Record<string, unknown>): Promise<T> {
  const url = new URL(path, window.location.origin);
  if (query) {
    for (const [k, v] of Object.entries(query)) {
      if (v !== undefined && v !== null && v !== '') url.searchParams.set(k, String(v));
    }
  }
  const headers: Record<string, string> = { 'content-type': 'application/json' };
  const token = getToken();
  if (token) headers['authorization'] = `Bearer ${token}`;

  const r = await fetch(url, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body)
  });
  let data: unknown = null;
  if (r.headers.get('content-type')?.includes('json')) data = await r.json();
  if (r.status === 401) {
    // Skip the session-expiry path for upstream 401s (T212 etc.) — those are
    // tagged by the backend's exception handler with body.detail.source. A
    // bare 401 with no source tag means our own auth middleware rejected it.
    const detail = (data as any)?.detail;
    const upstreamSource = typeof detail === 'object' && detail?.source && detail.source !== 'dashboard';
    if (!upstreamSource) {
      setToken(null);
      if (browser && !window.location.pathname.endsWith('/login')) {
        window.location.href = '/';
      }
    }
  }
  if (!r.ok) throw new APIError(r.status, data);
  return data as T;
}

export const api = {
  get:  <T>(path: string, query?: Record<string, unknown>)        => request<T>('GET', path, undefined, query),
  post: <T>(path: string, body?: unknown, query?: Record<string, unknown>) => request<T>('POST', path, body, query),
  del:  <T>(path: string, query?: Record<string, unknown>)        => request<T>('DELETE', path, undefined, query)
};

// ── typed convenience wrappers ──────────────────────────────────────────────
import type { ResearchDayMeta, ResearchDayFull, PickerRow } from './types';
import type { LegislatorTrade, LegislatorDetail, TickerAggregate } from './types';
import type { Fund, FundDiff, FundHolding, TickerConsensus, TopTicker } from './types';
import type { T212Position, T212Account, T212Order } from './types';

export const auth = {
  login: (password: string) => api.post<{ token: string }>('/api/auth/login', { password }),
  verify: () => api.post<{ ok: true }>('/api/auth/verify'),
  logout: () => api.del<{ ok: true }>('/api/auth/logout')
};

export const research = {
  days: (limit = 90)         => api.get<ResearchDayMeta[]>('/api/research/days', { limit }),
  day:  (date: string, ticker?: string) => api.get<ResearchDayFull>(`/api/research/day/${date}`, { ticker }),
  preview: (top = 10)        => api.get<PickerRow[]>('/api/research/picker/preview', { top }),
  run: (opts: { force_ticker?: string; model?: string } = {}) =>
    api.post<{ date: string; ticker: string }>('/api/research/run', undefined, opts),
  regenerate: (date: string, ticker: string, model?: string) =>
    api.post<{ date: string; ticker: string }>(`/api/research/regenerate/${date}`, undefined, { ticker, model })
};

export const congress = {
  trades: (q: { days?: number; party?: string; chamber?: string; ticker?: string; limit?: number } = {}) =>
    api.get<LegislatorTrade[]>('/api/congress/trades', q),
  aggregate: (days = 30) =>
    api.get<TickerAggregate[]>('/api/congress/aggregate', { days }),
  legislator: (bioguide_id: string) =>
    api.get<LegislatorDetail>(`/api/congress/legislator/${bioguide_id}`),
  ingestTrades: (days = 180) =>
    api.post<{ fetched: number; new: number; total: number }>('/api/congress/ingest/trades', undefined, { days }),
  ingestLegislators: () =>
    api.post<{ stored: number }>('/api/congress/ingest/legislators'),
  ingestCommittees: (congress_num = 119) =>
    api.post<{ stored: number }>('/api/congress/ingest/committees', undefined, { congress_num }),
  ingestStats: () =>
    api.post<{ ok: number; failed: number }>('/api/congress/ingest/stats'),
};

export const funds = {
  list:      ()           => api.get<Fund[]>('/api/funds'),
  add:       (cik: string, name?: string, category?: string) => api.post<Fund>('/api/funds', { cik, name, category }),
  remove:    (cik: string) => api.del<{ ok: true }>(`/api/funds/${cik}`),
  lookup:    (cik: string) => api.get<{ cik: string; name: string }>(`/api/funds/lookup/${cik}`),
  quarters:  (cik: string) => api.get<string[]>(`/api/funds/${cik}/quarters`),
  holdings:  (cik: string, quarter?: string) => api.get<FundHolding[]>(`/api/funds/${cik}/holdings`, { quarter }),
  diff:      (cik: string) => api.get<FundDiff>(`/api/funds/${cik}/diff`),
  topTickers: (n = 30) => api.get<TopTicker[]>('/api/funds/top-tickers', { n }),
  consensus: (ticker: string) => api.get<TickerConsensus>(`/api/funds/ticker/${ticker}/consensus`),
  ingestOne: (cik: string, n_filings = 2) => api.post<unknown>(`/api/funds/${cik}/ingest`, undefined, { n_filings }),
  ingestAll:       ()           => api.post<{ started: boolean; reason?: string }>('/api/funds/ingest-all'),
  ingestAllStatus: ()           => api.get<{ running: boolean; last: unknown }>('/api/funds/ingest-all/status'),
  resolveCusips:      (limit = 5000) => api.post<{ started: boolean; reason?: string }>('/api/funds/resolve-cusips', undefined, { limit }),
  resolveCusipsStatus:()             => api.get<{ running: boolean; last: { retried: number; resolved: number; updated_holdings: number; error?: string } | null }>('/api/funds/resolve-cusips/status')
};

export const t212 = {
  account:      ()                                           => api.get<T212Account>('/api/t212/account'),
  positions:    ()                                           => api.get<T212Position[]>('/api/t212/positions'),
  orders:       ()                                           => api.get<T212Order[]>('/api/t212/orders'),
  orderHistory: ()                                           => api.get<T212Order[]>('/api/t212/order-history'),
  placeMarket: (ticker: string, quantity: number)            => api.post<T212Order>('/api/t212/orders/market', { ticker, quantity }),
  placeLimit: (ticker: string, quantity: number, limit_price: number, time_in_force = 'DAY') =>
    api.post<T212Order>('/api/t212/orders/limit', { ticker, quantity, limit_price, time_in_force }),
  cancel:     (order_id: string)                             => api.del<unknown>(`/api/t212/orders/${order_id}`)
};

export interface EarningsRow {
  ticker: string;
  report_date: string;
  eps_estimate: number | null;
  eps_actual: number | null;
  rev_estimate?: number | null;
  surprise_pct: number | null;
  time_of_day: string | null;
}

export const earnings = {
  upcoming: (days_ahead = 30) => api.get<EarningsRow[]>('/api/earnings/upcoming', { days_ahead }),
  recent:   (days_back = 14)  => api.get<EarningsRow[]>('/api/earnings/recent', { days_back }),
  refresh:  ()                => api.post<{ stored: number }>('/api/earnings/refresh')
};
