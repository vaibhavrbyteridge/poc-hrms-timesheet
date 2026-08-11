'use client'

import { useState } from 'react'
import { api } from '@/lib/api'

interface AdaptiveCardProps {
  card: any
  onAction?: (action: any) => void
  conversationId?: string
  userId?: string
}

/**
 * Renders Microsoft Adaptive Cards with support for:
 * - TextBlocks, Images, FactSets
 * - Action.Submit buttons
 * - Action.OpenUrl buttons
 * - Input.Text, Input.ChoiceSet forms
 */
export default function AdaptiveCard({ card, onAction, conversationId, userId }: AdaptiveCardProps) {
  const [formValues, setFormValues] = useState<Record<string, string>>({})
  const [submitted, setSubmitted] = useState(false)

  if (!card || !card.body) return null

  const handleSubmit = async (action: any) => {
    const data = { ...action.data, ...formValues }
    setSubmitted(true)

    if (onAction) {
      onAction(data)
    }

    // Send invoke to bot
    try {
      await api.post('/api/activities', {
        type: 'invoke',
        channel_id: 'msteams',
        conversation: conversationId ? { id: conversationId, conversation_type: 'personal' } : undefined,
        from_account: userId ? { id: userId, name: 'User' } : undefined,
        value: data,
        text: '',
      })
    } catch (err) {
      console.error('Card action failed', err)
    }
  }

  const renderElement = (element: any, index: number) => {
    switch (element.type) {
      case 'TextBlock':
        return (
          <div key={index} className={`${element.weight === 'Bolder' ? 'font-bold' : ''} ${
            element.size === 'Large' ? 'text-lg' :
            element.size === 'Medium' ? 'text-base' :
            'text-sm'
          } ${element.color === 'Warning' ? 'text-yellow-600' : 'text-teams-text'} ${
            element.wrap ? '' : 'truncate'
          }`}>
            {element.text}
          </div>
        )

      case 'Image':
        return (
          <div key={index} className="my-2">
            <img
              src={element.url}
              alt="Card image"
              className={`rounded ${element.size === 'Stretch' ? 'w-full' : 'max-w-xs'}`}
            />
          </div>
        )

      case 'FactSet':
        return (
          <div key={index} className="my-2 space-y-1">
            {element.facts?.map((fact: any, fi: number) => (
              <div key={fi} className="flex gap-2 text-sm">
                <span className="font-medium text-teams-text min-w-[100px]">{fact.title}</span>
                <span className="text-teams-text-secondary">{fact.value}</span>
              </div>
            ))}
          </div>
        )

      case 'Input.Text':
        return (
          <div key={index} className="my-2">
            {element.label && (
              <label className="block text-sm font-medium text-teams-text mb-1">
                {element.label}
                {element.isRequired && <span className="text-red-500 ml-1">*</span>}
              </label>
            )}
            <input
              type="text"
              placeholder={element.placeholder || ''}
              value={formValues[element.id] || ''}
              onChange={(e) => setFormValues(prev => ({ ...prev, [element.id]: e.target.value }))}
              className="teams-input text-sm"
              disabled={submitted}
            />
          </div>
        )

      case 'Input.ChoiceSet':
        return (
          <div key={index} className="my-2">
            {element.label && (
              <label className="block text-sm font-medium text-teams-text mb-1">
                {element.label}
              </label>
            )}
            <select
              value={formValues[element.id] || element.value || ''}
              onChange={(e) => setFormValues(prev => ({ ...prev, [element.id]: e.target.value }))}
              className="teams-input text-sm"
              disabled={submitted}
            >
              {element.choices?.map((choice: any, ci: number) => (
                <option key={ci} value={choice.value}>{choice.title}</option>
              ))}
            </select>
          </div>
        )

      default:
        return null
    }
  }

  return (
    <div className="bg-white border border-teams-border rounded-lg p-4 max-w-md">
      {/* Card body */}
      <div className="space-y-2">
        {card.body.map((element: any, index: number) => renderElement(element, index))}
      </div>

      {/* Card actions */}
      {card.actions && card.actions.length > 0 && !submitted && (
        <div className="flex flex-wrap gap-2 mt-4 pt-3 border-t border-teams-border">
          {card.actions.map((action: any, index: number) => {
            if (action.type === 'Action.OpenUrl') {
              return (
                <a
                  key={index}
                  href={action.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="teams-btn-secondary text-sm"
                >
                  {action.title}
                </a>
              )
            }

            if (action.type === 'Action.Submit') {
              const isPositive = action.style === 'positive'
              const isDestructive = action.style === 'destructive'

              return (
                <button
                  key={index}
                  onClick={() => handleSubmit(action)}
                  className={`teams-btn text-sm ${
                    isPositive ? 'bg-teams-success text-white hover:bg-green-700' :
                    isDestructive ? 'bg-teams-danger text-white hover:bg-red-700' :
                    'bg-teams-purple text-white hover:bg-teams-purple-dark'
                  }`}
                >
                  {action.title}
                </button>
              )
            }

            return null
          })}
        </div>
      )}

      {submitted && (
        <div className="mt-3 pt-3 border-t border-teams-border text-sm text-teams-success font-medium">
          ✓ Response submitted
        </div>
      )}
    </div>
  )
}
