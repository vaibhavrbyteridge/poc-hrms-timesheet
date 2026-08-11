# Migration Guide: Mock Services to Real Microsoft Services

This guide explains how to replace mock services with real Microsoft Graph, Entra ID, and Bot Framework.

## Design Principle

All Microsoft-specific code lives in the `adapters/` directory. Your application logic in `services/` never directly calls Microsoft APIs. This means migration requires only updating adapter configuration and potentially adapter implementations.

## Step 1: Replace Mock Entra ID with Real Azure AD

### Configuration Changes

```python
# Before (mock)
ENTRA_URL = "http://localhost:8002"
ENTRA_CLIENT_ID = "mock-client-id"

# After (real Azure AD)
ENTRA_URL = "https://login.microsoftonline.com/{tenant-id}"
ENTRA_CLIENT_ID = "your-real-app-registration-id"
ENTRA_CLIENT_SECRET = "your-client-secret"
ENTRA_REDIRECT_URI = "https://your-app.com/auth/callback"
```

### EntraAdapter Updates

The adapter interface remains the same. Update the base URL and the token validation to use Azure AD's JWKS endpoint for real JWT validation.

```python
adapter = EntraAdapter(
    base_url="https://login.microsoftonline.com/{tenant-id}/v2.0"
)
```

## Step 2: Replace Mock Graph API with Real Microsoft Graph

### Configuration Changes

```python
# Before (mock)
GRAPH_API_URL = "http://localhost:8001"

# After (real)
GRAPH_API_URL = "https://graph.microsoft.com/v1.0"
```

### GraphAdapter Updates

The adapter already follows the Microsoft Graph REST conventions. Point it at the real Graph URL:

```python
adapter = GraphAdapter(
    base_url="https://graph.microsoft.com/v1.0",
    access_token=real_access_token,
)
```

## Step 3: Connect Real Bot Framework

### Configuration Changes

```python
# Before (mock)
BOT_SERVICE_URL = "http://localhost:8003"

# After (real)
BOT_SERVICE_URL = "https://smba.trafficmanager.net/teams/"
MICROSOFT_APP_ID = "your-bot-app-id"
MICROSOFT_APP_PASSWORD = "your-bot-app-password"
```

### BotAdapter Updates

Add proper authentication headers using the Microsoft App credentials:

```python
adapter = BotAdapter(
    bot_endpoint="https://your-bot.azurewebsites.net/api/messages"
)
```

## Step 4: Remove Docker Mock Services

Once connected to real services, remove mock services from `docker-compose.yml`:
- Remove `mock_graph` service
- Remove `mock_entra` service
- Optionally keep `bot` service if not using Azure Bot Service

## Checklist

- [ ] Register app in Azure AD portal
- [ ] Configure API permissions (Graph, Teams)
- [ ] Update environment variables
- [ ] Test OAuth2 flow with real Entra ID
- [ ] Test Graph API calls with real tokens
- [ ] Register bot in Bot Framework portal
- [ ] Update bot endpoint URL
- [ ] Test end-to-end with real services
- [ ] Remove mock services from docker-compose

## No Changes Required

These components need **no changes** during migration:
- `services/` - All business logic
- `frontend/` - UI components (only API base URL changes)
- `database/` - Data models and schema
- `tests/` - Service-level tests (adapter tests need updating)
