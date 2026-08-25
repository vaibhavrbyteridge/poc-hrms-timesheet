"use client";

import { Card, CardHeader, CardContent } from "@/components/ui";
import type { NextAction } from "@/lib/types";

interface NextActionsCardProps {
  actions: NextAction[];
  isLoading?: boolean;
  isGenerated?: boolean;  // Whether AI feedback has been generated
}

function getUrgencyStyles(urgency: string) {
  switch (urgency) {
    case "critical":
      return { bg: "bg-red-50 border-red-200", badge: "bg-red-500 text-white", indicator: "bg-red-500" };
    case "high":
      return { bg: "bg-orange-50 border-orange-200", badge: "bg-orange-500 text-white", indicator: "bg-orange-500" };
    case "medium":
      return { bg: "bg-yellow-50 border-yellow-200", badge: "bg-yellow-500 text-white", indicator: "bg-yellow-500" };
    default:
      return { bg: "bg-green-50 border-green-200", badge: "bg-green-500 text-white", indicator: "bg-green-500" };
  }
}

function getCategoryLabel(category: string) {
  switch (category) {
    case "jira": return "Jira";
    case "timesheet": return "Timesheet";
    case "kpi": return "KPI";
    case "workload": return "Workload";
    default: return "Task";
  }
}

export function NextActionsCard({ actions, isLoading, isGenerated = false }: NextActionsCardProps) {
  if (isLoading) {
    return (
      <Card>
        <CardHeader>
          <div className="h-6 w-64 bg-gray-200 rounded animate-pulse" />
        </CardHeader>
        <CardContent>
          <div className="animate-pulse space-y-3">
            {[1, 2, 3].map((i) => (
              <div key={i} className="h-20 bg-gray-200 rounded" />
            ))}
          </div>
        </CardContent>
      </Card>
    );
  }

  // Show empty state if AI feedback hasn't been generated yet
  if (!isGenerated) {
    return (
      <Card className="border-2 border-gray-200">
        <CardHeader className="bg-gradient-to-r from-gray-50 via-gray-50 to-gray-100">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-full bg-gray-200 flex items-center justify-center">
              <svg className="w-5 h-5 text-gray-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2m-6 9l2 2 4-4" />
              </svg>
            </div>
            <div>
              <h2 className="text-xl font-bold text-gray-400">What Should I Do Next?</h2>
              <p className="text-sm text-gray-400">Click &quot;Generate AI Feedback&quot; to get AI-prioritized tasks</p>
            </div>
          </div>
        </CardHeader>
        <CardContent className="pt-4">
          <div className="text-center py-12">
            <div className="w-20 h-20 mx-auto mb-4 rounded-full bg-gray-100 flex items-center justify-center">
              <svg className="w-10 h-10 text-gray-300" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9.663 17h4.673M12 3v1m6.364 1.636l-.707.707M21 12h-1M4 12H3m3.343-5.657l-.707-.707m2.828 9.9a5 5 0 117.072 0l-.548.547A3.374 3.374 0 0014 18.469V19a2 2 0 11-4 0v-.531c0-.895-.356-1.754-.988-2.386l-.548-.547z" />
              </svg>
            </div>
            <p className="text-gray-500 font-medium mb-1">AI Recommendations Not Generated</p>
            <p className="text-sm text-gray-400">Use the &quot;Generate AI Feedback&quot; button above to get personalized action items.</p>
          </div>
        </CardContent>
      </Card>
    );
  }

  return (
    <Card className="border-2 border-primary-200">
      <CardHeader className="bg-gradient-to-r from-primary-50 via-blue-50 to-indigo-50">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-full bg-primary-100 flex items-center justify-center">
            <svg className="w-5 h-5 text-primary-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2m-6 9l2 2 4-4" />
            </svg>
          </div>
          <div>
            <h2 className="text-xl font-bold text-navy-900">What Should I Do Next?</h2>
            <p className="text-sm text-gray-600">AI-prioritized tasks based on your current workload</p>
          </div>
        </div>
      </CardHeader>
      <CardContent className="pt-4">
        {actions.length === 0 ? (
          <div className="text-center py-8">
            <div className="w-16 h-16 mx-auto mb-3 rounded-full bg-green-100 flex items-center justify-center">
              <svg className="w-8 h-8 text-green-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
              </svg>
            </div>
            <p className="text-gray-600 font-medium">You&apos;re all caught up!</p>
            <p className="text-sm text-gray-400">No urgent actions needed right now.</p>
          </div>
        ) : (
          <div className="space-y-3">
            {actions.map((action, idx) => {
              const styles = getUrgencyStyles(action.urgency);
              return (
                <div
                  key={idx}
                  className={`p-4 rounded-lg border ${styles.bg} transition-all hover:shadow-md`}
                >
                  <div className="flex items-start gap-3">
                    {/* Priority Number */}
                    <div className={`w-8 h-8 rounded-full ${styles.badge} flex items-center justify-center flex-shrink-0 font-bold text-sm`}>
                      {action.priority}
                    </div>

                    <div className="flex-1 min-w-0">
                      {/* Title Row */}
                      <div className="flex items-center gap-2 flex-wrap mb-1">
                        <span className="text-xs px-2 py-0.5 bg-gray-200 text-gray-700 rounded">{getCategoryLabel(action.category)}</span>
                        <h3 className="font-semibold text-navy-900">{action.title}</h3>
                        <span className={`px-2 py-0.5 text-xs rounded-full ${styles.badge}`}>
                          {action.urgency}
                        </span>
                      </div>

                      {/* Description */}
                      <p className="text-sm text-gray-600 mb-2">{action.description}</p>

                      {/* Due Info */}
                      {action.due_info && (
                        <div className="flex items-center gap-1 text-xs text-gray-500">
                          <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
                          </svg>
                          <span>{action.due_info}</span>
                        </div>
                      )}
                    </div>

                    {/* Urgency Indicator */}
                    <div className={`w-3 h-3 rounded-full ${styles.indicator} flex-shrink-0`} />
                  </div>
                </div>
              );
            })}
          </div>
        )}

        {/* Quick Legend */}
        <div className="mt-4 pt-4 border-t border-gray-100">
          <div className="flex flex-wrap gap-4 text-xs text-gray-500">
            <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-full bg-red-500"></span> Critical</span>
            <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-full bg-orange-500"></span> High</span>
            <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-full bg-yellow-500"></span> Medium</span>
            <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-full bg-green-500"></span> Low</span>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
