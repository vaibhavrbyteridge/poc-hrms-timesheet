'use client'

import { useRef, useEffect } from 'react'
import { formatDistanceToNow } from 'date-fns'
import AdaptiveCard from '@/components/AdaptiveCard'
import MarkdownMessage from '@/components/chat/MarkdownMessage'

interface Message {
  id: string
  sender_id: string
  content: string
  message_type: string
  metadata?: any
  created_at: string
}

interface ChatWindowProps {
  messages: Message[]
  currentUserId: string
  conversationId?: string
}

/**
 * Parse a timestamp string and ensure it's treated as UTC.
 * Handles formats: "2026-08-19T15:18:00Z", "2026-08-19T15:18:00", "2026-08-19T15:18:00.000"
 */
function parseTimestamp(timestamp: string): Date {
  if (!timestamp) return new Date()
  
  // If already has timezone indicator, parse directly
  if (timestamp.endsWith('Z') || timestamp.includes('+') || timestamp.includes('-')) {
    return new Date(timestamp)
  }
  
  // Otherwise, append Z to treat as UTC
  return new Date(timestamp + 'Z')
}

export default function ChatWindow({ messages, currentUserId, conversationId }: ChatWindowProps) {
  const messagesEndRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  if (messages.length === 0) {
    return (
      <div className="flex-1 flex items-center justify-center text-teams-text-secondary">
        <p>No messages yet. Start the conversation!</p>
      </div>
    )
  }

  // Messages come in descending order from API, reverse for display
  const sortedMessages = [...messages].reverse()

  return (
    <div className="flex-1 overflow-y-auto px-6 py-4 space-y-4">
      {sortedMessages.map((message) => {
        const isOwn = message.sender_id === currentUserId
        const isBot = message.sender_id === 'bot-001'
        const hasCard = message.message_type === 'adaptive_card' && message.metadata?.card
        const isFollowUp = message.message_type === 'follow_up'
        const isError = message.message_type === 'error'

        return (
          <div key={message.id} className={`flex ${isOwn ? 'justify-end' : 'justify-start'}`}>
            <div className={`max-w-[70%] ${isOwn ? 'items-end' : 'items-start'}`}>
              {/* Sender name */}
              {!isOwn && (
                <p className="text-xs text-teams-text-secondary mb-1 ml-1">
                  {isBot ? '🤖 Teams Bot' : message.sender_id}
                </p>
              )}

              {/* Message bubble */}
              <div
                className={`rounded-lg px-4 py-2 ${
                  isOwn
                    ? 'bg-teams-purple text-white'
                    : isError
                    ? 'bg-red-50 border border-red-200 text-red-700'
                    : isFollowUp
                    ? 'bg-blue-50 border border-blue-200 text-teams-text'
                    : isBot
                    ? 'bg-gray-100 border border-teams-border'
                    : 'bg-teams-hover text-teams-text'
                }`}
              >
                {hasCard ? (
                  <AdaptiveCard card={message.metadata.card} conversationId={conversationId} userId={currentUserId} />
                ) : isFollowUp ? (
                  <div className="flex items-start gap-2">
                    <span className="text-blue-500 text-sm mt-0.5">💬</span>
                    <MarkdownMessage content={message.content} className="italic" />
                  </div>
                ) : isError ? (
                  <div className="flex items-start gap-2">
                    <span className="text-red-500 text-sm mt-0.5">⚠️</span>
                    <p className="text-sm whitespace-pre-wrap">{message.content}</p>
                  </div>
                ) : isOwn ? (
                  // The user's own messages are plain text — never interpret
                  // them as Markdown.
                  <p className="text-sm whitespace-pre-wrap">{message.content}</p>
                ) : (
                  // Bot / other responses arrive as Markdown from the AI.
                  <MarkdownMessage content={message.content} />
                )}
              </div>

              {/* Timestamp */}
              <p className={`text-[10px] text-teams-text-secondary mt-1 ${isOwn ? 'text-right mr-1' : 'ml-1'}`}>
                {message.created_at &&
                  formatDistanceToNow(parseTimestamp(message.created_at), { addSuffix: true })}
                {message.message_type === 'bot_response' && ' · Bot'}
                {isFollowUp && ' · Follow-up'}
              </p>
            </div>
          </div>
        )
      })}
      <div ref={messagesEndRef} />
    </div>
  )
}
