"use client";

import { useState, useCallback, useEffect } from "react";
import { api } from "@/lib/api";
import type {
  ConversationMessage,
  ChatResponse,
  SuggestionCard as SuggestionCardType,
} from "@/lib/types";
import { MessageList } from "./MessageList";
import { ChatInput } from "./ChatInput";

/**
 * Main chat interface container.
 * Manages conversation state, API calls, and the approve/reject flow.
 * Wires to POST /api/chat/message and GET /api/chat/history.
 * Validates: Requirements 17.3, 17.4
 */
export function ChatInterface() {
  const [messages, setMessages] = useState<ConversationMessage[]>([]);
  const [suggestions, setSuggestions] = useState<SuggestionCardType[]>([]);
  const [isTyping, setIsTyping] = useState(false);
  const [isLoadingHistory, setIsLoadingHistory] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [suggestionsDisabled, setSuggestionsDisabled] = useState(false);

  // Load chat history on mount
  useEffect(() => {
    async function loadHistory() {
      try {
        const history = await api.get<ConversationMessage[]>(
          "/chat/history?limit=20"
        );
        setMessages(history);
      } catch {
        // Silently fail — user can still start a new conversation
      } finally {
        setIsLoadingHistory(false);
      }
    }
    loadHistory();
  }, []);

  /**
   * Send a message to the AI and handle the response.
   */
  const handleSend = useCallback(async (message: string) => {
    setError(null);
    setSuggestions([]);
    setSuggestionsDisabled(false);

    // Optimistically add the user message to the list
    const userMessage: ConversationMessage = {
      id: `temp-${Date.now()}`,
      user_id: "",
      role: "user",
      content: message,
      timestamp: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, userMessage]);

    // Show typing indicator while AI processes
    setIsTyping(true);

    try {
      const response = await api.post<ChatResponse>("/chat/message", {
        message,
        source: "web",
      });

      // Add the assistant reply to messages
      const assistantMessage: ConversationMessage = {
        id: `temp-${Date.now()}-reply`,
        user_id: "",
        role: "assistant",
        content: response.reply,
        timestamp: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, assistantMessage]);

      // Display suggestions (up to 5) if provided
      if (response.suggestions && response.suggestions.length > 0) {
        setSuggestions(response.suggestions.slice(0, 5));
      }

      // If there's a follow-up question, add it as a separate assistant message
      if (response.follow_up) {
        const followUpMessage: ConversationMessage = {
          id: `temp-${Date.now()}-followup`,
          user_id: "",
          role: "assistant",
          content: response.follow_up,
          timestamp: new Date().toISOString(),
        };
        setMessages((prev) => [...prev, followUpMessage]);
      }
    } catch (err) {
      const errorMessage =
        err instanceof Error ? err.message : "Failed to send message. Please try again.";
      setError(errorMessage);
    } finally {
      setIsTyping(false);
    }
  }, []);

  /**
   * Approve a suggestion — sends confirmation to persist the entry.
   */
  const handleApproveSuggestion = useCallback(
    async (suggestion: SuggestionCardType) => {
      setSuggestionsDisabled(true);
      setError(null);

      try {
        const response = await api.post<ChatResponse>("/chat/message", {
          message: `Approve suggestion: ${suggestion.id}`,
          source: "web",
        });

        // Add confirmation message from the assistant
        const confirmMessage: ConversationMessage = {
          id: `temp-${Date.now()}-confirm`,
          user_id: "",
          role: "assistant",
          content: response.reply || `✓ Entry approved: ${suggestion.description} (${suggestion.hours}h)`,
          timestamp: new Date().toISOString(),
        };
        setMessages((prev) => [...prev, confirmMessage]);

        // Remove the approved suggestion from the list
        setSuggestions((prev) => prev.filter((s) => s.id !== suggestion.id));
      } catch (err) {
        const errorMessage =
          err instanceof Error ? err.message : "Failed to approve suggestion.";
        setError(errorMessage);
        setSuggestionsDisabled(false);
      }
    },
    []
  );

  /**
   * Reject a suggestion — sends rejection to discard.
   */
  const handleRejectSuggestion = useCallback(
    async (suggestion: SuggestionCardType) => {
      setSuggestionsDisabled(true);
      setError(null);

      try {
        const response = await api.post<ChatResponse>("/chat/message", {
          message: `Reject suggestion: ${suggestion.id}`,
          source: "web",
        });

        // Add rejection message from the assistant
        const rejectMessage: ConversationMessage = {
          id: `temp-${Date.now()}-reject`,
          user_id: "",
          role: "assistant",
          content: response.reply || `✗ Suggestion rejected: ${suggestion.description}`,
          timestamp: new Date().toISOString(),
        };
        setMessages((prev) => [...prev, rejectMessage]);

        // Remove the rejected suggestion from the list
        setSuggestions((prev) => prev.filter((s) => s.id !== suggestion.id));
      } catch (err) {
        const errorMessage =
          err instanceof Error ? err.message : "Failed to reject suggestion.";
        setError(errorMessage);
        setSuggestionsDisabled(false);
      }
    },
    []
  );

  if (isLoadingHistory) {
    return (
      <div className="flex items-center justify-center h-full" role="status" aria-live="polite">
        <p className="text-gray-500 text-sm animate-pulse">Loading chat history...</p>
      </div>
    );
  }

  return (
    <div className="flex flex-col h-full">
      {/* Message list area */}
      <div className="flex-1 overflow-y-auto px-3 sm:px-6">
        <MessageList
          messages={messages}
          isTyping={isTyping}
          suggestions={suggestions}
          onApproveSuggestion={handleApproveSuggestion}
          onRejectSuggestion={handleRejectSuggestion}
          suggestionsDisabled={suggestionsDisabled}
        />
      </div>

      {/* Error display */}
      {error && (
        <div
          className="mx-3 sm:mx-6 mb-2 px-3 py-2 bg-red-50 border border-red-200 rounded-md text-sm text-red-700"
          role="alert"
        >
          {error}
        </div>
      )}

      {/* Input area */}
      <div className="border-t border-gray-200 px-3 sm:px-6 py-4">
        <ChatInput onSend={handleSend} disabled={isTyping} />
      </div>
    </div>
  );
}
