"use client";

import { useCallback } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import type { PerformanceDashboard } from "@/lib/types";
import { DashboardSection } from "./DashboardSection";

interface PerformanceStats {
  overallScore: number;
  totalHoursThisMonth: number;
  expectedHours: number;
  workloadStatus: string;
  pendingActions: number;
  jiraCompletionRate: number;
  kpiProgress: number;
}

function getScoreColor(score: number): string {
  if (score >= 80) return "text-green-600";
  if (score >= 60) return "text-blue-600";
  if (score >= 40) return "text-yellow-600";
  return "text-red-600";
}

function getScoreLabel(score: number): string {
  if (score >= 80) return "Excellent";
  if (score >= 60) return "Good";
  if (score >= 40) return "Needs Attention";
  return "At Risk";
}

function getWorkloadBadge(status: string): string {
  switch (status) {
    case "Healthy": return "bg-green-100 text-green-700";
    case "Underutilised": return "bg-yellow-100 text-yellow-700";
    case "Overloaded": return "bg-red-100 text-red-700";
    default: return "bg-gray-100 text-gray-700";
  }
}

/**
 * Dashboard card showing performance summary and linking to the full performance page.
 */
export function MyPerformanceCard() {
  const fetchPerformanceData = useCallback(async (): Promise<PerformanceStats> => {
    try {
      const dashboard = await api.get<PerformanceDashboard>("/performance/dashboard?period=monthly");
      
      return {
        overallScore: dashboard.overall_score,
        totalHoursThisMonth: dashboard.work_utilization.total_hours_logged,
        expectedHours: dashboard.work_utilization.expected_hours,
        workloadStatus: dashboard.work_utilization.workload_status,
        pendingActions: dashboard.next_actions.length,
        jiraCompletionRate: dashboard.combined_progress.jira.completion_rate,
        kpiProgress: dashboard.combined_progress.kpi.progress_percentage,
      };
    } catch {
      // Fallback to basic stats if performance API fails
      return {
        overallScore: 0,
        totalHoursThisMonth: 0,
        expectedHours: 160,
        workloadStatus: "Healthy",
        pendingActions: 0,
        jiraCompletionRate: 0,
        kpiProgress: 0,
      };
    }
  }, []);

  return (
    <DashboardSection<PerformanceStats>
      title="My Performance"
      fetchData={fetchPerformanceData}
      renderEmpty={() => (
        <div className="text-center py-4">
          <p className="text-gray-500 text-sm">No data this month yet.</p>
          <Link
            href="/performance"
            className="text-primary-600 hover:text-primary-700 text-sm font-medium mt-2 inline-block"
          >
            View Performance Details →
          </Link>
        </div>
      )}
      renderContent={(data) => (
        <div className="space-y-4">
          {/* Overall Score Circle */}
          <div className="flex items-center gap-4">
            <div className={`relative w-20 h-20 rounded-full border-4 ${
              data.overallScore >= 80 ? "border-green-500" :
              data.overallScore >= 60 ? "border-blue-500" :
              data.overallScore >= 40 ? "border-yellow-500" : "border-red-500"
            } flex items-center justify-center bg-white`}>
              <div className="text-center">
                <span className={`text-2xl font-bold ${getScoreColor(data.overallScore)}`}>
                  {Math.round(data.overallScore)}
                </span>
              </div>
            </div>
            <div>
              <p className={`font-semibold ${getScoreColor(data.overallScore)}`}>
                {getScoreLabel(data.overallScore)}
              </p>
              <p className="text-xs text-gray-500">Overall Score</p>
              <span className={`inline-block mt-1 px-2 py-0.5 text-xs rounded-full ${getWorkloadBadge(data.workloadStatus)}`}>
                {data.workloadStatus}
              </span>
            </div>
          </div>

          {/* Quick Stats */}
          <div className="grid grid-cols-3 gap-3 text-center">
            <div className="p-2 bg-gray-50 rounded-lg">
              <p className="text-lg font-bold text-navy-900">{data.totalHoursThisMonth.toFixed(0)}h</p>
              <p className="text-xs text-gray-500">Hours</p>
            </div>
            <div className="p-2 bg-gray-50 rounded-lg">
              <p className="text-lg font-bold text-navy-900">{data.jiraCompletionRate.toFixed(0)}%</p>
              <p className="text-xs text-gray-500">Jira</p>
            </div>
            <div className="p-2 bg-gray-50 rounded-lg">
              <p className="text-lg font-bold text-navy-900">{data.kpiProgress.toFixed(0)}%</p>
              <p className="text-xs text-gray-500">KPI</p>
            </div>
          </div>

          {/* Pending Actions Alert */}
          {data.pendingActions > 0 && (
            <div className="flex items-center gap-2 p-2 bg-yellow-50 border border-yellow-200 rounded-lg text-sm">
              <svg className="w-4 h-4 text-yellow-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 10V3L4 14h7v7l9-11h-7z" />
              </svg>
              <span className="text-yellow-800">{data.pendingActions} action{data.pendingActions > 1 ? "s" : ""} recommended</span>
            </div>
          )}

          {/* Link to full performance page */}
          <Link
            href="/performance"
            className="flex items-center justify-between px-4 py-3 bg-gradient-to-r from-primary-50 to-purple-50 rounded-lg border border-primary-100 hover:border-primary-200 hover:shadow-sm transition-all group"
          >
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-full bg-primary-100 flex items-center justify-center">
                <svg className="w-5 h-5 text-primary-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" />
                </svg>
              </div>
              <div>
                <p className="font-medium text-navy-900 group-hover:text-primary-700">
                  View Full Performance Dashboard
                </p>
                <p className="text-xs text-gray-500">
                  AI insights & recommendations
                </p>
              </div>
            </div>
            <svg className="w-5 h-5 text-gray-400 group-hover:text-primary-600 transition-colors" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
            </svg>
          </Link>
        </div>
      )}
    />
  );
}
