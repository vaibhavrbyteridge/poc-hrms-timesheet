"use client";

/**
 * Animated typing indicator displayed while the AI is processing a message.
 * Shows three bouncing dots to indicate the assistant is "thinking".
 * Validates: Requirement 17.3
 */
export function TypingIndicator() {
  return (
    <div
      className="flex items-center gap-1 px-4 py-3"
      role="status"
      aria-live="polite"
      aria-label="AI is typing"
    >
      <div className="flex items-center gap-1">
        <span
          className="w-2 h-2 bg-gray-400 rounded-full animate-bounce"
          style={{ animationDelay: "0ms", animationDuration: "1s" }}
        />
        <span
          className="w-2 h-2 bg-gray-400 rounded-full animate-bounce"
          style={{ animationDelay: "150ms", animationDuration: "1s" }}
        />
        <span
          className="w-2 h-2 bg-gray-400 rounded-full animate-bounce"
          style={{ animationDelay: "300ms", animationDuration: "1s" }}
        />
      </div>
      <span className="sr-only">AI assistant is typing...</span>
    </div>
  );
}
