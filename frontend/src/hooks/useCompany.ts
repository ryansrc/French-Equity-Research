import { useFetch } from '@/hooks/useFetch';
import { api } from '@/services/api';
import type { Company } from '@/types';

export function useCompany(id: string | null) {
  return useFetch<Company>(
    () => (id ? api.getCompany(id) : Promise.resolve(null)),
    [id],
    true
  );
}
