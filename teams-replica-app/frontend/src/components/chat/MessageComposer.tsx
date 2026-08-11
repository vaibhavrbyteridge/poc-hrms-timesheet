'use client'

import { useState, useRef, useEffect } from 'react'
import { Send, Paperclip, Smile, AtSign } from 'lucide-react'

interface MessageComposerProps {
  onSend: (text: string) => void
  placeholder?: string
  disabled?: boolean
}

export default function MessageComposer({ onSend, placeholder = 'Type a message...', disabled = false }: MessageComposerProps) {
  const [text, setText] = useState('')
  const [isExpanded, setIsExpanded] = useState(false)
  const textareaRef = useRef<HTMLTextAreaElement>(null)

  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto'
      textareaRef.current.style.height = Math.min(textareaRef.current.scrollHeight, 120) + 'px'
    }
  }, [text])

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (text.trim()) {
      onSend(text.trim())
      setText('')
      setIsExpanded(false)
    }
  }

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSubmit(e)
    }
  }

  return (
    <div className="border-t border-teams-border bg-white px-4 py-3">
      <form onSubmit={handleSubmit} className="flex items-end gap-2">
        {/* Toolbar */}
        <div className="flex items-center gap-1 pb-1">
          <button
            type="button"
            className="p-2 rounded hover:bg-teams-hover text-teams-text-secondary transition-colors"
            title="Attach file"
          >
            <Paperclip className="w-4 h-4" />
          </button>
          <button
            type="button"
            className="p-2 rounded hover:bg-teams-hover text-teams-text-secondary transition-colors"
            title="Emoji"
          >
            <Smile className="w-4 h-4" />
          </button>
          <button
            type="button"
            onClick={() => setText(text + '@')}
            className="p-2 rounded hover:bg-teams-hover text-teams-text-secondary transition-colors"
            title="Mention"
          >
            <AtSign className="w-4 h-4" />
          </button>
        </div>

        {/* Text input */}
        <div className="flex-1">
          <textarea
            ref={textareaRef}
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={handleKeyDown}
            onFocus={() => setIsExpanded(true)}
            placeholder={disabled ? 'Bot is processing...' : placeholder}
            rows={1}
            disabled={disabled}
            className="w-full resize-none border border-teams-border rounded-lg px-4 py-2 text-sm focus:outline-none focus:border-teams-purple focus:ring-1 focus:ring-teams-purple disabled:bg-gray-100 disabled:cursor-not-allowed"
          />
        </div>

        {/* Send button */}
        <button
          type="submit"
          disabled={!text.trim() || disabled}
          className="p-2 rounded-lg bg-teams-purple text-white disabled:opacity-30 disabled:cursor-not-allowed hover:bg-teams-purple-dark transition-colors"
        >
          <Send className="w-4 h-4" />
        </button>
      </form>

      {/* Hint */}
      {isExpanded && (
        <p className="text-[10px] text-teams-text-secondary mt-1 ml-24">
          Press Enter to send, Shift+Enter for new line. Type /help for bot commands.
        </p>
      )}
    </div>
  )
}
