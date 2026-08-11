# Architecture

## System Overview

The Teams Compatibility Simulator is a local development environment that replicates core Microsoft Teams services. It enables developers to build and test Teams-compatible applications without requiring Azure subscriptions or internet connectivity.

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                         Frontend (Next.js)                        │
│  ┌──────┐ ┌──────┐ ┌──────┐ ┌──────────┐ ┌──────────┐          │
│  │Login │ │ Chat │ │ Cal  │ │  Notifs  │ │   Home   │          │
│  └──────┘ └──────┘ └──────┘ └──────────┘ └──────────┘          │
└────────────────────────────┬────────────────────────────────────┘
                             │ HTTP/REST
┌────────────────────────────┼────────────────────────────────────┐
│                    Adapter Layer                                  │
│  ┌──────────────┐ ┌───────────────┐ ┌───────────┐ ┌──────────┐ │
│  │TeamsAdapter   │ │ GraphAdapter  │ │BotAdapter │ │EntraAdapt│ │
│  └──────┬───────┘ └───────┬───────┘ └─────┬─────┘ └────┬─────┘ │
└─────────┼─────────────────┼───────────────┼────────────┼────────┘
          │                 │               │            │
┌─────────┼─────────────────┼───────────────┼────────────┼────────┐
│         │    Service Layer │               │            │        │
│  ┌──────┴───────┐ ┌───────┴────┐ ┌───────┴────┐ ┌────┴─────┐  │
│  │ ChatService  │ │CalService  │ │MeetService │ │UserService│  │
│  └──────────────┘ └────────────┘ └────────────┘ └──────────┘  │
└─────────────────────────────┬───────────────────────────────────┘
                              │
┌─────────────────────────────┼───────────────────────────────────┐
│                    Database Layer (SQLite)                        │
│  ┌──────┐ ┌────────┐ ┌────────┐ ┌────────┐ ┌──────────┐       │
│  │Users │ │Channels│ │Messages│ │Meetings│ │  Events  │       │
│  └──────┘ └────────┘ └────────┘ └────────┘ └──────────┘       │
└──────────────────────────────────────────────────────────────────┘

Mock Services:
┌───────────────┐  ┌──────────────┐  ┌─────────────────┐
│ Mock Graph API│  │Mock Entra ID │  │  Bot Service    │
│  (Port 8001)  │  │  (Port 8002) │  │   (Port 8003)   │
└───────────────┘  └──────────────┘  └─────────────────┘
```

## Component Responsibilities

### Frontend (Next.js + React + TypeScript + Tailwind)
- Teams-like user interface
- Authentication flow (login/logout)
- Real-time chat with message composer
- Calendar and meeting views
- Notification centre
- Adaptive Card rendering

### Backend (FastAPI)
- REST API for all client operations
- Business logic orchestration
- Database access via SQLAlchemy
- Bot Framework protocol support

### Adapters
- **TeamsAdapter**: Translates between app format and Bot Framework protocol
- **GraphAdapter**: Wraps Microsoft Graph API calls (mock or real)
- **BotAdapter**: Forwards messages to external bot applications
- **EntraAdapter**: Manages OAuth2 authentication flow

### Services
- **ChatService**: Messaging, channels, conversations
- **UserService**: Authentication, profiles, status
- **NotificationService**: Create, read, mark notifications
- **CalendarService**: Events, scheduling
- **MeetingService**: Meeting lifecycle management

### Mock Services
- **Mock Entra ID**: OAuth2 flows, JWT tokens, user profiles
- **Mock Graph API**: Graph endpoints (/me, /events, /chats, etc.)
- **Bot Service**: Message processing, Adaptive Cards, commands

## Data Flow

### Message Sending
1. User types message in frontend
2. Frontend calls POST /api/messages
3. Backend's ChatService saves message to SQLite
4. If message targets bot (starts with @bot or /), BotAdapter forwards it
5. Bot processes and returns response
6. Response saved as bot message
7. Frontend displays both messages

### OAuth2 Login Flow
1. Frontend redirects to Mock Entra ID authorize endpoint
2. Mock Entra issues authorization code
3. Frontend exchanges code for token via token endpoint
4. Token stored in localStorage, sent with subsequent requests
5. Backend validates token on each request

### Adaptive Card Interaction
1. Bot sends message with Adaptive Card attachment
2. Frontend renders card using AdaptiveCard component
3. User clicks button or submits form
4. Frontend sends invoke activity to backend
5. Backend forwards to bot via BotAdapter
6. Bot processes action and responds
