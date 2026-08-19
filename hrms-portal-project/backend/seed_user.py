"""Seed demo users into the HRMS portal database for development.

User roles:
- user: Regular employee, can view and complete their own KPIs
- manager: Can create quarters and manage KPIs for the team
- admin: Full system access (not used for KPI management)
"""
import asyncio
import uuid
import bcrypt

async def seed():
    from app.database.engine import get_engine, verify_db_connection
    from app.models.user import User
    from sqlalchemy.ext.asyncio import async_sessionmaker, AsyncSession
    from sqlalchemy import select, update, delete

    await verify_db_connection()
    
    engine = get_engine()
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with session_factory() as session:
        password_hash = bcrypt.hashpw("password123".encode(), bcrypt.gensalt(rounds=12)).decode()

        # Delete old user-002 and any existing gauravs user first to avoid email conflicts
        await session.execute(
            delete(User).where(User.id == uuid.UUID("00000000-0000-0000-0000-000000000002"))
        )
        await session.execute(
            delete(User).where(User.email == "gauravs@byteridge.com")
        )
        await session.flush()
        
        # Check if primary user exists and update, or create
        result = await session.execute(select(User).where(User.id == uuid.UUID("00000000-0000-0000-0000-000000000001")))
        existing = result.scalar_one_or_none()
        
        if existing:
            # Update existing user to employee role with manager reference
            await session.execute(
                update(User)
                .where(User.id == uuid.UUID("00000000-0000-0000-0000-000000000001"))
                .values(
                    email="vaibhavr@byteridge.com",
                    name="Vaibhav Satish Rokde",
                    employee_id="EMP001",
                    role="user",  # Employee role
                    manager_name="Gaurav Sharma",
                    manager_email="gauravs@byteridge.com",
                    timezone="Asia/Kolkata",
                    password_hash=password_hash,
                )
            )
            print("Updated user-001: Vaibhav Satish Rokde (vaibhavr@byteridge.com) - Employee")
        else:
            # Create employee user
            employee = User(
                id=uuid.UUID("00000000-0000-0000-0000-000000000001"),
                email="vaibhavr@byteridge.com",
                name="Vaibhav Satish Rokde",
                employee_id="EMP001",
                password_hash=password_hash,
                role="user",  # Employee role
                manager_name="Gaurav Sharma",
                manager_email="gauravs@byteridge.com",
                timezone="Asia/Kolkata",
            )
            session.add(employee)
            print("Created user-001: Vaibhav Satish Rokde (vaibhavr@byteridge.com) - Employee")
        
        # Create manager user
        manager = User(
            id=uuid.UUID("00000000-0000-0000-0000-000000000002"),
            email="gauravs@byteridge.com",
            name="Gaurav Sharma",
            employee_id="EMP002",
            password_hash=password_hash,
            role="manager",  # Manager role - can manage KPIs
            manager_name=None,
            manager_email=None,
            timezone="Asia/Kolkata",
        )
        session.add(manager)
        print("Created user-002: Gaurav Sharma (gauravs@byteridge.com) - Manager")

        await session.commit()
        print("\nLogin credentials:")
        print("  - vaibhavr@byteridge.com / password123 (employee)")
        print("  - gauravs@byteridge.com / password123 (manager - can manage KPIs)")


if __name__ == "__main__":
    asyncio.run(seed())
