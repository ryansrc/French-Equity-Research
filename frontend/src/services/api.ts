/**
 * API client for the FER backend. All calls are relative to /api, which Nginx
 * proxies to the fer-api service (port 8000) in production.
 */

import type {
  Company,
  DCFHypotheses,
  Document,
  Financials,
  IngestionRun,
  MarketOverview,
  Metrics,
  ScreenerFilters,
  ScreenerResponse,
  Valuation,
  Watchlist,
  WatchlistCompany,
} from '@/types';

const API_BASE = '/api';

export class ApiError extends Error {
  constructor(public readonly status: number, message: string) {
    super(message);
    this.name = 'ApiError';
  }
}

async function request(path: string, init: RequestInit = {}): Promise<unknown> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { Accept: 'application/json', ...init.headers },
    ...init,
  });

  if (!res.ok) {
    let body = '';
    try {
      body = await res.text();
    } catch {
      // ignore unreadable error bodies
    }
    throw new ApiError(res.status, `${res.status} ${res.statusText}${body ? `: ${body}` : ''}`);
  }

  if (res.status === 204) return null;
  const text = await res.text();
  if (!text) return null;
  return JSON.parse(text);
}

export const api = {
  listCompanies: (
    page = 1,
    pageSize = 50,
    market?: string | null,
    sector?: string | null,
    includeDelisted = false
  ): Promise<{ items: Company[]; total: number; page: number; page_size: number }> => {
    const qs = new URLSearchParams({ page: String(page), page_size: String(pageSize) });
    if (market) qs.set('market', market);
    if (sector) qs.set('sector', sector);
    if (includeDelisted) qs.set('include_delisted', 'true');
    return request(`/companies?${qs}`) as Promise<{ items: Company[]; total: number; page: number; page_size: number }>;
  },

  getCompany: (id: string): Promise<Company> =>
    request(`/companies/${encodeURIComponent(id)}`) as Promise<Company>,

  getFinancials: (id: string): Promise<Financials> =>
    request(`/companies/${encodeURIComponent(id)}/financials`) as Promise<Financials>,

  getMetrics: (id: string): Promise<Metrics> =>
    request(`/companies/${encodeURIComponent(id)}/metrics`) as Promise<Metrics>,

  getDocuments: (id: string): Promise<Document[]> =>
    request(`/companies/${encodeURIComponent(id)}/documents`) as Promise<Document[]>,

  screener: (filters: ScreenerFilters): Promise<ScreenerResponse> =>
    request('/screener', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(filters),
    }) as Promise<ScreenerResponse>,

  getWatchlists: (): Promise<Watchlist[]> => request('/watchlists') as Promise<Watchlist[]>,

  createWatchlist: (name: string): Promise<Watchlist> =>
    request('/watchlists', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name }),
    }) as Promise<Watchlist>,

  addToWatchlist: (watchlistId: string, companyId: string): Promise<void> =>
    request(`/watchlists/${encodeURIComponent(watchlistId)}/companies`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ company_id: companyId }),
    }) as Promise<void>,

  getWatchlistCompanies: (watchlistId: string): Promise<WatchlistCompany[]> =>
    request(
      `/watchlists/${encodeURIComponent(watchlistId)}/companies`
    ) as Promise<WatchlistCompany[]>,

  getMarketOverview: (): Promise<MarketOverview> =>
    request('/market/overview') as Promise<MarketOverview>,

  getIngestionStatus: (): Promise<IngestionRun[]> =>
    request('/ingestion/status') as Promise<IngestionRun[]>,

  getValuation: (companyId: string, hypotheses: DCFHypotheses): Promise<Valuation> => {
    const qs = new URLSearchParams();
    for (const [key, value] of Object.entries(hypotheses)) {
      if (value !== null && value !== undefined) qs.set(key, String(value));
    }
    return request(`/valuation/${encodeURIComponent(companyId)}?${qs}`) as Promise<Valuation>;
  },
};
