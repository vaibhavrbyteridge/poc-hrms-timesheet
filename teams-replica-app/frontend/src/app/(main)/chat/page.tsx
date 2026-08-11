'use client'

import { useEffect, useState } from 'react'
import { api } from '@/lib/api'
import { useAuthStore } from '@/store/authStore'
import ChatList from '@/components/chat/ChatList'
import ChatWindow from '@/components/chat/ChatWindow'
import MessageComposer from '@/components/chat/MessageComposer'

interface Conversation {
  id: string
  name: string
  type: string
  last_message?: { text: string | null; timestamp: string | null }
}

export default function ChatPage() {
  const { user } = useAuthStore()
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [selectedChat, setSelectedChat] = useState<string | null>(null)
  const [messages, setMessages] = useState<any[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    loadConversations()
  }, [])

  useEffect(() => {
    if (selectedChat) {
      loadMessages(selectedChat)
    }
  }, [selectedChat])

  const loadConversations = async () => {
    try {
      const res = await api.get('/api/conversations')
      setConversations(res.data)
      if (res.data.length > 0 && !selectedChat) {
        setSelectedChat(res.data[0].id)
      }
    } catch (err) {
      console.error('Failed to load conversations', err)
    } finally {
      setLoading(false)
    }
  }

  const loadMessages = async (channelId: string) => {
    try {
      const res = await api.get(`/api/messages/${channelId}`)
      setMessages(res.data.messages || [])
    } catch (err) {
      console.error('Failed to load messages', err)
    }
  }

  const [isBotProcessing, setIsBotProcessing] = useState(false)

  const handleSendMessage = async (text: string) => {
    if (!selectedChat || !text.trim()) return

    try {
      // Check if this is a bot conversation
      const conversation = conversations.find(c => c.id === selectedChat)
      const isBot = conversation?.type === 'bot'
      
      if (isBot) {
        // For bot conversations: show user message first, then process
        // Add user message at the beginning (API returns descending order,
        // ChatWindow reverses for display — so beginning = newest = bottom of chat)
        const tempUserMsg = {
          id: `temp-${Date.now()}`,
          sender_id: user?.id || '',
          content: text,
          message_type: 'text',
          metadata: null,
          created_at: new Date().toISOString(),
        }
        setMessages(prev => [tempUserMsg, ...prev])
        
        // Show processing indicator
        setIsBotProcessing(true)
        
        // Send message to backend (this waits for bot response)
        await api.post('/api/messages', {
          channel_id: selectedChat,
          text: text,
        })
        
        // Reload messages to get the real user message + bot response
        await loadMessages(selectedChat)
      } else {
        // Non-bot conversations: send and reload
        await api.post('/api/messages', {
          channel_id: selectedChat,
          text: text,
        })
        await loadMessages(selectedChat)
      }
    } catch (err) {
      console.error('Failed to send message', err)
    } finally {
      setIsBotProcessing(false)
    }
  }

  const selectedConversation = conversations.find(c => c.id === selectedChat)

  return (
    <div className="flex h-full">
      {/* Chat list sidebar */}
      <div className="w-80 border-r border-teams-border flex flex-col">
        <div className="p-4 border-b border-teams-border">
          <h2 className="text-lg font-semibold text-teams-text">Chat</h2>
        </div>
        <ChatList
          conversations={conversations}
          selectedId={selectedChat}
          onSelect={setSelectedChat}
          loading={loading}
        />
      </div>

      {/* Chat window */}
      <div className="flex-1 flex flex-col">
        {selectedChat ? (
          <>
            <div className="p-4 border-b border-teams-border bg-white">
              <h3 className="font-semibold text-teams-text">
                {selectedConversation?.name || 'Chat'}
              </h3>
              <p className="text-xs text-teams-text-secondary">
                {selectedConversation?.type === 'direct_message' ? 'Direct Message' : selectedConversation?.type === 'bot' ? 'AI Bot' : 'Channel'}
              </p>
            </div>
            <ChatWindow messages={messages} currentUserId={user?.id || ''} conversationId={selectedChat || undefined} />
            {isBotProcessing && (
              <div className="px-4 py-2 bg-teams-bg-secondary border-t border-teams-border">
                <div className="flex items-center gap-2 text-sm text-teams-text-secondary">
                  <div className="flex gap-1">
                    <span className="w-2 h-2 bg-teams-purple rounded-full animate-bounce" style={{animationDelay: '0ms'}}></span>
                    <span className="w-2 h-2 bg-teams-purple rounded-full animate-bounce" style={{animationDelay: '150ms'}}></span>
                    <span className="w-2 h-2 bg-teams-purple rounded-full animate-bounce" style={{animationDelay: '300ms'}}></span>
                  </div>
                  <span>Bot is processing...</span>
                </div>
              </div>
            )}
            <MessageComposer onSend={handleSendMessage} disabled={isBotProcessing} />
          </>
        ) : (
          <div className="flex-1 flex items-center justify-center text-teams-text-secondary">
            Select a conversation to start chatting
          </div>
        )}
      </div>
    </div>
  )
}
