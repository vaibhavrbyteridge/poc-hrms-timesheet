"use client";

import { useState, useEffect, useCallback } from "react";
import { Card, CardHeader, CardContent, Button } from "@/components/ui";
import { api } from "@/lib/api";
import type { KPIQuarterWithProgress, KPICompletionUpdate } from "@/lib/types";

interface KPIProgressCardProps {
  onRefresh?: () => void;
}

export function KPIProgressCard({ onRefresh }: KPIProgressCardProps) {
  const [data, setData] = useState<KPIQuarterWithProgress | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [expandedKpiId, setExpandedKpiId] = useState<string | null>(null);
  const [completionNote, setCompletionNote] = useState("");
  const [isSaving, setIsSaving] = useState(false);

  const fetchProgress = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const result = await api.get<KPIQuarterWithProgress | null>("/kpis/my-progress");
      setData(result);
    } catch (err) {
      console.error("Failed to fetch KPI progress:", err);
      setError("Failed to load KPI data");
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchProgress();
  }, [fetchProgress]);

  async function handleToggleComplete(kpiId: string, currentlyCompleted: boolean) {
    const kpi = data?.kpis.find((k) => k.id === kpiId);
    if (!kpi) return;

    // If marking as complete and no note, expand to allow note entry
    if (!currentlyCompleted && !expandedKpiId) {
      setExpandedKpiId(kpiId);
      setCompletionNote("");
      return;
    }

    setIsSaving(true);
    try {
      const updateData: KPICompletionUpdate = {
        is_completed: !currentlyCompleted,
        completion_note: currentlyCompleted ? kpi.completion_note : completionNote || null,
      };

      await api.put(`/kpis/${kpiId}/complete`, updateData);
      await fetchProgress();
      setExpandedKpiId(null);
      setCompletionNote("");
      onRefresh?.();
    } catch (err) {
      console.error("Failed to update KPI:", err);
    } finally {
      setIsSaving(false);
    }
  }

  async function handleSaveNote(kpiId: string) {
    setIsSaving(true);
    try {
      const updateData: KPICompletionUpdate = {
        is_completed: true,
        completion_note: completionNote || null,
      };

      await api.put(`/kpis/${kpiId}/complete`, updateData);
      await fetchProgress();
      setExpandedKpiId(null);
      setCompletionNote("");
      onRefresh?.();
    } catch (err) {
      console.error("Failed to update KPI:", err);
    } finally {
      setIsSaving(false);
    }
  }

  if (isLoading) {
    return (
      <Card>
        <CardHeader>
          <h2 className="text-lg font-semibold text-navy-900">KPI Performance</h2>
        </CardHeader>
        <CardContent>
          <div className="py-8 text-center text-gray-500 animate-pulse">
            Loading KPIs...
          </div>
        </CardContent>
      </Card>
    );
  }

  if (error) {
    return (
      <Card>
        <CardHeader>
          <h2 className="text-lg font-semibold text-navy-900">KPI Performance</h2>
        </CardHeader>
        <CardContent>
          <div className="py-8 text-center">
            <p className="text-red-600 text-sm">{error}</p>
            <Button variant="secondary" size="sm" onClick={fetchProgress} className="mt-2">
              Retry
            </Button>
          </div>
        </CardContent>
      </Card>
    );
  }

  if (!data) {
    return (
      <Card>
        <CardHeader>
          <h2 className="text-lg font-semibold text-navy-900">KPI Performance</h2>
        </CardHeader>
        <CardContent>
          <div className="py-8 text-center text-gray-500">
            <div className="w-12 h-12 mx-auto mb-2 rounded-full bg-gray-100 flex items-center justify-center">
              <svg className="w-6 h-6 text-gray-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2" />
              </svg>
            </div>
            <p>No active KPIs for the current quarter.</p>
            <p className="text-sm text-gray-400 mt-1">
              Contact your manager to set up quarterly KPIs.
            </p>
          </div>
        </CardContent>
      </Card>
    );
  }

  const progressPercent = data.total_kpis > 0 
    ? Math.round((data.completed_kpis / data.total_kpis) * 100) 
    : 0;
  const mandatoryProgressPercent = data.mandatory_count > 0
    ? Math.round((data.mandatory_completed / data.mandatory_count) * 100)
    : 100;

  return (
    <Card>
      <CardHeader className="border-b border-gray-200">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-lg font-semibold text-navy-900">KPI Performance</h2>
            <p className="text-sm text-gray-500">{data.name}</p>
          </div>
          <div className="text-right">
            <p className="text-2xl font-bold text-navy-900">
              {data.completed_kpis}/{data.total_kpis}
            </p>
            <p className="text-xs text-gray-500">completed</p>
          </div>
        </div>
      </CardHeader>
      <CardContent className="p-0">
        {/* Progress bars */}
        <div className="px-4 py-3 bg-gray-50 border-b border-gray-100">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <div className="flex justify-between text-xs text-gray-600 mb-1">
                <span>Overall Progress</span>
                <span>{progressPercent}%</span>
              </div>
              <div className="w-full bg-gray-200 rounded-full h-2">
                <div
                  className="bg-primary-600 h-2 rounded-full transition-all"
                  style={{ width: `${progressPercent}%` }}
                />
              </div>
            </div>
            <div>
              <div className="flex justify-between text-xs text-gray-600 mb-1">
                <span>Mandatory ({data.mandatory_count})</span>
                <span>{mandatoryProgressPercent}%</span>
              </div>
              <div className="w-full bg-gray-200 rounded-full h-2">
                <div
                  className={`h-2 rounded-full transition-all ${
                    mandatoryProgressPercent >= 100 ? "bg-green-500" : "bg-orange-500"
                  }`}
                  style={{ width: `${mandatoryProgressPercent}%` }}
                />
              </div>
            </div>
          </div>
        </div>

        {/* KPI List */}
        <div className="divide-y divide-gray-100 max-h-96 overflow-y-auto">
          {data.kpis.map((kpi) => (
            <div key={kpi.id} className="px-4 py-3">
              <div className="flex items-start gap-3">
                {/* Checkbox */}
                <button
                  onClick={() => handleToggleComplete(kpi.id, kpi.is_completed)}
                  disabled={isSaving}
                  className={`mt-0.5 w-5 h-5 rounded border-2 flex items-center justify-center transition-colors ${
                    kpi.is_completed
                      ? "bg-green-500 border-green-500 text-white"
                      : "border-gray-300 hover:border-primary-400"
                  }`}
                  aria-label={kpi.is_completed ? "Mark as incomplete" : "Mark as complete"}
                >
                  {kpi.is_completed && (
                    <svg className="w-3 h-3" fill="currentColor" viewBox="0 0 20 20">
                      <path
                        fillRule="evenodd"
                        d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z"
                        clipRule="evenodd"
                      />
                    </svg>
                  )}
                </button>

                {/* Content */}
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <span
                      className={`text-sm font-medium ${
                        kpi.is_completed ? "text-gray-500 line-through" : "text-navy-900"
                      }`}
                    >
                      {kpi.title}
                    </span>
                    {kpi.is_mandatory && (
                      <span className="px-1.5 py-0.5 bg-red-100 text-red-700 text-xs font-medium rounded">
                        Required
                      </span>
                    )}
                  </div>
                  {kpi.description && (
                    <p className="text-xs text-gray-500 mt-0.5 line-clamp-2">
                      {kpi.description}
                    </p>
                  )}
                  {kpi.is_completed && kpi.completion_note && (
                    <p className="text-xs text-green-600 mt-1 italic">
                      Note: {kpi.completion_note}
                    </p>
                  )}
                  {kpi.is_completed && kpi.completed_at && (
                    <p className="text-xs text-gray-400 mt-0.5">
                      Completed: {new Date(kpi.completed_at).toLocaleDateString()}
                    </p>
                  )}
                </div>
              </div>

              {/* Expanded note input */}
              {expandedKpiId === kpi.id && !kpi.is_completed && (
                <div className="mt-3 ml-8 p-3 bg-gray-50 rounded-lg">
                  <label className="block text-xs font-medium text-gray-700 mb-1">
                    Add completion note (optional)
                  </label>
                  <textarea
                    value={completionNote}
                    onChange={(e) => setCompletionNote(e.target.value)}
                    placeholder="Describe how you completed this KPI..."
                    className="w-full px-3 py-2 text-sm border border-gray-300 rounded-md focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                    rows={2}
                  />
                  <div className="flex justify-end gap-2 mt-2">
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => {
                        setExpandedKpiId(null);
                        setCompletionNote("");
                      }}
                    >
                      Cancel
                    </Button>
                    <Button
                      size="sm"
                      onClick={() => handleSaveNote(kpi.id)}
                      disabled={isSaving}
                    >
                      {isSaving ? "Saving..." : "Mark Complete"}
                    </Button>
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>

        {/* Footer */}
        <div className="px-4 py-3 bg-gray-50 border-t border-gray-100">
          <p className="text-xs text-gray-500">
            Quarter period: {new Date(data.start_date).toLocaleDateString()} - {new Date(data.end_date).toLocaleDateString()}
          </p>
        </div>
      </CardContent>
    </Card>
  );
}
