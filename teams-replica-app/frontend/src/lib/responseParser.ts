/**
 * Response Parser Utility
 *
 * Parses BotFrameworkActivityResponse from the HRMS backend into
 * an array of ParsedMessage objects that the frontend can display.
 *
 * Validates: Requirements 4.1, 4.2, 4.3, 4.4, 4.5
 */

export interface BotResponse {
  type: string
  text?: string | null
  attachments?: Array<{ contentType: string; content: any }> | null
  suggestions?: string[] | null
  follow_up?: string | null
}

export interface ParsedMessage {
  id: string
  sender_id: string
  content: string
  message_type: 'text' | 'adaptive_card' | 'follow_up' | 'error'
  metadata?: { card?: any }
  created_at: string
}

let messageCounter = 0

function generateId(): string {
  messageCounter++
  return `bot-msg-${Date.now()}-${messageCounter}`
}

function getNow(): string {
  return new Date().toISOString()
}

/**
 * Parses a BotFrameworkActivityResponse into an array of messages to display.
 *
 * Priority logic:
 * 1. If attachments contain adaptive cards → message_type 'adaptive_card' with card in metadata
 * 2. If text only (no adaptive card attachments) → message_type 'text'
 * 3. If suggestions present → one adaptive_card message per suggestion with approve/reject
 * 4. If follow_up present → additional message with message_type 'follow_up'
 * 5. If nothing recognizable → message_type 'error' with generic error text
 */
export function parseBotResponse(response: BotResponse): ParsedMessage[] {
  const messages: ParsedMessage[] = []

  // Validate response has required type field
  if (!response || response.type !== 'message') {
    messages.push({
      id: generateId(),
      sender_id: 'bot-001',
      content: 'Sorry, I received an unexpected response format. Please try again.',
      message_type: 'error',
      created_at: getNow(),
    })
    return messages
  }

  let hasContent = false

  // 1. Check for Adaptive Card attachments
  const adaptiveCards = (response.attachments || []).filter(
    (att) => att.contentType === 'application/vnd.microsoft.card.adaptive'
  )

  if (adaptiveCards.length > 0) {
    for (const card of adaptiveCards) {
      messages.push({
        id: generateId(),
        sender_id: 'bot-001',
        content: response.text || '',
        message_type: 'adaptive_card',
        metadata: { card: card.content },
        created_at: getNow(),
      })
    }
    hasContent = true
  } else if (response.text) {
    // 2. Plain text response (only if no adaptive cards)
    messages.push({
      id: generateId(),
      sender_id: 'bot-001',
      content: response.text,
      message_type: 'text',
      created_at: getNow(),
    })
    hasContent = true
  }

  // 3. Parse suggestions into interactive cards with approve/reject buttons
  if (response.suggestions && response.suggestions.length > 0) {
    for (const suggestion of response.suggestions) {
      const suggestionCard = buildSuggestionCard(suggestion)
      messages.push({
        id: generateId(),
        sender_id: 'bot-001',
        content: suggestion,
        message_type: 'adaptive_card',
        metadata: { card: suggestionCard },
        created_at: getNow(),
      })
    }
    hasContent = true
  }

  // 4. Parse follow_up field as a distinct follow-up message
  if (response.follow_up) {
    messages.push({
      id: generateId(),
      sender_id: 'bot-001',
      content: response.follow_up,
      message_type: 'follow_up',
      created_at: getNow(),
    })
    hasContent = true
  }

  // 5. If nothing was recognized, return a generic error message
  if (!hasContent) {
    messages.push({
      id: generateId(),
      sender_id: 'bot-001',
      content: 'Sorry, I received an unexpected response format. Please try again.',
      message_type: 'error',
      created_at: getNow(),
    })
  }

  return messages
}

/**
 * Builds a simple Adaptive Card for a suggestion string with approve/reject buttons.
 * Used when the response contains a `suggestions` array of strings.
 */
function buildSuggestionCard(suggestion: string): any {
  return {
    '$schema': 'http://adaptivecards.io/schemas/adaptive-card.json',
    type: 'AdaptiveCard',
    version: '1.5',
    body: [
      {
        type: 'TextBlock',
        text: 'Suggestion',
        weight: 'Bolder',
        size: 'Medium',
      },
      {
        type: 'TextBlock',
        text: suggestion,
        wrap: true,
      },
    ],
    actions: [
      {
        type: 'Action.Submit',
        title: 'Approve',
        style: 'positive',
        data: { action: 'approve', suggestion: suggestion },
      },
      {
        type: 'Action.Submit',
        title: 'Reject',
        style: 'destructive',
        data: { action: 'reject', suggestion: suggestion },
      },
    ],
  }
}

/**
 * Checks if a raw response dict looks like a valid BotFrameworkActivityResponse.
 * Returns true if it has type="message" and at least one content field.
 */
export function isValidBotResponse(response: any): response is BotResponse {
  if (!response || typeof response !== 'object') return false
  if (response.type !== 'message') return false
  // Must have at least one content field
  return !!(
    response.text ||
    (response.attachments && response.attachments.length > 0) ||
    (response.suggestions && response.suggestions.length > 0) ||
    response.follow_up
  )
}
