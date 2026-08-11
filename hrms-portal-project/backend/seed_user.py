"""Seed demo users into the HRMS portal database for development."""
import asyncio
import uuid
import bcrypt

async def seed():
    from app.database.engine import get_engine, verify_db_connection
    from app.models.user import User
    from sqlalchemy.ext.asyncio import async_sessionmaker, AsyncSession
    from sqlalchemy import select, update

    await verify_db_connection()
    
    engine = get_engine()
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with session_factory() as session:
        password_hash = bcrypt.hashpw("password123".encode(), bcrypt.gensalt(rounds=12)).decode()

        # Check if primary user exists and update, or create
        result = await session.execute(select(User).where(User.id == uuid.UUID("00000000-0000-0000-0000-000000000001")))
        existing = result.scalar_one_or_none()
        
        if existing:
            # Update existing user to new name/email
            await session.execute(
                update(User)
                .where(User.id == uuid.UUID("00000000-0000-0000-0000-000000000001"))
                .values(
                    email="vaibhavr@byteridge.com",
                    name="Vaibhav Satish Rokde",
                    employee_id="EMP001",
                    role="admin",
                    timezone="Asia/Kolkata",
                    password_hash=password_hash,
                )
            )
            print("Updated user-001 to Vaibhav Satish Rokde (vaibhavr@byteridge.com)")
        else:
            # Create fresh users
            users = [
                User(
                    id=uuid.UUID("00000000-0000-0000-0000-000000000001"),
                    email="vaibhavr@byteridge.com",
                    name="Vaibhav Satish Rokde",
                    employee_id="EMP001",
                    password_hash=password_hash,
                    role="admin",
                    manager_name=None,
                    manager_email=None,
                    timezone="Asia/Kolkata",
                ),
                User(
                    id=uuid.UUID("00000000-0000-0000-0000-000000000002"),
                    email="bob@contoso.com",
                    name="Bob Smith",
                    employee_id="EMP002",
                    password_hash=password_hash,
                    role="user",
                    manager_name="Vaibhav Satish Rokde",
                    manager_email="vaibhavr@byteridge.com",
                    timezone="Asia/Kolkata",
                ),
            ]
            for user in users:
                session.add(user)
            print("Created 2 users")

        await session.commit()
        print("\nLogin credentials:")
        print("  - vaibhavr@byteridge.com / password123 (admin)")
        print("  - bob@contoso.com / password123 (user)")


if __name__ == "__main__":
    asyncio.run(seed())
