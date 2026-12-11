import { useFetch } from '@/hooks/useFetch';
import { api } from '@/services/api';
import type { ScreenerFilters, ScreenerResponse } from '@/types';

export function useScreener(
  market?: string | null,
  sector?: string | null,
  minQualityScore?: number | null,
  minRoic?: number | null,
  minFcfYield?: number | null,
  maxPe?: number | null,
  maxEvEbitda?: number | null,
  page = 1,
  pageSize = 50,
  sortBy?: string | null,
  sortOrder: 'asc' | 'desc' = 'asc'
) {
  const filters: ScreenerFilters = {
    market,
    sector,
    min_quality_score: minQualityScore,
    min_roic: minRoic,
    min_fcf_yield: minFcfYield,
    max_pe: maxPe,
    max_ev_ebitda: maxEvEbitda,
    page,
    page_size: pageSize,
    sort_by: sortBy,
    sort_order: sortOrder,
  };
  return useFetch<ScreenerResponse>(() => api.screener(filters), [
    market,
    sector,
    minQualityScore,
    minRoic,
    minFcfYield,
    maxPe,
    maxEvEbitda,
    page,
    pageSize,
    sortBy,
    sortOrder,
  ]);
}
