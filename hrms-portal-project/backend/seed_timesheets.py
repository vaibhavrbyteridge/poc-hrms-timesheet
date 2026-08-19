"""Seed sample timesheet entries for demo purposes.

Creates 10 days of realistic timesheet data for user vaibhavr@byteridge.com
starting from August 2026 with varying hours and different types of work.
"""
import asyncio
import uuid
from datetime import date, datetime
from decimal import Decimal

# Sample data representing realistic work patterns
SAMPLE_ENTRIES = [
    # August 3, 2026 (Monday) - Heavy coding day
    {
        "entry_date": date(2026, 8, 3),
        "entries": [
            {
                "jira_ref": "HRMS-101",
                "description": "Implemented user authentication flow with JWT tokens",
                "hours": Decimal("4.0"),
                "source": "web",
                "status": "submitted",
            },
            {
                "jira_ref": "HRMS-102",
                "description": "Code review for timesheet submission feature",
                "hours": Decimal("2.0"),
                "source": "web",
                "status": "submitted",
            },
            {
                "jira_ref": "HRMS-103",
                "description": "Team standup and sprint planning meeting",
                "hours": Decimal("1.5"),
                "source": "teams",
                "status": "submitted",
            },
        ],
    },
    # August 4, 2026 (Tuesday) - Meeting heavy day
    {
        "entry_date": date(2026, 8, 4),
        "entries": [
            {
                "jira_ref": "HRMS-104",
                "description": "Architecture discussion for AI agent integration",
                "hours": Decimal("3.0"),
                "source": "teams",
                "status": "submitted",
            },
            {
                "jira_ref": "HRMS-105",
                "description": "Fixed bug in calendar event fetching",
                "hours": Decimal("2.5"),
                "source": "web",
                "status": "submitted",
            },
            {
                "jira_ref": "HRMS-106",
                "description": "Documentation update for API endpoints",
                "hours": Decimal("1.0"),
                "source": "web",
                "status": "submitted",
            },
        ],
    },
    # August 5, 2026 (Wednesday) - Focused development
    {
        "entry_date": date(2026, 8, 5),
        "entries": [
            {
                "jira_ref": "HRMS-107",
                "description": "Built calendar view component for timesheet management",
                "hours": Decimal("5.0"),
                "source": "ai_suggested",
                "status": "approved",
            },
            {
                "jira_ref": "HRMS-108",
                "description": "Unit tests for timesheet CRUD operations",
                "hours": Decimal("2.5"),
                "source": "web",
                "status": "approved",
            },
        ],
    },
    # August 6, 2026 (Thursday) - Mixed work
    {
        "entry_date": date(2026, 8, 6),
        "entries": [
            {
                "jira_ref": "HRMS-109",
                "description": "Integrated Microsoft Graph API for calendar sync",
                "hours": Decimal("4.0"),
                "source": "web",
                "status": "approved",
            },
            {
                "jira_ref": "HRMS-110",
                "description": "Performance optimization for database queries",
                "hours": Decimal("2.0"),
                "source": "ai_agent",
                "status": "approved",
            },
            {
                "jira_ref": "HRMS-111",
                "description": "Security review meeting with DevOps team",
                "hours": Decimal("1.0"),
                "source": "teams",
                "status": "approved",
            },
        ],
    },
    # August 7, 2026 (Friday) - Light day
    {
        "entry_date": date(2026, 8, 7),
        "entries": [
            {
                "jira_ref": "HRMS-112",
                "description": "Sprint retrospective and demo preparation",
                "hours": Decimal("2.0"),
                "source": "teams",
                "status": "submitted",
            },
            {
                "jira_ref": "HRMS-113",
                "description": "Bug fixes from QA feedback",
                "hours": Decimal("3.0"),
                "source": "web",
                "status": "submitted",
            },
            {
                "jira_ref": "HRMS-114",
                "description": "Knowledge transfer session for new team member",
                "hours": Decimal("1.5"),
                "source": "teams",
                "status": "submitted",
            },
        ],
    },
    # August 10, 2026 (Monday) - Full workday
    {
        "entry_date": date(2026, 8, 10),
        "entries": [
            {
                "jira_ref": "HRMS-115",
                "description": "Implemented Jira ticket synchronization module",
                "hours": Decimal("4.5"),
                "source": "web",
                "status": "draft",
            },
            {
                "jira_ref": "HRMS-116",
                "description": "Frontend styling improvements for dashboard",
                "hours": Decimal("2.0"),
                "source": "ai_suggested",
                "status": "draft",
            },
            {
                "jira_ref": "HRMS-117",
                "description": "Daily standup and backlog grooming",
                "hours": Decimal("1.0"),
                "source": "teams",
                "status": "draft",
            },
        ],
    },
    # August 11, 2026 (Tuesday) - Overtime day
    {
        "entry_date": date(2026, 8, 11),
        "entries": [
            {
                "jira_ref": "HRMS-118",
                "description": "Critical hotfix for production authentication issue",
                "hours": Decimal("5.0"),
                "source": "web",
                "status": "approved",
            },
            {
                "jira_ref": "HRMS-119",
                "description": "Post-incident review and documentation",
                "hours": Decimal("2.0"),
                "source": "teams",
                "status": "approved",
            },
            {
                "jira_ref": "HRMS-120",
                "description": "Implemented monitoring alerts for auth service",
                "hours": Decimal("3.0"),
                "source": "web",
                "status": "approved",
            },
        ],
    },
    # August 12, 2026 (Wednesday) - Normal day
    {
        "entry_date": date(2026, 8, 12),
        "entries": [
            {
                "jira_ref": "HRMS-121",
                "description": "Built AI chat interface components",
                "hours": Decimal("4.0"),
                "source": "ai_agent",
                "status": "submitted",
            },
            {
                "jira_ref": "HRMS-122",
                "description": "Integration testing for Teams webhook",
                "hours": Decimal("2.5"),
                "source": "web",
                "status": "submitted",
            },
            {
                "jira_ref": "HRMS-123",
                "description": "Cross-team sync meeting",
                "hours": Decimal("1.0"),
                "source": "teams",
                "status": "submitted",
            },
        ],
    },
    # August 13, 2026 (Thursday) - Documentation day
    {
        "entry_date": date(2026, 8, 13),
        "entries": [
            {
                "jira_ref": "HRMS-124",
                "description": "API documentation and OpenAPI spec updates",
                "hours": Decimal("3.5"),
                "source": "web",
                "status": "draft",
            },
            {
                "jira_ref": "HRMS-125",
                "description": "User guide creation for timesheet features",
                "hours": Decimal("2.5"),
                "source": "web",
                "status": "draft",
            },
            {
                "jira_ref": "HRMS-126",
                "description": "Team training session on new features",
                "hours": Decimal("1.5"),
                "source": "teams",
                "status": "draft",
            },
        ],
    },
    # August 14, 2026 (Friday) - Short day
    {
        "entry_date": date(2026, 8, 14),
        "entries": [
            {
                "jira_ref": "HRMS-127",
                "description": "Sprint demo to stakeholders",
                "hours": Decimal("2.0"),
                "source": "teams",
                "status": "draft",
            },
            {
                "jira_ref": "HRMS-128",
                "description": "Code cleanup and technical debt reduction",
                "hours": Decimal("2.5"),
                "source": "web",
                "status": "draft",
            },
            {
                "jira_ref": "HRMS-129",
                "description": "Sprint planning for next iteration",
                "hours": Decimal("1.5"),
                "source": "teams",
                "status": "draft",
            },
        ],
    },
]


async def seed():
    """Seed timesheet entries for the demo user."""
    from app.database.engine import get_engine, verify_db_connection
    from app.models.timesheet import TimesheetEntry
    from app.models.user import User
    from sqlalchemy.ext.asyncio import async_sessionmaker, AsyncSession
    from sqlalchemy import select, delete

    await verify_db_connection()

    engine = get_engine()
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with session_factory() as session:
        # Get the demo user
        result = await session.execute(
            select(User).where(User.email == "vaibhavr@byteridge.com")
        )
        user = result.scalar_one_or_none()

        if not user:
            print("Error: User vaibhavr@byteridge.com not found. Run seed_user.py first.")
            return

        print(f"Found user: {user.name} ({user.email})")

        # Clear existing timesheet entries for this user in August 2026
        await session.execute(
            delete(TimesheetEntry).where(
                TimesheetEntry.user_id == user.id,
                TimesheetEntry.entry_date >= date(2026, 8, 1),
                TimesheetEntry.entry_date <= date(2026, 8, 31),
            )
        )
        print("Cleared existing August 2026 entries")

        # Create new entries
        total_entries = 0
        total_hours = Decimal("0.0")

        for day_data in SAMPLE_ENTRIES:
            entry_date = day_data["entry_date"]
            for entry_data in day_data["entries"]:
                entry = TimesheetEntry(
                    id=uuid.uuid4(),
                    user_id=user.id,
                    entry_date=entry_date,
                    jira_ref=entry_data["jira_ref"],
                    description=entry_data["description"],
                    hours=entry_data["hours"],
                    source=entry_data["source"],
                    status=entry_data["status"],
                    created_at=datetime.utcnow(),
                    updated_at=datetime.utcnow(),
                )
                session.add(entry)
                total_entries += 1
                total_hours += entry_data["hours"]

            day_hours = sum(e["hours"] for e in day_data["entries"])
            print(f"  {entry_date}: {len(day_data['entries'])} entries, {day_hours}h")

        await session.commit()

        print(f"\n✅ Created {total_entries} timesheet entries")
        print(f"📊 Total hours: {total_hours}h across 10 working days")
        print(f"📅 Date range: August 3-14, 2026")
        print("\nEntry status breakdown:")
        
        # Count by status
        status_counts = {"draft": 0, "submitted": 0, "approved": 0}
        for day_data in SAMPLE_ENTRIES:
            for entry_data in day_data["entries"]:
                status_counts[entry_data["status"]] += 1
        
        for status, count in status_counts.items():
            print(f"  - {status}: {count} entries")


if __name__ == "__main__":
    asyncio.run(seed())
