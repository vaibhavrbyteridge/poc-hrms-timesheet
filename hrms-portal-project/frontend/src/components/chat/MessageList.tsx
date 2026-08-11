"use client";

import { useEffect, useRef } from "react";
import type { ConversationMessage, SuggestionCard as SuggestionCardType } from "@/lib/types";
import { SuggestionCard } from "./SuggestionCard";
import { TypingIndicator } from "./TypingIndicator";

export interface MessageListProps {
  messages: ConversationMessage[];
  isTyping: boolean;
  /** Suggestions attached to the most recent assistant message */
  suggestions: SuggestionCardType[];
  onApproveSuggestion: (suggestion: SuggestionCardType) => void;
  onRejectSuggestion: (suggestion: SuggestionCardType) => void;
  suggestionsDisabled?: boolean;
}

/**
 * Renders the chat message history with auto-scroll to newest messages.
 * Displays user messages on the right, assistant messages on the left.
 * Shows up to 5 suggestion cards after the latest assistant message.
 */
export function MessageList({
  messages,
  isTyping,
  suggestions,
  onApproveSuggestion,
  onRejectSuggestion,
  suggestionsDisabled = false,
}: MessageListProps) {
  const bottomRef = useRef<HTMLDivElement>(null);

  // Auto-scroll to bottom when messages change or typing indicator appears
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isTyping, suggestions]);

  if (messages.length === 0 && !isTyping) {
    return (
      <div className="flex items-center justify-center h-full">
        <p className="text-gray-500 text-sm text-center px-4">
          Start a conversation with the AI assistant. Ask questions like
          &quot;What did I do today?&quot; to get timesheet suggestions.
        </p>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-3 py-4" role="log" aria-label="Chat messages" aria-live="polite">
      {messages.map((msg) => (
        <div
          key={msg.id}
          className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}
        >
          <div
            className={`max-w-[80%] rounded-lg px-4 py-2 text-sm whitespace-pre-wrap ${
              msg.role === "user"
                ? "bg-primary-600 text-white"
                : "bg-gray-100 text-gray-800"
            }`}
            aria-label={`${msg.role === "user" ? "You" : "AI assistant"}: ${msg.content}`}
          >
            {msg.content}
          </div>
        </div>
      ))}

      {/* Show suggestions (up to 5) after the last assistant message */}
      {suggestions.length > 0 && (
        <div className="flex justify-start">
          <div className="max-w-[80%] space-y-2">
            <p className="text-xs text-gray-500 font-medium px-1">
              Suggested actions ({Math.min(suggestions.length, 5)}):
            </p>
            {suggestions.slice(0, 5).map((suggestion) => (
              <SuggestionCard
                key={suggestion.id}
                suggestion={suggestion}
                onApprove={onApproveSuggestion}
                onReject={onRejectSuggestion}
                disabled={suggestionsDisabled}
              />
            ))}
          </div>
        </div>
      )}

      {/* Typing indicator (Req 17.3) */}
      {isTyping && (
        <div className="flex justify-start">
          <div className="bg-gray-100 rounded-lg">
            <TypingIndicator />
          </div>
        </div>
      )}

      <div ref={bottomRef} />
    </div>
  );
}
