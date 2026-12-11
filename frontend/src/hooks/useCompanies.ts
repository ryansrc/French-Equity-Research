import { useFetch } from '@/hooks/useFetch';
import { api } from '@/services/api';
import type { Company } from '@/types';

export function useCompanies(
  page = 1,
  pageSize = 50,
  market?: string | null,
  sector?: string | null,
  includeDelisted = false
) {
  return useFetch<{ items: Company[]; total: number }>(
    () => api.listCompanies(page, pageSize, market ?? undefined, sector ?? undefined, includeDelisted),
    [page, pageSize, market, sector, includeDelisted]
  );
}
