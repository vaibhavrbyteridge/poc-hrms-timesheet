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

/** Short initials for an avatar fallback (e.g. "Vaibhav & Bob" -> "VB"). */
function initials(name: string): string {
  const words = name.replace(/[^a-zA-Z0-9 ]/g, ' ').trim().split(/\s+/).filter(Boolean)
  if (words.length === 0) return '?'
  if (words.length === 1) return words[0].slice(0, 2).toUpperCase()
  return (words[0][0] + words[words.length - 1][0]).toUpperCase()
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

  // Messages come in descending order from API, reverse for display (oldest → newest).
  const sortedMessages = [...messages].reverse()

  return (
    <div className="flex-1 overflow-y-auto px-6 py-4">
      {sortedMessages.map((message, idx) => {
        const isOwn = message.sender_id === currentUserId
        const isBot = message.sender_id === 'bot-001'
        const hasCard = message.message_type === 'adaptive_card' && message.metadata?.card
        const isFollowUp = message.message_type === 'follow_up'
        const isError = message.message_type === 'error'

        // Group consecutive messages from the same sender: only the FIRST in a
        // run shows the avatar + name; the rest tighten up beneath it.
        const prev = sortedMessages[idx - 1]
        const isFirstInGroup = !prev || prev.sender_id !== message.sender_id
        const senderName = isBot ? 'Teams Bot' : message.sender_id

        return (
          <div
            key={message.id}
            className={`msg-enter group flex ${isOwn ? 'justify-end' : 'justify-start'} ${
              isFirstInGroup ? 'mt-4 first:mt-0' : 'mt-1'
            }`}
          >
            <div className={`flex max-w-[75%] gap-2 ${isOwn ? 'flex-row-reverse' : 'flex-row'}`}>
              {/* Avatar (only for others, only first in a group; spacer keeps alignment otherwise) */}
              {!isOwn && (
                <div className="w-8 shrink-0">
                  {isFirstInGroup && (
                    <div
                      className={`flex h-8 w-8 items-center justify-center rounded-full text-xs font-semibold text-white ${
                        isBot ? 'bg-teams-purple' : 'bg-teams-purple-light'
                      }`}
                      title={senderName}
                    >
                      {isBot ? '🤖' : initials(senderName)}
                    </div>
                  )}
                </div>
              )}

              <div className={`flex min-w-0 flex-col ${isOwn ? 'items-end' : 'items-start'}`}>
                {/* Sender name — once per group */}
                {!isOwn && isFirstInGroup && (
                  <p className="mb-1 ml-1 text-xs font-medium text-teams-text-secondary">{senderName}</p>
                )}

                {/* Message bubble */}
                <div
                  className={`px-4 py-2.5 shadow-sm ${
                    // Rounded with a subtle tail on the sender's side (squared corner).
                    isOwn ? 'rounded-2xl rounded-br-md' : 'rounded-2xl rounded-bl-md'
                  } ${
                    isOwn
                      ? 'bg-teams-purple text-white'
                      : isError
                      ? 'border border-red-200 bg-red-50 text-red-700'
                      : isFollowUp
                      ? 'border border-blue-200 bg-blue-50 text-teams-text'
                      : isBot
                      ? 'border border-teams-border bg-white text-teams-text'
                      : 'bg-teams-hover text-teams-text'
                  }`}
                >
                  {hasCard ? (
                    <AdaptiveCard card={message.metadata.card} conversationId={conversationId} userId={currentUserId} />
                  ) : isFollowUp ? (
                    <div className="flex items-start gap-2">
                      <span className="mt-0.5 text-sm text-blue-500">💬</span>
                      <MarkdownMessage content={message.content} className="italic" />
                    </div>
                  ) : isError ? (
                    <div className="flex items-start gap-2">
                      <span className="mt-0.5 text-sm text-red-500">⚠️</span>
                      <p className="whitespace-pre-wrap text-sm">{message.content}</p>
                    </div>
                  ) : isOwn ? (
                    // The user's own messages are plain text — never Markdown.
                    <p className="whitespace-pre-wrap text-sm">{message.content}</p>
                  ) : (
                    // Bot / other responses arrive as Markdown from the AI.
                    <MarkdownMessage content={message.content} />
                  )}
                </div>

                {/* Timestamp — subtle, appears on hover to declutter the thread */}
                <p
                  className={`mt-1 text-[11px] text-teams-text-secondary opacity-0 transition-opacity duration-150 group-hover:opacity-100 hover:opacity-100 ${
                    isOwn ? 'mr-1 text-right' : 'ml-1'
                  }`}
                >
                  {message.created_at &&
                    formatDistanceToNow(parseTimestamp(message.created_at), { addSuffix: true })}
                  {message.message_type === 'bot_response' && ' · Bot'}
                  {isFollowUp && ' · Follow-up'}
                </p>
              </div>
            </div>
          </div>
        )
      })}
      <div ref={messagesEndRef} />
    </div>
  )
}
