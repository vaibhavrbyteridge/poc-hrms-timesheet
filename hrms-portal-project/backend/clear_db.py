"""Clear all database tables except timesheet_entries, users, and alembic_version."""
import asyncio
from sqlalchemy import text
from app.database.engine import get_async_session


async def clear_tables():
    async with get_async_session() as session:
        # Disable foreign key checks temporarily
        await session.execute(text("PRAGMA foreign_keys = OFF"))
        
        # Get all table names
        result = await session.execute(
            text("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
        )
        tables = [row[0] for row in result.fetchall()]
        
        # Tables to preserve
        preserve = {'timesheet_entries', 'users', 'alembic_version'}
        
        # Clear other tables
        cleared = []
        for table in tables:
            if table not in preserve:
                count_result = await session.execute(text(f"SELECT COUNT(*) FROM {table}"))
                count = count_result.scalar()
                await session.execute(text(f"DELETE FROM {table}"))
                cleared.append(f"{table} ({count} rows)")
        
        # Re-enable foreign key checks
        await session.execute(text("PRAGMA foreign_keys = ON"))
        
        await session.commit()
        
        print(f"Cleared {len(cleared)} tables:")
        for t in cleared:
            print(f"  - {t}")
        print(f"\nPreserved: {list(preserve & set(tables))}")


if __name__ == "__main__":
    asyncio.run(clear_tables())
