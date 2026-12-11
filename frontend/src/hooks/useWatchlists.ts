import { useFetch } from '@/hooks/useFetch';
import { api } from '@/services/api';
import type { Watchlist } from '@/types';

export function useWatchlists() {
  return useFetch<Watchlist[]>(api.getWatchlists, []);
}
