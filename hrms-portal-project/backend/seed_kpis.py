"""Seed sample KPI data for demo purposes.

Creates a Q3 2026 quarter with sample KPIs for testing.
"""
import asyncio
import uuid
from datetime import date, datetime


async def seed():
    """Seed KPI data."""
    from app.database.engine import get_engine, verify_db_connection
    from app.models.kpi import KPIQuarter, KPIDefinition
    from app.models.user import User
    from sqlalchemy.ext.asyncio import async_sessionmaker, AsyncSession
    from sqlalchemy import select, delete

    await verify_db_connection()

    engine = get_engine()
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with session_factory() as session:
        # Get manager user (who creates KPIs)
        result = await session.execute(
            select(User).where(User.email == "gauravs@byteridge.com")
        )
        manager_user = result.scalar_one_or_none()

        if not manager_user:
            # Fallback to admin user if manager doesn't exist
            result = await session.execute(
                select(User).where(User.email == "vaibhavr@byteridge.com")
            )
            manager_user = result.scalar_one_or_none()
            
        if not manager_user:
            print("Error: No manager or admin user found. Run seed_user.py first.")
            return

        print(f"Found creator user: {manager_user.name} ({manager_user.role})")

        # Clear existing KPI data in correct order (due to FK constraints)
        from app.models.kpi import KPICompletion, KPIDefinition
        await session.execute(delete(KPICompletion))
        await session.execute(delete(KPIDefinition))
        await session.execute(delete(KPIQuarter))
        print("Cleared existing KPI data")

        # Create Q3 2026 quarter
        q3_2026 = KPIQuarter(
            id=uuid.uuid4(),
            name="Q3 2026",
            year=2026,
            quarter=3,
            start_date=date(2026, 7, 1),
            end_date=date(2026, 9, 30),
            mandatory_count=2,
            is_active=True,
            created_by=manager_user.id,
            created_at=datetime.utcnow(),
        )
        session.add(q3_2026)
        await session.flush()

        print(f"Created quarter: {q3_2026.name}")

        # Sample KPIs for Q3 2026
        kpis = [
            {
                "title": "Complete AWS Solutions Architect Certification",
                "description": "Obtain the AWS Solutions Architect Associate certification to enhance cloud architecture skills.",
                "is_mandatory": True,
                "order_index": 1,
            },
            {
                "title": "Lead a Technical Design Review",
                "description": "Lead at least one technical design review session for a major feature or system component.",
                "is_mandatory": True,
                "order_index": 2,
            },
            {
                "title": "Mentor Junior Developer",
                "description": "Provide mentorship to a junior team member, including code reviews and pair programming sessions.",
                "is_mandatory": False,
                "order_index": 3,
            },
            {
                "title": "Contribute to Internal Documentation",
                "description": "Create or significantly update at least 3 pages of internal technical documentation.",
                "is_mandatory": False,
                "order_index": 4,
            },
            {
                "title": "Present at Team Knowledge Sharing",
                "description": "Prepare and deliver a 30-minute presentation on a technical topic to the team.",
                "is_mandatory": False,
                "order_index": 5,
            },
            {
                "title": "Improve Code Coverage",
                "description": "Increase unit test coverage on assigned modules by at least 15%.",
                "is_mandatory": False,
                "order_index": 6,
            },
        ]

        for kpi_data in kpis:
            kpi = KPIDefinition(
                id=uuid.uuid4(),
                quarter_id=q3_2026.id,
                title=kpi_data["title"],
                description=kpi_data["description"],
                is_mandatory=kpi_data["is_mandatory"],
                order_index=kpi_data["order_index"],
                created_at=datetime.utcnow(),
            )
            session.add(kpi)
            status = "🔴 Mandatory" if kpi_data["is_mandatory"] else "⚪ Optional"
            print(f"  {status}: {kpi_data['title']}")

        await session.commit()

        print(f"\n✅ Created {len(kpis)} KPIs for Q3 2026")
        print(f"📊 Mandatory count: {q3_2026.mandatory_count}")
        print(f"📅 Period: {q3_2026.start_date} to {q3_2026.end_date}")


if __name__ == "__main__":
    asyncio.run(seed())
