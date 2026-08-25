"use client";

import { Card, CardHeader, CardContent } from "@/components/ui";
import type { AIFeedback } from "@/lib/types";

interface AIFeedbackCardProps {
  data: AIFeedback;
  isLoading?: boolean;
  isGenerated?: boolean;  // Whether AI feedback has been generated
}

export function AIFeedbackCard({ data, isLoading, isGenerated = false }: AIFeedbackCardProps) {
  if (isLoading) {
    return (
      <Card>
        <CardHeader>
          <div className="h-6 w-48 bg-gray-200 rounded animate-pulse" />
        </CardHeader>
        <CardContent>
          <div className="animate-pulse space-y-4">
            <div className="h-16 bg-gray-200 rounded" />
            <div className="h-24 bg-gray-200 rounded" />
            <div className="h-24 bg-gray-200 rounded" />
          </div>
        </CardContent>
      </Card>
    );
  }

  // Show empty state if AI feedback hasn't been generated yet
  if (!isGenerated) {
    return (
      <Card>
        <CardHeader className="bg-gradient-to-r from-gray-50 via-gray-50 to-gray-100">
          <div className="flex items-center gap-2">
            <div className="w-9 h-9 rounded-full bg-gray-200 flex items-center justify-center">
              <svg className="w-5 h-5 text-gray-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9.663 17h4.673M12 3v1m6.364 1.636l-.707.707M21 12h-1M4 12H3m3.343-5.657l-.707-.707m2.828 9.9a5 5 0 117.072 0l-.548.547A3.374 3.374 0 0014 18.469V19a2 2 0 11-4 0v-.531c0-.895-.356-1.754-.988-2.386l-.548-.547z" />
              </svg>
            </div>
            <div>
              <h2 className="text-lg font-semibold text-gray-400">AI Performance Feedback</h2>
              <p className="text-xs text-gray-400">Click &quot;Generate AI Feedback&quot; to get insights</p>
            </div>
          </div>
        </CardHeader>
        <CardContent className="space-y-5 pt-5">
          {/* Empty Summary */}
          <div className="p-4 bg-gray-50 rounded-lg border border-gray-200">
            <p className="text-gray-400 italic">No summary available. Generate AI feedback to see your performance analysis.</p>
          </div>

          {/* Empty Strengths */}
          <div>
            <h4 className="font-medium text-gray-400 mb-2 flex items-center gap-2">
              <svg className="w-4 h-4 text-gray-300" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
              </svg>
              What You&apos;re Doing Well
            </h4>
            <div className="pl-6 text-sm text-gray-400 italic">
              Generate AI feedback to see your strengths.
            </div>
          </div>

          {/* Empty Areas for Attention */}
          <div>
            <h4 className="font-medium text-gray-400 mb-2 flex items-center gap-2">
              <svg className="w-4 h-4 text-gray-300" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
              </svg>
              Areas Needing Attention
            </h4>
            <div className="pl-6 text-sm text-gray-400 italic">
              Generate AI feedback to identify areas for improvement.
            </div>
          </div>

          {/* Empty Recommended Actions */}
          <div className="p-4 bg-gray-50 rounded-lg border border-gray-200">
            <h4 className="font-medium text-gray-400 mb-2 flex items-center gap-2">
              <svg className="w-4 h-4 text-gray-300" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9.663 17h4.673M12 3v1m6.364 1.636l-.707.707M21 12h-1M4 12H3m3.343-5.657l-.707-.707m2.828 9.9a5 5 0 117.072 0l-.548.547A3.374 3.374 0 0014 18.469V19a2 2 0 11-4 0v-.531c0-.895-.356-1.754-.988-2.386l-.548-.547z" />
              </svg>
              Recommended Actions
            </h4>
            <div className="text-sm text-gray-400 italic">
              Generate AI feedback to get personalized recommendations.
            </div>
          </div>
        </CardContent>
      </Card>
    );
  }

  return (
    <Card>
      <CardHeader className="bg-gradient-to-r from-indigo-50 via-purple-50 to-pink-50">
        <div className="flex items-center gap-2">
          <div className="w-9 h-9 rounded-full bg-indigo-100 flex items-center justify-center">
            <svg className="w-5 h-5 text-indigo-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9.663 17h4.673M12 3v1m6.364 1.636l-.707.707M21 12h-1M4 12H3m3.343-5.657l-.707-.707m2.828 9.9a5 5 0 117.072 0l-.548.547A3.374 3.374 0 0014 18.469V19a2 2 0 11-4 0v-.531c0-.895-.356-1.754-.988-2.386l-.548-.547z" />
            </svg>
          </div>
          <div>
            <h2 className="text-lg font-semibold text-navy-900">AI Performance Feedback</h2>
            <p className="text-xs text-gray-500">Personalized insights from your work data</p>
          </div>
        </div>
      </CardHeader>
      <CardContent className="space-y-5 pt-5">
        {/* Summary */}
        <div className="p-4 bg-gradient-to-r from-blue-50 to-indigo-50 rounded-lg border border-blue-100">
          <p className="text-gray-800 font-medium">{data.summary}</p>
        </div>

        {/* Strengths */}
        {data.strengths.length > 0 && (
          <div>
            <h4 className="font-medium text-gray-700 mb-2 flex items-center gap-2">
              <svg className="w-4 h-4 text-green-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
              </svg>
              What You&apos;re Doing Well
            </h4>
            <ul className="space-y-1.5">
              {data.strengths.map((item, idx) => (
                <li key={idx} className="text-sm text-gray-600 flex items-start gap-2 pl-6">
                  <span className="text-green-400 mt-0.5">•</span>
                  {item}
                </li>
              ))}
            </ul>
          </div>
        )}

        {/* Areas for Attention */}
        {data.areas_for_attention.length > 0 && (
          <div>
            <h4 className="font-medium text-gray-700 mb-2 flex items-center gap-2">
              <svg className="w-4 h-4 text-yellow-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
              </svg>
              Areas Needing Attention
            </h4>
            <ul className="space-y-1.5">
              {data.areas_for_attention.map((item, idx) => (
                <li key={idx} className="text-sm text-gray-600 flex items-start gap-2 pl-6">
                  <span className="text-yellow-400 mt-0.5">•</span>
                  {item}
                </li>
              ))}
            </ul>
          </div>
        )}

        {/* Upcoming Risks */}
        {data.upcoming_risks.length > 0 && (
          <div>
            <h4 className="font-medium text-gray-700 mb-2 flex items-center gap-2">
              <svg className="w-4 h-4 text-red-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
              </svg>
              Upcoming Risks & Deadlines
            </h4>
            <ul className="space-y-1.5">
              {data.upcoming_risks.map((item, idx) => (
                <li key={idx} className="text-sm text-gray-600 flex items-start gap-2 pl-6">
                  <span className="text-red-400 mt-0.5">•</span>
                  {item}
                </li>
              ))}
            </ul>
          </div>
        )}

        {/* Recommended Actions */}
        {data.recommended_actions.length > 0 && (
          <div className="p-4 bg-gradient-to-r from-green-50 to-emerald-50 rounded-lg border border-green-100">
            <h4 className="font-medium text-gray-700 mb-2 flex items-center gap-2">
              <svg className="w-4 h-4 text-green-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9.663 17h4.673M12 3v1m6.364 1.636l-.707.707M21 12h-1M4 12H3m3.343-5.657l-.707-.707m2.828 9.9a5 5 0 117.072 0l-.548.547A3.374 3.374 0 0014 18.469V19a2 2 0 11-4 0v-.531c0-.895-.356-1.754-.988-2.386l-.548-.547z" />
              </svg>
              Recommended Actions
            </h4>
            <ol className="space-y-2">
              {data.recommended_actions.map((item, idx) => (
                <li key={idx} className="text-sm text-gray-700 flex items-start gap-2">
                  <span className="bg-green-600 text-white text-xs w-5 h-5 rounded-full flex items-center justify-center flex-shrink-0 mt-0.5">
                    {idx + 1}
                  </span>
                  {item}
                </li>
              ))}
            </ol>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
