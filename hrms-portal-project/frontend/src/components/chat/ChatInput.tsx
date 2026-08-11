"use client";

import { useState, useCallback, type KeyboardEvent, type FormEvent } from "react";
import { Button } from "@/components/ui";

export interface ChatInputProps {
  onSend: (message: string) => void;
  disabled?: boolean;
  placeholder?: string;
}

/**
 * Chat input field with send button.
 * Supports Enter key to send (Shift+Enter for newline).
 * Disables input while AI is processing.
 */
export function ChatInput({
  onSend,
  disabled = false,
  placeholder = "Type your message...",
}: ChatInputProps) {
  const [value, setValue] = useState("");

  const handleSend = useCallback(() => {
    const trimmed = value.trim();
    if (!trimmed || disabled) return;
    onSend(trimmed);
    setValue("");
  }, [value, disabled, onSend]);

  const handleKeyDown = useCallback(
    (e: KeyboardEvent<HTMLTextAreaElement>) => {
      if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        handleSend();
      }
    },
    [handleSend]
  );

  const handleSubmit = useCallback(
    (e: FormEvent) => {
      e.preventDefault();
      handleSend();
    },
    [handleSend]
  );

  return (
    <form
      onSubmit={handleSubmit}
      className="flex gap-2 items-end"
      aria-label="Send a message"
    >
      <div className="flex-1">
        <label htmlFor="chat-message-input" className="sr-only">
          Chat message
        </label>
        <textarea
          id="chat-message-input"
          value={value}
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={placeholder}
          disabled={disabled}
          rows={1}
          maxLength={2000}
          className="block w-full resize-none rounded-md border border-gray-300 px-3 py-2 text-sm text-gray-900 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500 disabled:bg-gray-50 disabled:text-gray-500 disabled:cursor-not-allowed"
          aria-label="Chat message input"
        />
      </div>
      <Button
        type="submit"
        variant="primary"
        size="md"
        disabled={disabled || !value.trim()}
        aria-label="Send message"
      >
        Send
      </Button>
    </form>
  );
}
