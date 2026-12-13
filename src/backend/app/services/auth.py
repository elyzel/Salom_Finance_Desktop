import hashlib
import hmac
import secrets
from datetime import timedelta

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import SECRET_KEY, SESSION_HOURS
from app.models.entities import LoginAttempt, User, UserSession, utc_now
from app.repositories import users

_hasher = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2)
_DUMMY_HASH = _hasher.hash("not-a-real-user-password")
_WINDOW = timedelta(minutes=15)
_MAX_ATTEMPTS = 5


def normalize_email(email: str) -> str:
    value = email.strip().lower()
    if "@" not in value or value.startswith("@") or value.endswith("@"):
        raise ValueError("Informe um e-mail válido.")
    return value


def _rate_key(email: str, client: str) -> str:
    return hmac.new(SECRET_KEY.encode(), f"{email}|{client}".encode(), hashlib.sha256).hexdigest()


def _check_rate_limit(db: Session, key: str):
    now = utc_now()
    attempt = db.get(LoginAttempt, key)
    started = attempt.window_started_at if attempt else None
    if started and started.tzinfo is None:
        started = started.replace(tzinfo=now.tzinfo)
    if attempt and started and now - started < _WINDOW and attempt.attempts >= _MAX_ATTEMPTS:
        raise PermissionError("Muitas tentativas. Aguarde 15 minutos e tente novamente.")


def _record_failure(db: Session, key: str):
    now = utc_now()
    attempt = db.get(LoginAttempt, key)
    started = attempt.window_started_at if attempt else None
    if started and started.tzinfo is None:
        started = started.replace(tzinfo=now.tzinfo)
    if not attempt or not started or now - started >= _WINDOW:
        attempt = LoginAttempt(key_hash=key, attempts=0, window_started_at=now)
        db.add(attempt)
    attempt.attempts += 1


def _clear_failures(db: Session, key: str):
    db.execute(delete(LoginAttempt).where(LoginAttempt.key_hash == key))


def register(db: Session, email: str, password: str, client: str):
    email = normalize_email(email)
    if email == "admin@salom.local":
        raise ValueError("Esse e-mail é reservado para o acesso local de administração.")
    key = _rate_key(email, client)
    _check_rate_limit(db, key)
    if users.get_by_email(db, email):
        _record_failure(db, key)
        db.commit()
        raise ValueError("Não foi possível criar a conta com esses dados.")
    user = users.add(db, email, _hasher.hash(password))
    _clear_failures(db, key)
    db.commit()
    return user


def local_admin(db: Session):
    email = "admin@salom.local"
    user = users.get_by_email(db, email)
    if user:
        return user
    user = users.add(db, email, _hasher.hash(secrets.token_urlsafe(48)))
    db.commit()
    return user


def authenticate(db: Session, email: str, password: str, client: str):
    email = normalize_email(email)
    key = _rate_key(email, client)
    _check_rate_limit(db, key)
    user = users.get_by_email(db, email)
    stored_hash = user.password_hash if user else _DUMMY_HASH
    try:
        valid = _hasher.verify(stored_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        valid = False
    if not user or not valid:
        _record_failure(db, key)
        db.commit()
        raise ValueError("E-mail ou senha inválidos.")
    _clear_failures(db, key)
    db.commit()
    return user


def create_session(db: Session, user_id: int):
    token = secrets.token_urlsafe(32)
    csrf = secrets.token_urlsafe(32)
    session = UserSession(
        user_id=user_id,
        token_hash=hashlib.sha256(token.encode()).hexdigest(),
        csrf_hash=hashlib.sha256(csrf.encode()).hexdigest(),
        expires_at=utc_now() + timedelta(hours=SESSION_HOURS),
    )
    db.add(session)
    db.commit()
    return token, csrf


def resolve_session(db: Session, token: str | None):
    if not token:
        return None
    digest = hashlib.sha256(token.encode()).hexdigest()
    session = db.scalar(select(UserSession).where(UserSession.token_hash == digest))
    expires = session.expires_at if session else None
    if expires and expires.tzinfo is None:
        expires = expires.replace(tzinfo=utc_now().tzinfo)
    if not session or expires <= utc_now():
        if session:
            db.delete(session)
            db.commit()
        return None
    return session


def valid_csrf(session: UserSession, token: str | None):
    if not token:
        return False
    digest = hashlib.sha256(token.encode()).hexdigest()
    return hmac.compare_digest(session.csrf_hash, digest)


def revoke_session(db: Session, session: UserSession):
    db.delete(session)
    db.commit()
