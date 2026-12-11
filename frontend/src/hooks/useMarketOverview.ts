import { useFetch } from '@/hooks/useFetch';
import { api } from '@/services/api';
import type { MarketOverview } from '@/types';

export function useMarketOverview() {
  return useFetch<MarketOverview>(api.getMarketOverview, []);
}
