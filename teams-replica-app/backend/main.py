"""Teams Compatibility Simulator - Backend API."""
import os
import sys
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.connection import init_db
from backend.routes import messages, activities, notifications, conversations, users, auth


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan - initialize DB on startup, clear chat history."""
    # Ensure data directory exists
    os.makedirs("./data", exist_ok=True)
    init_db()

    # Clear chat messages on boot for fresh start
    _clear_chat_messages()

    yield


def _clear_chat_messages():
    """Clear all chat messages on startup so bot conversations start fresh."""
    from database.connection import SessionLocal
    from database.models import Message

    db = SessionLocal()
    try:
        deleted = db.query(Message).delete()
        db.commit()
        print(f"[STARTUP] Cleared {deleted} chat messages for fresh start")
    except Exception as e:
        db.rollback()
        print(f"[STARTUP] Could not clear messages: {e}")
    finally:
        db.close()


app = FastAPI(
    title="Teams Compatibility Simulator API",
    description="Backend API for the Teams Compatibility Simulator",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS configuration for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:80"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth.router, prefix="/api/auth", tags=["Authentication"])
app.include_router(messages.router, prefix="/api", tags=["Messages"])
app.include_router(activities.router, prefix="/api", tags=["Activities"])
app.include_router(notifications.router, prefix="/api", tags=["Notifications"])
app.include_router(conversations.router, prefix="/api", tags=["Conversations"])
app.include_router(users.router, prefix="/api", tags=["Users"])


@app.get("/")
async def root():
    return {
        "service": "Teams Compatibility Simulator",
        "version": "1.0.0",
        "status": "running",
    }


@app.get("/health")
async def health():
    return {"status": "healthy"}
