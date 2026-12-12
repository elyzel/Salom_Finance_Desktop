from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import User


def get_by_email(db: Session, email: str):
    return db.scalar(select(User).where(User.email == email))


def add(db: Session, email: str, password_hash: str):
    user = User(email=email, password_hash=password_hash)
    db.add(user)
    db.flush()
    return user
