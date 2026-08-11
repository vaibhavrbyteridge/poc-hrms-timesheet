"""Reset all demo data for a fresh demo session.

Clears: timesheet_entries, todo_tasks, conversation_messages,
audit_logs, bot_messages, bot_sessions.
Preserves: users (needed for auth).

Usage: python reset_demo.py
"""
import sqlite3

db_path = './data/timesheet.db'
conn = sqlite3.connect(db_path)

tables_to_clear = [
    "timesheet_entries",
    "todo_tasks",
    "conversation_messages",
    "audit_logs",
    "bot_messages",
    "bot_sessions",
    "agent_memory",
]

print("=== Resetting HRMS demo data ===\n")

for table in tables_to_clear:
    try:
        cursor = conn.execute(f"DELETE FROM {table}")
        print(f"  ✅ {table}: {cursor.rowcount} rows deleted")
    except Exception as e:
        print(f"  ⚠️  {table}: {e}")

conn.commit()
conn.close()

print("\n=== Done! All data cleared for fresh demo. ===")
print("Users table preserved (needed for login).")
print("Restart both servers to complete the reset.")
