import { useCallback, useState } from 'react';
import { api } from '@/services/api';
import type { DCFHypotheses, Valuation } from '@/types';

export function useValuation() {
  const [state, setState] = useState<{
    data: Valuation | null;
    error: string | null;
    isLoading: boolean;
  }>({ data: null, error: null, isLoading: false });

  const run = useCallback(
    async (companyId: string, hypotheses: DCFHypotheses) => {
      setState({ data: null, error: null, isLoading: true });
      try {
        const data = await api.getValuation(companyId, hypotheses);
        setState({ data, error: null, isLoading: false });
      } catch (err) {
        setState({
          data: null,
          error: err instanceof Error ? err.message : String(err),
          isLoading: false,
        });
      }
    },
    []
  );

  return { ...state, run } as const;
}
