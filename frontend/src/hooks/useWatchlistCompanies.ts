import { useFetch } from '@/hooks/useFetch';
import { api } from '@/services/api';
import type { WatchlistCompany } from '@/types';

export function useWatchlistCompanies(watchlistId: string | null) {
  return useFetch<WatchlistCompany[]>(
    () => (watchlistId ? api.getWatchlistCompanies(watchlistId) : Promise.resolve(null)),
    [watchlistId]
  );
}
