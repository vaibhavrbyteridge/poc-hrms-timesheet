"use client";

import { useCallback, useEffect, useState } from "react";
import { hasToken } from "@/lib/api";

interface State<T> {
  data: T | null;
  loading: boolean;
  error: string | null;
}

/**
 * Lightweight per-card data fetch with loading/error state and a retry.
 * Each dashboard card loads independently so one failure never blanks the page.
 */
export function useApiData<T>(fetcher: () => Promise<T>) {
  const [state, setState] = useState<State<T>>({
    data: null,
    loading: true,
    error: null,
  });

  const load = useCallback(async () => {
    if (!hasToken()) {
      setState({ data: null, loading: false, error: "auth" });
      return;
    }
    setState((s) => ({ ...s, loading: true, error: null }));
    try {
      const data = await fetcher();
      setState({ data, loading: false, error: null });
    } catch (e) {
      const msg = e instanceof Error ? e.message : "Failed to load";
      setState({ data: null, loading: false, error: msg });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [fetcher]);

  useEffect(() => {
    const t = setTimeout(load, 60);
    return () => clearTimeout(t);
  }, [load]);

  return { ...state, reload: load };
}
