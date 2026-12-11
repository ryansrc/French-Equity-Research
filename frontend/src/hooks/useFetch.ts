/**
 * Generic data-fetching hook. The execute function is captured in a ref so the
 * returned run() stays stable; callers pass the values that should trigger a
 * refetch as deps.
 */

import { useCallback, useEffect, useRef, useState } from 'react';

export type FetchState<T> = {
  data: T | null;
  error: string | null;
  isLoading: boolean;
};

export function useFetch<T>(
  execute: () => Promise<T | null>,
  deps: unknown[],
  immediate = true
): FetchState<T> & { run: () => Promise<void>; reset: () => void } {
  const [state, setState] = useState<FetchState<T>>({
    data: null,
    error: null,
    isLoading: immediate,
  });
  const cancelRef = useRef(false);
  const execRef = useRef(execute);
  execRef.current = execute;

  const run = useCallback(async () => {
    cancelRef.current = false;
    setState({ data: null, error: null, isLoading: true });
    try {
      const data = await execRef.current();
      if (cancelRef.current) return;
      setState({ data, error: null, isLoading: false });
    } catch (err) {
      if (cancelRef.current) return;
      setState({
        data: null,
        error: err instanceof Error ? err.message : String(err),
        isLoading: false,
      });
    }
  }, []);

  useEffect(() => {
    if (!immediate) return;
    void run();
    return () => {
      cancelRef.current = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  return {
    ...state,
    run,
    reset: () => {
      cancelRef.current = true;
      setState({ data: null, error: null, isLoading: false });
    },
  } as const;
}
