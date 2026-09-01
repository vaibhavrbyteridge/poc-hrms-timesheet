"use client";

import { ChatInterface } from "@/components/chat";

/**
 * AI Chat page.
 *
 * Full-height chat surface backed by the existing ChatInterface component,
 * which talks to POST /api/chat/message and GET /api/chat/history.
 */
export default function ChatPage() {
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-bold text-gray-900 dark:text-white">AI Assistant</h1>
        <p className="text-sm text-gray-500 dark:text-gray-400">
          Ask about your tasks, meetings, emails, KPIs, utilisation, or log your work.
        </p>
      </div>

      {/* Chat container. Height is sized to the viewport minus the top bar and
          page padding so the message list scrolls and the input stays visible. */}
      <div className="app-card flex flex-col rounded-xl border border-gray-200 bg-white dark:border-navy-800 dark:bg-navy-900 h-[calc(100vh-13rem)] overflow-hidden">
        <ChatInterface />
      </div>
    </div>
  );
}
