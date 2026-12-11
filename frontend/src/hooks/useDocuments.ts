import { useFetch } from '@/hooks/useFetch';
import { api } from '@/services/api';
import type { Document } from '@/types';

export function useDocuments(id: string | null) {
  return useFetch<Document[]>(
    () => (id ? api.getDocuments(id) : Promise.resolve(null)),
    [id]
  );
}
