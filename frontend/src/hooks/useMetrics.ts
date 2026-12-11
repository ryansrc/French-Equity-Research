import { useFetch } from '@/hooks/useFetch';
import { api } from '@/services/api';
import type { Metrics } from '@/types';

export function useMetrics(id: string | null) {
  return useFetch<Metrics>(
    () => (id ? api.getMetrics(id) : Promise.resolve(null)),
    [id]
  );
}
