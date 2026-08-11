'use client'

import { MessageSquare, Hash, User } from 'lucide-react'

interface Conversation {
  id: string
  name: string
  type: string
  last_message?: { text: string | null; timestamp: string | null }
}

interface ChatListProps {
  conversations: Conversation[]
  selectedId: string | null
  onSelect: (id: string) => void
  loading: boolean
}

export default function ChatList({ conversations, selectedId, onSelect, loading }: ChatListProps) {
  if (loading) {
    return (
      <div className="flex-1 flex items-center justify-center text-teams-text-secondary">
        Loading conversations...
      </div>
    )
  }

  if (conversations.length === 0) {
    return (
      <div className="flex-1 flex flex-col items-center justify-center text-teams-text-secondary px-4 text-center">
        <MessageSquare className="w-8 h-8 mb-2" />
        <p className="text-sm">No conversations yet</p>
      </div>
    )
  }

  return (
    <div className="flex-1 overflow-y-auto">
      {conversations.map((conv) => (
        <button
          key={conv.id}
          onClick={() => onSelect(conv.id)}
          className={`w-full flex items-center gap-3 px-4 py-3 text-left hover:bg-teams-hover transition-colors ${
            selectedId === conv.id ? 'bg-teams-hover border-l-2 border-l-teams-purple' : ''
          }`}
        >
          <div className="w-10 h-10 rounded-full bg-teams-purple/10 flex items-center justify-center flex-shrink-0">
            {conv.type === 'direct_message' ? (
              <User className="w-5 h-5 text-teams-purple" />
            ) : (
              <Hash className="w-5 h-5 text-teams-purple" />
            )}
          </div>
          <div className="flex-1 min-w-0">
            <p className="font-medium text-sm text-teams-text truncate">{conv.name}</p>
            {conv.last_message?.text && (
              <p className="text-xs text-teams-text-secondary truncate mt-0.5">
                {conv.last_message.text}
              </p>
            )}
          </div>
        </button>
      ))}
    </div>
  )
}
