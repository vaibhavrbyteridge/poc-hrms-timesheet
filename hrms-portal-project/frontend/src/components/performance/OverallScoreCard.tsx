"use client";

import { Card, CardContent } from "@/components/ui";
import type { ScoreBreakdown } from "@/lib/types";

interface OverallScoreCardProps {
  score: number;
  breakdown: ScoreBreakdown;
  isLoading?: boolean;
}

function getScoreColor(score: number): string {
  if (score >= 80) return "text-green-600";
  if (score >= 60) return "text-blue-600";
  if (score >= 40) return "text-yellow-600";
  return "text-red-600";
}

function getScoreGradient(score: number): string {
  if (score >= 80) return "from-green-500 to-emerald-600";
  if (score >= 60) return "from-blue-500 to-indigo-600";
  if (score >= 40) return "from-yellow-500 to-orange-600";
  return "from-red-500 to-rose-600";
}

function getScoreLabel(score: number): string {
  if (score >= 80) return "Excellent";
  if (score >= 60) return "Good";
  if (score >= 40) return "Needs Improvement";
  return "At Risk";
}

const breakdownItems = [
  { key: "timesheet_compliance", label: "Timesheet Compliance", max: 25 },
  { key: "jira_completion", label: "Jira Tasks", max: 25 },
  { key: "kpi_progress", label: "KPI Progress", max: 25 },
  { key: "work_consistency", label: "Work Consistency", max: 15 },
  { key: "manager_rating", label: "Manager Rating", max: 10 },
] as const;

export function OverallScoreCard({ score, breakdown, isLoading }: OverallScoreCardProps) {
  if (isLoading) {
    return (
      <Card>
        <CardContent className="py-8">
          <div className="animate-pulse space-y-4">
            <div className="h-24 w-24 bg-gray-200 rounded-full mx-auto" />
            <div className="h-4 bg-gray-200 rounded w-1/3 mx-auto" />
            <div className="space-y-2">
              {[1, 2, 3, 4, 5].map((i) => (
                <div key={i} className="h-3 bg-gray-200 rounded" />
              ))}
            </div>
          </div>
        </CardContent>
      </Card>
    );
  }

  return (
    <Card>
      <CardContent className="py-6">
        {/* Score Circle */}
        <div className="flex flex-col items-center mb-6">
          <div className={`relative w-28 h-28 rounded-full bg-gradient-to-br ${getScoreGradient(score)} p-1`}>
            <div className="w-full h-full rounded-full bg-white flex items-center justify-center">
              <div className="text-center">
                <span className={`text-3xl font-bold ${getScoreColor(score)}`}>
                  {Math.round(score)}
                </span>
                <span className="text-gray-400 text-sm">/100</span>
              </div>
            </div>
          </div>
          <span className={`mt-2 text-sm font-medium ${getScoreColor(score)}`}>
            {getScoreLabel(score)}
          </span>
          <h3 className="text-lg font-semibold text-navy-900 mt-1">Overall Performance</h3>
        </div>

        {/* Score Breakdown */}
        <div className="space-y-3">
          <h4 className="text-sm font-medium text-gray-500 uppercase tracking-wide">
            Score Breakdown
          </h4>
          {breakdownItems.map(({ key, label, max }) => {
            const value = breakdown[key] as number;
            const percentage = (value / max) * 100;
            return (
              <div key={key}>
                <div className="flex items-center justify-between text-sm mb-1">
                  <span className="flex items-center gap-1.5 text-gray-700">
                    {label}
                  </span>
                  <span className="text-gray-500">
                    {value.toFixed(1)}/{max}
                  </span>
                </div>
                <div className="w-full bg-gray-100 rounded-full h-2">
                  <div
                    className={`h-2 rounded-full transition-all duration-500 ${
                      percentage >= 80 ? "bg-green-500" :
                      percentage >= 60 ? "bg-blue-500" :
                      percentage >= 40 ? "bg-yellow-500" : "bg-red-500"
                    }`}
                    style={{ width: `${Math.min(percentage, 100)}%` }}
                  />
                </div>
              </div>
            );
          })}
        </div>
      </CardContent>
    </Card>
  );
}
