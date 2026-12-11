import { useFetch } from '@/hooks/useFetch';
import { api } from '@/services/api';
import type { IngestionRun } from '@/types';

export function useIngestionStatus() {
  return useFetch<IngestionRun[]>(api.getIngestionStatus, []);
}
