"""Script to migrate source column values to new standardized values.

Run this script to update existing data in the database:
    python migrate_source_values.py
"""
import sqlite3
import os

def main():
    db_path = 'data/timesheet.db'
    if not os.path.exists(db_path):
        print(f'Database not found at {db_path}')
        return

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    print("Migrating source column values...")
    print()

    # Update todo_tasks source values
    cursor.execute("UPDATE todo_tasks SET source = 'teams_call' WHERE source = 'teams'")
    print(f"todo_tasks: teams -> teams_call: {cursor.rowcount} rows updated")

    cursor.execute("UPDATE todo_tasks SET source = 'user_input' WHERE source = 'manual'")
    print(f"todo_tasks: manual -> user_input: {cursor.rowcount} rows updated")

    # Update timesheet_entries source values
    cursor.execute("UPDATE timesheet_entries SET source = 'user_input' WHERE source = 'web'")
    print(f"timesheet_entries: web -> user_input: {cursor.rowcount} rows updated")

    cursor.execute("UPDATE timesheet_entries SET source = 'teams_call' WHERE source = 'teams'")
    print(f"timesheet_entries: teams -> teams_call: {cursor.rowcount} rows updated")

    cursor.execute("UPDATE timesheet_entries SET source = 'user_input' WHERE source = 'ai_suggested'")
    print(f"timesheet_entries: ai_suggested -> user_input: {cursor.rowcount} rows updated")

    cursor.execute("UPDATE timesheet_entries SET source = 'user_input' WHERE source = 'ai_agent'")
    print(f"timesheet_entries: ai_agent -> user_input: {cursor.rowcount} rows updated")

    conn.commit()

    # Verify the update
    print()
    print("Current source values in todo_tasks:")
    cursor.execute("SELECT source, COUNT(*) FROM todo_tasks GROUP BY source")
    for row in cursor.fetchall():
        print(f"  {row[0]}: {row[1]} rows")

    print()
    print("Current source values in timesheet_entries:")
    cursor.execute("SELECT source, COUNT(*) FROM timesheet_entries GROUP BY source")
    for row in cursor.fetchall():
        print(f"  {row[0]}: {row[1]} rows")

    conn.close()
    print()
    print("Migration complete!")


if __name__ == "__main__":
    main()
