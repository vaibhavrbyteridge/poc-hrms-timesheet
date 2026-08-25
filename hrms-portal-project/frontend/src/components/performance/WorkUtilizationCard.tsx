"use client";

import { Card, CardHeader, CardContent } from "@/components/ui";
import type { WorkUtilization } from "@/lib/types";

interface WorkUtilizationCardProps {
  data: WorkUtilization;
  isLoading?: boolean;
}

function getStatusColor(status: string): string {
  switch (status) {
    case "Healthy": return "bg-green-100 text-green-700";
    case "Underutilised": return "bg-yellow-100 text-yellow-700";
    case "Overloaded": return "bg-red-100 text-red-700";
    default: return "bg-gray-100 text-gray-700";
  }
}

function getStatusIcon(status: string): { color: string; bg: string } {
  switch (status) {
    case "Healthy": return { color: "text-green-600", bg: "bg-green-500" };
    case "Underutilised": return { color: "text-yellow-600", bg: "bg-yellow-500" };
    case "Overloaded": return { color: "text-red-600", bg: "bg-red-500" };
    default: return { color: "text-gray-600", bg: "bg-gray-500" };
  }
}

export function WorkUtilizationCard({ data, isLoading }: WorkUtilizationCardProps) {
  if (isLoading) {
    return (
      <Card>
        <CardHeader>
          <div className="h-6 w-48 bg-gray-200 rounded animate-pulse" />
        </CardHeader>
        <CardContent>
          <div className="animate-pulse space-y-4">
            <div className="grid grid-cols-2 gap-4">
              {[1, 2, 3, 4].map((i) => (
                <div key={i} className="h-20 bg-gray-200 rounded" />
              ))}
            </div>
          </div>
        </CardContent>
      </Card>
    );
  }

  const utilizationPct = data.expected_hours > 0 
    ? (data.total_hours_logged / data.expected_hours) * 100 
    : 0;

  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between">
        <div>
          <h2 className="text-lg font-semibold text-navy-900">Work & Utilisation</h2>
          <p className="text-xs text-gray-500">Hours logged vs expected</p>
        </div>
        <span className={`px-3 py-1 rounded-full text-sm font-medium flex items-center gap-1.5 ${getStatusColor(data.workload_status)}`}>
          <span className={`w-2 h-2 rounded-full ${getStatusIcon(data.workload_status).bg}`}></span>
          {data.workload_status}
        </span>
      </CardHeader>
      <CardContent>
        {/* Main Metrics */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
          <div className="text-center p-3 bg-gray-50 rounded-lg">
            <p className="text-2xl font-bold text-navy-900">{data.total_hours_logged}h</p>
            <p className="text-xs text-gray-500">Total Logged</p>
          </div>
          <div className="text-center p-3 bg-gray-50 rounded-lg">
            <p className="text-2xl font-bold text-gray-600">{data.expected_hours}h</p>
            <p className="text-xs text-gray-500">Expected</p>
          </div>
          <div className="text-center p-3 bg-gray-50 rounded-lg">
            <p className="text-2xl font-bold text-navy-900">{data.average_hours_per_day}h</p>
            <p className="text-xs text-gray-500">Avg/Day</p>
          </div>
          <div className="text-center p-3 bg-gray-50 rounded-lg">
            <p className="text-2xl font-bold text-navy-900">{data.days_worked}</p>
            <p className="text-xs text-gray-500">Days Worked</p>
          </div>
        </div>

        {/* Utilization Progress Bar */}
        <div className="mb-6">
          <div className="flex justify-between text-sm mb-2">
            <span className="text-gray-600">Utilization</span>
            <span className={`font-medium ${
              utilizationPct >= 90 ? "text-green-600" :
              utilizationPct >= 70 ? "text-blue-600" :
              utilizationPct >= 50 ? "text-yellow-600" : "text-red-600"
            }`}>
              {utilizationPct.toFixed(0)}%
            </span>
          </div>
          <div className="w-full bg-gray-200 rounded-full h-3">
            <div
              className={`h-3 rounded-full transition-all duration-500 ${
                utilizationPct >= 90 ? "bg-green-500" :
                utilizationPct >= 70 ? "bg-blue-500" :
                utilizationPct >= 50 ? "bg-yellow-500" : "bg-red-500"
              }`}
              style={{ width: `${Math.min(utilizationPct, 100)}%` }}
            />
          </div>
        </div>

        {/* Underutilized/Overworked Days */}
        <div className="grid grid-cols-2 gap-4 mb-6">
          <div className={`p-3 rounded-lg border ${
            data.underutilized_days > 2 ? "bg-yellow-50 border-yellow-200" : "bg-gray-50 border-gray-200"
          }`}>
            <div className="flex items-center gap-2">
              <svg className="w-5 h-5 text-yellow-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 17h8m0 0V9m0 8l-8-8-4 4-6-6" />
              </svg>
              <div>
                <p className="text-xl font-bold text-navy-900">{data.underutilized_days}</p>
                <p className="text-xs text-gray-500">Underutilised Days</p>
                <p className="text-xs text-gray-400">({"<"}6h logged)</p>
              </div>
            </div>
          </div>
          <div className={`p-3 rounded-lg border ${
            data.overworked_days > 2 ? "bg-red-50 border-red-200" : "bg-gray-50 border-gray-200"
          }`}>
            <div className="flex items-center gap-2">
              <svg className="w-5 h-5 text-red-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 7h8m0 0v8m0-8l-8 8-4-4-6 6" />
              </svg>
              <div>
                <p className="text-xl font-bold text-navy-900">{data.overworked_days}</p>
                <p className="text-xs text-gray-500">Overworked Days</p>
                <p className="text-xs text-gray-400">({">"}10h logged)</p>
              </div>
            </div>
          </div>
        </div>

        {/* Weekly Trend */}
        {data.weekly_trend.length > 0 && (
          <div>
            <h4 className="text-sm font-medium text-gray-500 mb-3">Weekly Trend</h4>
            <div className="flex items-end gap-2 h-32">
              {data.weekly_trend.map((week, idx) => {
                const maxHours = Math.max(...data.weekly_trend.map((w) => w.hours), week.target);
                const height = (week.hours / maxHours) * 100;
                const isOnTarget = week.hours >= week.target * 0.9;
                return (
                  <div key={idx} className="flex-1 flex flex-col items-center">
                    <div className="relative w-full">
                      <div
                        className={`w-full rounded-t transition-all hover:opacity-80 ${
                          isOnTarget ? "bg-green-500" : "bg-yellow-500"
                        }`}
                        style={{ height: `${Math.max(height, 8)}px` }}
                        title={`${week.week_label}: ${week.hours}h (target: ${week.target}h)`}
                      />
                      {/* Target line */}
                      <div 
                        className="absolute left-0 right-0 border-t-2 border-dashed border-gray-300"
                        style={{ bottom: `${(week.target / maxHours) * 100}%` }}
                      />
                    </div>
                    <span className="text-xs text-gray-500 mt-2">{week.week_label}</span>
                    <span className="text-xs font-medium text-gray-700">{week.hours}h</span>
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
