"""User service - Business logic for user management."""
import hashlib
import uuid
from typing import Optional, List
from sqlalchemy.orm import Session
from database.models import User


def _hash_password(password: str) -> str:
    """Simple SHA-256 hash for the simulator (not for production)."""
    return hashlib.sha256(password.encode()).hexdigest()


def _verify_password(password: str, hashed: str) -> bool:
    """Verify password against hash."""
    return _hash_password(password) == hashed


class UserService:
    """Handles user-related business logic."""

    def __init__(self, db: Session):
        self.db = db

    def authenticate(self, email: str, password: str) -> Optional[User]:
        """Authenticate a user with email and password."""
        user = self.db.query(User).filter(User.email == email).first()
        if user and _verify_password(password, user.password_hash):
            return user
        return None

    def get_user(self, user_id: str) -> Optional[User]:
        """Get a user by ID."""
        return self.db.query(User).filter(User.id == user_id).first()

    def get_user_by_email(self, email: str) -> Optional[User]:
        """Get a user by email."""
        return self.db.query(User).filter(User.email == email).first()

    def get_all_users(self, include_bots: bool = False) -> List[User]:
        """Get all active users."""
        query = self.db.query(User).filter(User.is_active == True)
        if not include_bots:
            query = query.filter(User.role != "bot")
        return query.all()

    def create_user(
        self,
        email: str,
        display_name: str,
        password: str,
        role: str = "user",
        job_title: Optional[str] = None,
        department: Optional[str] = None,
    ) -> User:
        """Create a new user."""
        user = User(
            id=str(uuid.uuid4()),
            email=email,
            display_name=display_name,
            password_hash=_hash_password(password),
            role=role,
            job_title=job_title,
            department=department,
        )
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        return user

    def update_status(self, user_id: str, status: str) -> Optional[User]:
        """Update user's online status."""
        user = self.db.query(User).filter(User.id == user_id).first()
        if not user:
            return None
        user.status = status
        self.db.commit()
        self.db.refresh(user)
        return user

    def search_users(self, query: str) -> List[User]:
        """Search users by name or email."""
        return (
            self.db.query(User)
            .filter(
                User.is_active == True,
                (User.display_name.ilike(f"%{query}%")) | (User.email.ilike(f"%{query}%"))
            )
            .all()
        )
