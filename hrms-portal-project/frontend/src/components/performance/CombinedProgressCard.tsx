"use client";

import { Card, CardHeader, CardContent } from "@/components/ui";
import type { CombinedProgress } from "@/lib/types";

interface CombinedProgressCardProps {
  data: CombinedProgress;
  isLoading?: boolean;
}

function getStatusBadge(status: string) {
  const styles: Record<string, string> = {
    "On Track": "bg-green-100 text-green-700",
    "At Risk": "bg-yellow-100 text-yellow-700",
    "Behind": "bg-red-100 text-red-700",
    "Overdue": "bg-red-100 text-red-700",
    "Needs Attention": "bg-orange-100 text-orange-700",
  };
  return styles[status] || "bg-gray-100 text-gray-700";
}

function getStatusIcon(status: string) {
  const icons: Record<string, { color: string; icon: JSX.Element }> = {
    "On Track": { 
      color: "text-green-600", 
      icon: <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" /></svg>
    },
    "At Risk": { 
      color: "text-yellow-600", 
      icon: <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" /></svg>
    },
    "Behind": { 
      color: "text-red-600", 
      icon: <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" /></svg>
    },
    "Overdue": { 
      color: "text-red-600", 
      icon: <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" /></svg>
    },
    "Needs Attention": { 
      color: "text-orange-600", 
      icon: <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 10V3L4 14h7v7l9-11h-7z" /></svg>
    },
  };
  return icons[status] || { color: "text-gray-600", icon: <span>?</span> };
}

export function CombinedProgressCard({ data, isLoading }: CombinedProgressCardProps) {
  if (isLoading) {
    return (
      <Card>
        <CardHeader>
          <div className="h-6 w-48 bg-gray-200 rounded animate-pulse" />
        </CardHeader>
        <CardContent>
          <div className="animate-pulse space-y-4">
            <div className="h-24 bg-gray-200 rounded" />
            <div className="h-24 bg-gray-200 rounded" />
          </div>
        </CardContent>
      </Card>
    );
  }

  const { jira, kpi } = data;

  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between">
        <div>
          <h2 className="text-lg font-semibold text-navy-900">KRA, KPI & Jira Progress</h2>
          <p className="text-xs text-gray-500">Combined performance metrics</p>
        </div>
        <span className={`px-3 py-1 rounded-full text-sm font-medium flex items-center gap-1 ${getStatusBadge(data.overall_status)}`}>
          <span className={getStatusIcon(data.overall_status).color}>{getStatusIcon(data.overall_status).icon}</span> {data.overall_status}
        </span>
      </CardHeader>
      <CardContent className="space-y-6">
        {/* Jira Tasks Section */}
        <div className="p-4 bg-blue-50 rounded-lg border border-blue-100">
          <div className="flex items-center justify-between mb-3">
            <h3 className="font-medium text-navy-900 flex items-center gap-2">
              Jira Tasks
            </h3>
            <span className={`px-2 py-0.5 rounded text-xs font-medium ${getStatusBadge(jira.status)}`}>
              {jira.status}
            </span>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-3">
            <div className="text-center">
              <p className="text-xl font-bold text-navy-900">{jira.tasks_assigned}</p>
              <p className="text-xs text-gray-500">Assigned</p>
            </div>
            <div className="text-center">
              <p className="text-xl font-bold text-green-600">{jira.tasks_completed}</p>
              <p className="text-xs text-gray-500">Completed</p>
            </div>
            <div className="text-center">
              <p className="text-xl font-bold text-navy-900">{jira.completion_rate.toFixed(0)}%</p>
              <p className="text-xs text-gray-500">Completion</p>
            </div>
            <div className="text-center">
              <p className="text-xl font-bold text-navy-900">{jira.story_points_completed}/{jira.story_points_total}</p>
              <p className="text-xs text-gray-500">Story Points</p>
            </div>
          </div>
          {/* Progress bar */}
          <div className="w-full bg-blue-200 rounded-full h-2">
            <div
              className="bg-blue-600 h-2 rounded-full transition-all duration-500"
              style={{ width: `${Math.min(jira.completion_rate, 100)}%` }}
            />
          </div>
          {jira.ai_recommendation && (
            <div className="mt-3 p-2 bg-yellow-50 border border-yellow-200 rounded text-sm text-yellow-800">
              <span className="font-medium">Tip:</span> {jira.ai_recommendation}
            </div>
          )}
        </div>

        {/* KPI Section */}
        <div className="p-4 bg-purple-50 rounded-lg border border-purple-100">
          <div className="flex items-center justify-between mb-3">
            <h3 className="font-medium text-navy-900 flex items-center gap-2">
              KPI/KRA Progress
            </h3>
            <span className={`px-2 py-0.5 rounded text-xs font-medium ${getStatusBadge(kpi.status)}`}>
              {kpi.status}
            </span>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-3">
            <div className="text-center">
              <p className="text-xl font-bold text-navy-900">{kpi.total_kpis}</p>
              <p className="text-xs text-gray-500">Total KPIs</p>
            </div>
            <div className="text-center">
              <p className="text-xl font-bold text-green-600">{kpi.completed_kpis}</p>
              <p className="text-xs text-gray-500">Completed</p>
            </div>
            <div className="text-center">
              <p className="text-xl font-bold text-navy-900">{kpi.mandatory_completed}/{kpi.mandatory_total}</p>
              <p className="text-xs text-gray-500">Mandatory</p>
            </div>
            <div className="text-center">
              <p className={`text-xl font-bold ${kpi.days_remaining <= 14 ? "text-red-600" : "text-navy-900"}`}>
                {kpi.days_remaining}
              </p>
              <p className="text-xs text-gray-500">Days Left</p>
            </div>
          </div>
          {/* Progress bar */}
          <div className="w-full bg-purple-200 rounded-full h-2 mb-2">
            <div
              className="bg-purple-600 h-2 rounded-full transition-all duration-500"
              style={{ width: `${Math.min(kpi.progress_percentage, 100)}%` }}
            />
          </div>
          <div className="flex justify-between text-xs text-gray-500">
            <span>{kpi.progress_percentage.toFixed(0)}% complete</span>
            {kpi.deadline && <span>Deadline: {new Date(kpi.deadline).toLocaleDateString()}</span>}
          </div>
          {kpi.ai_recommendation && (
            <div className="mt-3 p-2 bg-yellow-50 border border-yellow-200 rounded text-sm text-yellow-800">
              <span className="font-medium">Tip:</span> {kpi.ai_recommendation}
            </div>
          )}
        </div>

        {/* AI Recommendations */}
        {data.ai_recommendations.length > 0 && (
          <div className="p-4 bg-gradient-to-r from-indigo-50 to-purple-50 rounded-lg border border-indigo-100">
            <h4 className="font-medium text-navy-900 mb-2 flex items-center gap-2">
              AI Recommendations
            </h4>
            <ul className="space-y-2">
              {data.ai_recommendations.map((rec, idx) => (
                <li key={idx} className="text-sm text-gray-700 flex items-start gap-2">
                  <span className="text-indigo-500">→</span>
                  {rec}
                </li>
              ))}
            </ul>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
