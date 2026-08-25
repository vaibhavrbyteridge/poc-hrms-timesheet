"""Update source column values to new standardized values

Revision ID: d4e5f6a7b8c9
Revises: c3d4e5f6a7b8
Create Date: 2026-08-19

This migration:
1. Updates todo_tasks.source: 'teams' -> 'teams_call', 'manual' -> 'user_input'
2. Updates timesheet_entries.source enum and data:
   - 'web' -> 'user_input'
   - 'teams' -> 'teams_call'  
   - 'ai_suggested' -> 'user_input'
   - 'ai_agent' -> 'user_input' (default, actual source info was lost)

New valid source values:
- jira: Tasks/entries from Jira
- kpi_kra: Tasks/entries from KPI/KRA system
- user_input: Tasks/entries manually added by user via chat
- teams_call: Tasks/entries from Teams meetings
- calendar: Tasks/entries from calendar events
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'd4e5f6a7b8c9'
down_revision = 'c3d4e5f6a7b8'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Update todo_tasks source values
    op.execute("UPDATE todo_tasks SET source = 'teams_call' WHERE source = 'teams'")
    op.execute("UPDATE todo_tasks SET source = 'user_input' WHERE source = 'manual'")
    
    # For SQLite, we need to handle the enum differently
    # First update the existing data in timesheet_entries
    op.execute("UPDATE timesheet_entries SET source = 'user_input' WHERE source = 'web'")
    op.execute("UPDATE timesheet_entries SET source = 'teams_call' WHERE source = 'teams'")
    op.execute("UPDATE timesheet_entries SET source = 'user_input' WHERE source = 'ai_suggested'")
    op.execute("UPDATE timesheet_entries SET source = 'user_input' WHERE source = 'ai_agent'")
    
    # For SQLite, we can't easily alter enum types, so we'll recreate the column
    # This is a simplified approach - for production PostgreSQL, you'd use ALTER TYPE
    # SQLite stores enums as strings anyway, so data is already compatible


def downgrade() -> None:
    # Reverse the changes
    # todo_tasks
    op.execute("UPDATE todo_tasks SET source = 'teams' WHERE source = 'teams_call'")
    op.execute("UPDATE todo_tasks SET source = 'manual' WHERE source = 'user_input'")
    
    # timesheet_entries - convert back (with some data loss since multiple values -> one)
    op.execute("UPDATE timesheet_entries SET source = 'ai_agent' WHERE source = 'user_input'")
    op.execute("UPDATE timesheet_entries SET source = 'teams' WHERE source = 'teams_call'")
    op.execute("UPDATE timesheet_entries SET source = 'ai_agent' WHERE source = 'jira'")
    op.execute("UPDATE timesheet_entries SET source = 'ai_agent' WHERE source = 'calendar'")
    op.execute("UPDATE timesheet_entries SET source = 'ai_agent' WHERE source = 'kpi_kra'")
