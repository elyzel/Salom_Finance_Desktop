import secrets

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import current_session, current_user
from app.core.config import ALLOWED_ORIGIN, COOKIE_NAME, COOKIE_SECURE, CSRF_COOKIE_NAME, SESSION_HOURS
from app.db.session import get_db
from app.models.entities import User, UserSession
from app.schemas import Credentials
from app.services import auth

router = APIRouter(prefix="/api")


def _client_key(request: Request):
    # The service binds to loopback; use only the direct peer, never forwarded headers.
    return request.client.host if request.client else "unknown"


def _check_origin(request: Request):
    origin = request.headers.get("origin")
    if origin and origin != ALLOWED_ORIGIN:
        raise HTTPException(status_code=403, detail="Origem não autorizada.")


def _check_csrf(request: Request, session: UserSession | None = None):
    _check_origin(request)
    cookie_value = request.cookies.get(CSRF_COOKIE_NAME)
    header_value = request.headers.get("x-csrf-token")
    if not cookie_value or not header_value:
        raise HTTPException(status_code=403, detail="Token de segurança ausente.")
    if session:
        valid = auth.valid_csrf(session, header_value)
    else:
        valid = secrets.compare_digest(cookie_value, header_value)
    if not valid:
        raise HTTPException(status_code=403, detail="Token de segurança inválido.")


def _set_session_cookies(response: Response, token: str, csrf: str):
    response.set_cookie(COOKIE_NAME, token, httponly=True, secure=COOKIE_SECURE, samesite="strict", max_age=SESSION_HOURS * 3600, path="/")
    response.set_cookie(CSRF_COOKIE_NAME, csrf, httponly=False, secure=COOKIE_SECURE, samesite="strict", max_age=SESSION_HOURS * 3600, path="/")


def _public_user(user: User):
    return {"id": user.id, "email": user.email}


@router.get("/auth/csrf")
def csrf_token(response: Response, request: Request):
    _check_origin(request)
    value = request.cookies.get(CSRF_COOKIE_NAME) or secrets.token_urlsafe(32)
    response.set_cookie(CSRF_COOKIE_NAME, value, httponly=False, secure=COOKIE_SECURE, samesite="strict", max_age=SESSION_HOURS * 3600, path="/")
    return {"csrf_token": value}


@router.post("/auth/register", status_code=201)
def register(payload: Credentials, request: Request, response: Response, db: Session = Depends(get_db)):
    _check_csrf(request)
    try:
        user = auth.register(db, payload.email, payload.password, _client_key(request))
    except PermissionError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    token, csrf = auth.create_session(db, user.id)
    _set_session_cookies(response, token, csrf)
    return {"user": _public_user(user)}


@router.post("/auth/login")
def login(payload: Credentials, request: Request, response: Response, db: Session = Depends(get_db)):
    _check_csrf(request)
    try:
        user = auth.authenticate(db, payload.email, payload.password, _client_key(request))
    except PermissionError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    token, csrf = auth.create_session(db, user.id)
    _set_session_cookies(response, token, csrf)
    return {"user": _public_user(user)}


@router.get("/auth/me")
def me(user: User = Depends(current_user)):
    return {"user": _public_user(user)}


@router.post("/auth/logout")
def logout(request: Request, response: Response, session: UserSession = Depends(current_session), db: Session = Depends(get_db)):
    _check_csrf(request, session)
    auth.revoke_session(db, session)
    response.delete_cookie(COOKIE_NAME, path="/", samesite="strict", secure=COOKIE_SECURE, httponly=True)
    response.delete_cookie(CSRF_COOKIE_NAME, path="/", samesite="strict", secure=COOKIE_SECURE)
    return {"ok": True}


@router.get("/health")
def health():
    return {"status": "ok"}
