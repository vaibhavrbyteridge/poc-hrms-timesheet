"""
Script to clear all tables except timesheet_entries and users for fresh testing.

This preserves:
- users (login credentials and user info)
- timesheet_entries (existing timesheet data in HRMS portal)

This clears:
- todo_tasks (task queue - will be re-fetched from Jira/Calendar)
- conversation_messages (chat history)
- audit_logs (audit trail)
- bot_conversations, bot_messages, bot_sessions, bot_notifications, bot_users (Teams bot data)
- agent_memory (LangGraph agent memory)
- kpi_completions (user KPI completion records - keeps definitions)
- completed_tasks (if exists)
- notifications (if exists)
- login_attempts (if exists)

Usage:
    cd hrms-portal-project/backend
    python clear_for_testing.py
"""

import asyncio
import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent))

from sqlalchemy import text
from app.database.engine import get_engine


async def clear_tables():
    """Clear all tables except timesheet_entries and users."""
    
    # Tables to clear (in order to respect foreign key constraints)
    tables_to_clear = [
        # Bot-related tables (clear first due to FK dependencies)
        "bot_messages",
        "bot_notifications", 
        "bot_sessions",
        "bot_conversations",
        "bot_users",
        
        # Chat and memory
        "conversation_messages",
        "agent_memory",
        
        # Tasks (will be re-fetched)
        "todo_tasks",
        "completed_tasks",
        
        # Audit and notifications
        "audit_logs",
        "notifications",
        
        # KPI completions (keep definitions, clear user completions)
        "kpi_completions",
        
        # Login attempts
        "login_attempts",
    ]
    
    engine = get_engine()
    
    async with engine.begin() as conn:
        print("=" * 60)
        print("CLEARING TABLES FOR FRESH TESTING")
        print("=" * 60)
        print("\nPreserving:")
        print("  ✓ users (login credentials)")
        print("  ✓ timesheet_entries (HRMS timesheet data)")
        print("  ✓ kpi_quarters (KPI period definitions)")
        print("  ✓ kpi_definitions (KPI definitions)")
        print("\nClearing:")
        
        for table in tables_to_clear:
            try:
                # Check if table exists
                result = await conn.execute(
                    text(f"SELECT name FROM sqlite_master WHERE type='table' AND name='{table}'")
                )
                if result.fetchone():
                    # Get count before clearing
                    count_result = await conn.execute(text(f"SELECT COUNT(*) FROM {table}"))
                    count = count_result.scalar()
                    
                    # Clear the table
                    await conn.execute(text(f"DELETE FROM {table}"))
                    print(f"  ✓ {table}: {count} rows deleted")
                else:
                    print(f"  - {table}: table does not exist (skipped)")
            except Exception as e:
                print(f"  ✗ {table}: error - {e}")
        
        # Show preserved data counts
        print("\n" + "=" * 60)
        print("PRESERVED DATA:")
        print("=" * 60)
        
        preserved_tables = ["users", "timesheet_entries", "kpi_quarters", "kpi_definitions"]
        for table in preserved_tables:
            try:
                result = await conn.execute(
                    text(f"SELECT name FROM sqlite_master WHERE type='table' AND name='{table}'")
                )
                if result.fetchone():
                    count_result = await conn.execute(text(f"SELECT COUNT(*) FROM {table}"))
                    count = count_result.scalar()
                    print(f"  {table}: {count} rows")
            except Exception as e:
                print(f"  {table}: error - {e}")
        
        print("\n" + "=" * 60)
        print("DONE! You can now restart the backend to fetch fresh data.")
        print("=" * 60)


if __name__ == "__main__":
    asyncio.run(clear_tables())
