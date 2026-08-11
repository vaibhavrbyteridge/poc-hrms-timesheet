# Teams Compatibility Simulator

A local development environment that simulates Microsoft Teams, Bot Framework, Graph API, and Entra ID for building and testing Teams-compatible applications without requiring Azure subscriptions.

## Architecture

```
teams-replica-app/
├── frontend/          Next.js + React + TypeScript + Tailwind
├── backend/           FastAPI + SQLAlchemy + SQLite
├── adapters/          TeamsAdapter, BotAdapter, GraphAdapter, EntraAdapter
├── services/          Business logic services
├── mock_graph/        Microsoft Graph API simulation
├── mock_entra/        Entra ID / OAuth simulation with JWT
├── bot/               Bot Service simulation
├── database/          SQLite schema and models
├── docker/            Dockerfiles
├── tests/             Test files
└── docs/              Documentation
```

## Quick Start

```bash
docker-compose up --build
```

Services will be available at:
- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- Mock Graph API: http://localhost:8001
- Mock Entra ID: http://localhost:8002
- Bot Service: http://localhost:8003

## Design Principles

1. **Everything runs locally** - No external dependencies required
2. **Lightweight** - SQLite only, no Redis or heavy infrastructure
3. **Mock services replaceable** - Swap mock services with real Microsoft services
4. **Business logic independent** - Application code never depends on simulator
5. **Adapter pattern** - All Microsoft-specific code isolated in adapters

## Development

### Prerequisites
- Docker & Docker Compose
- Node.js 18+ (for local frontend development)
- Python 3.11+ (for local backend development)

### Local Development (without Docker)

**Backend:**
```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

**Frontend:**
```bash
cd frontend
npm install
npm run dev
```
