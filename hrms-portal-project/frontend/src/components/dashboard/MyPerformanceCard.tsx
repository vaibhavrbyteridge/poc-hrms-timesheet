"use client";

import { useCallback } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import type { PaginatedResult, TimesheetEntry } from "@/lib/types";
import { DashboardSection } from "./DashboardSection";

interface PerformanceStats {
  totalHoursThisMonth: number;
  totalEntriesThisMonth: number;
  averageHoursPerDay: number;
  topProject: string | null;
}

function getCurrentMonthRange(): { start: string; end: string } {
  const now = new Date();
  const firstDay = new Date(now.getFullYear(), now.getMonth(), 1);
  const lastDay = new Date(now.getFullYear(), now.getMonth() + 1, 0);

  return {
    start: firstDay.toISOString().split("T")[0],
    end: lastDay.toISOString().split("T")[0],
  };
}

/**
 * Dashboard card showing performance summary and linking to the full performance page.
 */
export function MyPerformanceCard() {
  const fetchPerformanceData = useCallback(async (): Promise<PerformanceStats> => {
    const { start, end } = getCurrentMonthRange();
    const result = await api.get<PaginatedResult<TimesheetEntry>>(
      `/timesheets?start_date=${start}&end_date=${end}&page_size=50`
    );

    let totalHours = 0;
    const projectCounts: Record<string, number> = {};
    const uniqueDates = new Set<string>();

    for (const entry of result.items) {
      totalHours += entry.hours;
      uniqueDates.add(entry.entry_date);

      // Extract project from jira_ref (e.g., "HRMS-123" → "HRMS")
      const project = entry.jira_ref.split("-")[0];
      projectCounts[project] = (projectCounts[project] || 0) + entry.hours;
    }

    // Find top project by hours
    let topProject: string | null = null;
    let maxHours = 0;
    for (const [project, hours] of Object.entries(projectCounts)) {
      if (hours > maxHours) {
        maxHours = hours;
        topProject = project;
      }
    }

    const daysWorked = uniqueDates.size || 1;
    const averageHoursPerDay = totalHours / daysWorked;

    return {
      totalHoursThisMonth: totalHours,
      totalEntriesThisMonth: result.items.length,
      averageHoursPerDay,
      topProject,
    };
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
          {/* Stats grid */}
          <div className="grid grid-cols-2 gap-4">
            <div>
              <p className="text-xs text-gray-500 uppercase tracking-wide">Hours This Month</p>
              <p className="text-2xl font-bold text-navy-900">{data.totalHoursThisMonth.toFixed(1)}h</p>
            </div>
            <div>
              <p className="text-xs text-gray-500 uppercase tracking-wide">Avg Hours/Day</p>
              <p className="text-2xl font-bold text-navy-900">{data.averageHoursPerDay.toFixed(1)}h</p>
            </div>
          </div>

          {/* Additional info */}
          <div className="flex items-center justify-between text-sm">
            <span className="text-gray-600">
              {data.totalEntriesThisMonth} entries logged
            </span>
            {data.topProject && (
              <span className="text-gray-600">
                Top project: <span className="font-medium text-navy-900">{data.topProject}</span>
              </span>
            )}
          </div>

          {/* Progress bar */}
          <div>
            <div className="flex justify-between text-xs text-gray-500 mb-1">
              <span>Monthly Target</span>
              <span>{Math.min((data.totalHoursThisMonth / 160) * 100, 100).toFixed(0)}%</span>
            </div>
            <div className="w-full bg-gray-200 rounded-full h-2">
              <div
                className="bg-primary-600 h-2 rounded-full transition-all"
                style={{ width: `${Math.min((data.totalHoursThisMonth / 160) * 100, 100)}%` }}
              />
            </div>
            <p className="text-xs text-gray-400 mt-1">Based on 160h target</p>
          </div>

          {/* Link to full performance page */}
          <Link
            href="/performance"
            className="flex items-center justify-between px-4 py-3 bg-gradient-to-r from-primary-50 to-purple-50 rounded-lg border border-primary-100 hover:border-primary-200 hover:shadow-sm transition-all group"
          >
            <div className="flex items-center gap-3">
              <span className="text-2xl">📊</span>
              <div>
                <p className="font-medium text-navy-900 group-hover:text-primary-700">
                  View AI Performance Insights
                </p>
                <p className="text-xs text-gray-500">
                  Chat with AI to analyze your work patterns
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
