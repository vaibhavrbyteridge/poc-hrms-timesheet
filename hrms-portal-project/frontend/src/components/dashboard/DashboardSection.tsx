"use client";

import { useState, useEffect, useCallback, type ReactNode } from "react";
import { Card, CardHeader, CardContent } from "@/components/ui";
import { Button } from "@/components/ui";
import { hasToken } from "@/lib/api";

interface DashboardSectionProps<T> {
  title: string;
  fetchData: () => Promise<T>;
  renderContent: (data: T) => ReactNode;
  renderEmpty: () => ReactNode;
}

interface SectionState<T> {
  data: T | null;
  isLoading: boolean;
  error: string | null;
}

/**
 * A generic dashboard section that loads data independently.
 * Waits for authentication token before fetching.
 */
export function DashboardSection<T>({
  title,
  fetchData,
  renderContent,
  renderEmpty,
}: DashboardSectionProps<T>) {
  const [state, setState] = useState<SectionState<T>>({
    data: null,
    isLoading: true,
    error: null,
  });

  const loadData = useCallback(async () => {
    // Don't fetch if no token available
    if (!hasToken()) {
      setState({ data: null, isLoading: false, error: "Authentication required" });
      return;
    }
    setState((prev) => ({ ...prev, isLoading: true, error: null }));
    try {
      const data = await fetchData();
      setState({ data, isLoading: false, error: null });
    } catch (err) {
      const message =
        err instanceof Error ? err.message : "Failed to load data";
      setState({ data: null, isLoading: false, error: message });
    }
  }, [fetchData]);

  useEffect(() => {
    // Small delay to ensure token is available after login redirect
    const timer = setTimeout(() => {
      loadData();
    }, 100);
    return () => clearTimeout(timer);
  }, [loadData]);

  return (
    <Card>
      <CardHeader>
        <h2 className="text-lg font-semibold text-gray-100">{title}</h2>
      </CardHeader>
      <CardContent>
        {state.isLoading && (
          <div className="flex items-center space-x-2" aria-live="polite">
            <div className="h-4 w-4 animate-spin rounded-full border-2 border-primary-400 border-t-transparent" />
            <span className="text-sm text-gray-400">Loading...</span>
          </div>
        )}
        {state.error && (
          <div
            className="flex flex-col items-start space-y-3"
            role="alert"
            aria-live="assertive"
          >
            <p className="text-sm text-red-600">
              Failed to load {title.toLowerCase()}: {state.error}
            </p>
            <Button variant="secondary" size="sm" onClick={loadData}>
              Retry
            </Button>
          </div>
        )}
        {!state.isLoading && !state.error && state.data !== null && (
          <>{renderContent(state.data)}</>
        )}
        {!state.isLoading && !state.error && state.data === null && (
          <>{renderEmpty()}</>
        )}
      </CardContent>
    </Card>
  );
}
