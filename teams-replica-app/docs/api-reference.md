# API Reference

## Backend API (Port 8000)

### Authentication

#### POST /api/auth/login
Authenticate user and receive JWT token.

**Request:**
```json
{
  "email": "alice@contoso.com",
  "password": "password123"
}
```

**Response:**
```json
{
  "access_token": "eyJ...",
  "token_type": "bearer",
  "expires_in": 3600,
  "refresh_token": "refresh_...",
  "user": {
    "id": "user-001",
    "email": "alice@contoso.com",
    "display_name": "Alice Johnson",
    "status": "available",
    "role": "admin"
  }
}
```

#### GET /api/auth/me
Get current authenticated user profile.

---

### Messages

#### POST /api/messages
Send a message to a channel.

**Request:**
```json
{
  "channel_id": "channel-general",
  "text": "Hello, Teams!",
  "message_type": "text",
  "reply_to_id": null,
  "metadata": null
}
```

#### GET /api/messages/{channel_id}
Get messages for a channel.

**Query Parameters:**
- `limit` (int, default 50): Maximum messages to return

---

### Activities (Bot Framework Protocol)

#### POST /api/activities
Receive Bot Framework-style activity.

**Request:**
```json
{
  "type": "message",
  "channel_id": "msteams",
  "from_account": {"id": "user-001", "name": "Alice"},
  "conversation": {"id": "channel-general"},
  "text": "Hello bot",
  "attachments": []
}
```

Supported activity types: `message`, `typing`, `invoke`, `conversationUpdate`

---

### Notifications

#### POST /api/notifications
Create a notification.

#### GET /api/notifications
Get notifications for current user.

**Query Parameters:**
- `unread_only` (bool): Filter unread only
- `limit` (int): Maximum count

#### PUT /api/notifications/{id}/read
Mark notification as read.

#### PUT /api/notifications/read-all
Mark all notifications as read.

#### GET /api/notifications/count
Get unread notification count.

---

### Conversations

#### GET /api/conversations
Get all conversations for the current user.

#### POST /api/conversations
Create a new channel/conversation.

---

### Users

#### GET /api/users
Get all users.

#### GET /api/users/{user_id}
Get specific user.

#### PUT /api/users/status
Update current user's status.

---

## Mock Graph API (Port 8001)

#### GET /me
Get current user profile (Microsoft Graph format).

#### GET /me/events
Get calendar events.

#### GET /me/chats
Get user's chat conversations.

#### GET /me/messages
Get user's messages.

#### GET /me/calendar
Get calendar view.

#### POST /me/sendMessage
Send a message.

#### POST /me/events
Create a calendar event.

---

## Mock Entra ID (Port 8002)

#### GET /oauth2/authorize
OAuth2 authorization endpoint.

#### POST /oauth2/token
Token endpoint (authorization_code, refresh_token, client_credentials).

#### GET /userinfo
OpenID Connect UserInfo endpoint.

#### POST /oauth2/validate
Token validation endpoint.

#### GET /.well-known/openid-configuration
OpenID Connect discovery document.

---

## Bot Service (Port 8003)

#### POST /api/messages
Receive and process bot activities.

**Bot Commands:**
- `/help` - Show available commands
- `/status` - System status
- `/card` - Sample Adaptive Card
- `/confirm` - Confirmation dialog
- `/form` - Input form card
