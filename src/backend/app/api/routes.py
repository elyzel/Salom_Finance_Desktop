import secrets
from datetime import date
from ipaddress import ip_address

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import current_session, current_user
from app.core.config import ALLOWED_ORIGIN, COOKIE_NAME, COOKIE_SECURE, CSRF_COOKIE_NAME, SESSION_HOURS
from app.db.session import get_db
from app.models.entities import Account, Category, User, UserSession
from app.schemas import AccountCreate, AccountPatch, BudgetUpdate, CategoryCreate, Credentials, EntryCreate, EntryPatch, ImportConfirm, ThemePreferenceUpdate
from app.services import auth
from app.services import ledger
from app.services import preferences
from app.services import planning
from app.services import statement_imports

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


def csrf_protected_session(request: Request, session: UserSession = Depends(current_session)):
    _check_csrf(request, session)
    return session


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


@router.post("/auth/admin")
def admin_login(request: Request, response: Response, db: Session = Depends(get_db)):
    _check_csrf(request)
    try:
        is_local = bool(request.client and ip_address(request.client.host).is_loopback)
    except ValueError:
        is_local = False
    if not is_local:
        raise HTTPException(status_code=403, detail="O acesso admin está disponível somente neste computador.")
    user = auth.local_admin(db)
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


@router.get("/preferences/theme")
def get_theme_preference(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return {"mode": preferences.get_theme_mode(db, user.id)}


@router.put("/preferences/theme")
def set_theme_preference(payload: ThemePreferenceUpdate, user: User = Depends(current_user), _session: UserSession = Depends(csrf_protected_session), db: Session = Depends(get_db)):
    return {"mode": preferences.set_theme_mode(db, user.id, payload.mode)}


@router.get("/budget")
def get_budget(period: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return planning.get_budget(db, user.id, period)


@router.put("/budget")
def put_budget(period: str, payload: BudgetUpdate, user: User = Depends(current_user), _session: UserSession = Depends(csrf_protected_session), db: Session = Depends(get_db)):
    return planning.update_budget(db, user.id, period, payload)


@router.get("/dashboard")
def dashboard(period: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return planning.get_dashboard(db, user, period)


@router.post("/imports/preview")
async def imports_preview(
    account_id: int,
    request: Request,
    filename: str = Query(min_length=1, max_length=255),
    user: User = Depends(current_user),
    _session: UserSession = Depends(csrf_protected_session),
    db: Session = Depends(get_db),
):
    from app.services.statement_imports import MAX_FILE_BYTES

    content = bytearray()
    async for chunk in request.stream():
        if len(content) + len(chunk) > MAX_FILE_BYTES:
            raise HTTPException(status_code=413, detail="O arquivo excede o limite de 5 MB.")
        content.extend(chunk)
    return statement_imports.preview_statement(db, user.id, account_id, filename, bytes(content))


@router.post("/imports/confirm")
def imports_confirm(payload: ImportConfirm, user: User = Depends(current_user), _session: UserSession = Depends(csrf_protected_session), db: Session = Depends(get_db)):
    return statement_imports.confirm_statement(db, user.id, payload)


@router.get("/imports/rules")
def import_rules(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return statement_imports.list_rules(db, user.id)


@router.delete("/imports/rules/{rule_id}", status_code=204)
def remove_import_rule(rule_id: int, user: User = Depends(current_user), _session: UserSession = Depends(csrf_protected_session), db: Session = Depends(get_db)):
    statement_imports.delete_rule(db, user.id, rule_id)
    return Response(status_code=204)


@router.get("/accounts")
def accounts(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Account).where(Account.user_id == user.id).order_by(Account.archived, Account.name)).all()
    return [{"id": row.id, "name": row.name, "balance_cents": row.balance_cents, "opening_balance_cents": row.opening_balance_cents, "archived": row.archived} for row in rows]


@router.post("/accounts", status_code=201)
def create_account(payload: AccountCreate, user: User = Depends(current_user), _session: UserSession = Depends(csrf_protected_session), db: Session = Depends(get_db)):
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="Informe o nome da conta.")
    account = Account(user_id=user.id, name=name, opening_balance_cents=payload.opening_balance_cents, balance_cents=payload.opening_balance_cents)
    db.add(account)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Já existe uma conta com esse nome.") from exc
    db.refresh(account)
    return {"id": account.id, "name": account.name, "balance_cents": account.balance_cents, "opening_balance_cents": account.opening_balance_cents, "archived": account.archived}


@router.patch("/accounts/{account_id}")
def update_account(account_id: int, payload: AccountPatch, user: User = Depends(current_user), _session: UserSession = Depends(csrf_protected_session), db: Session = Depends(get_db)):
    account = db.scalar(select(Account).where(Account.id == account_id, Account.user_id == user.id))
    if not account:
        raise HTTPException(status_code=404, detail="Conta não encontrada.")
    changes = payload.model_dump(exclude_unset=True)
    if "name" in changes:
        name = changes["name"].strip()
        if not name:
            raise HTTPException(status_code=422, detail="Informe o nome da conta.")
        account.name = name
    if "archived" in changes:
        account.archived = changes["archived"]
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Já existe uma conta com esse nome.") from exc
    db.refresh(account)
    return {"id": account.id, "name": account.name, "balance_cents": account.balance_cents, "opening_balance_cents": account.opening_balance_cents, "archived": account.archived}


@router.get("/categories")
def categories(kind: str | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)):
    query = select(Category).where(Category.user_id == user.id)
    if kind:
        query = query.where(Category.kind == kind)
    rows = db.scalars(query.order_by(Category.kind, Category.name)).all()
    return [{"id": row.id, "name": row.name, "kind": row.kind, "color": row.color} for row in rows]


@router.post("/categories", status_code=201)
def create_category(payload: CategoryCreate, user: User = Depends(current_user), _session: UserSession = Depends(csrf_protected_session), db: Session = Depends(get_db)):
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="Informe o nome da categoria.")
    category = Category(user_id=user.id, name=name, kind=payload.kind, color=payload.color)
    db.add(category)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Essa categoria já existe para o tipo selecionado.") from exc
    db.refresh(category)
    return {"id": category.id, "name": category.name, "kind": category.kind, "color": category.color}


@router.get("/entries")
def entries(date_from: date | None = None, date_to: date | None = None, include_scheduled: bool = True, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if date_from and date_to and date_from > date_to:
        raise HTTPException(status_code=422, detail="O período inicial precisa ser anterior ao final.")
    return ledger.list_entries(db, user.id, date_from, date_to, include_scheduled)


@router.post("/entries", status_code=201)
def create_entry(payload: EntryCreate, user: User = Depends(current_user), _session: UserSession = Depends(csrf_protected_session), db: Session = Depends(get_db)):
    try:
        return ledger.create_entries(db, user.id, payload)
    except Exception:
        db.rollback()
        raise


@router.patch("/entries/{entry_id}")
def update_entry(entry_id: int, payload: EntryPatch, user: User = Depends(current_user), _session: UserSession = Depends(csrf_protected_session), db: Session = Depends(get_db)):
    try:
        return ledger.update_entry(db, user.id, entry_id, payload)
    except Exception:
        db.rollback()
        raise


@router.delete("/entries/{entry_id}", status_code=204)
def delete_entry(entry_id: int, user: User = Depends(current_user), _session: UserSession = Depends(csrf_protected_session), db: Session = Depends(get_db)):
    try:
        ledger.delete_entry(db, user.id, entry_id)
    except Exception:
        db.rollback()
        raise
    return Response(status_code=204)


@router.post("/entries/{entry_id}/realize")
def realize_entry(entry_id: int, user: User = Depends(current_user), _session: UserSession = Depends(csrf_protected_session), db: Session = Depends(get_db)):
    try:
        return ledger.realize_entry(db, user.id, entry_id)
    except Exception:
        db.rollback()
        raise
