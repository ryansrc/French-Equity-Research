import { useFetch } from '@/hooks/useFetch';
import { api } from '@/services/api';
import type { Financials } from '@/types';

export function useFinancials(id: string | null) {
  return useFetch<Financials>(
    () => (id ? api.getFinancials(id) : Promise.resolve(null)),
    [id]
  );
}
