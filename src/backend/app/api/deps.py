from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.config import COOKIE_NAME
from app.db.session import get_db
from app.models.entities import User, UserSession
from app.services.auth import resolve_session


def current_session(request: Request, db: Session = Depends(get_db)) -> UserSession:
    session = resolve_session(db, request.cookies.get(COOKIE_NAME))
    if not session:
        raise HTTPException(status_code=401, detail="Sessão encerrada.")
    if not db.get(User, session.user_id):
        raise HTTPException(status_code=401, detail="Sessão encerrada.")
    return session


def current_user(session: UserSession = Depends(current_session), db: Session = Depends(get_db)) -> User:
    user = db.get(User, session.user_id)
    if not user:
        raise HTTPException(status_code=401, detail="Sessão encerrada.")
    return user
