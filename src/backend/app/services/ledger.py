from calendar import monthrange
from datetime import date
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import Account, Category, LedgerEntry
from app.schemas import EntryCreate, EntryPatch


def _account(db: Session, user_id: int, account_id: int, *, allow_archived: bool = False) -> Account:
    account = db.scalar(select(Account).where(Account.id == account_id, Account.user_id == user_id))
    if not account or (account.archived and not allow_archived):
        raise HTTPException(status_code=404, detail="Conta não encontrada ou arquivada.")
    return account


def _validate_refs(db: Session, user_id: int, kind: str, account_id: int, category_id: int | None, destination_id: int | None):
    account = _account(db, user_id, account_id)
    destination = None
    if kind == "Transferência":
        if not destination_id or destination_id == account_id:
            raise HTTPException(status_code=422, detail="Escolha uma conta de destino diferente da origem.")
        destination = _account(db, user_id, destination_id)
        if category_id is not None:
            raise HTTPException(status_code=422, detail="Transferências não precisam de categoria.")
    else:
        if destination_id is not None:
            raise HTTPException(status_code=422, detail="Somente transferências têm conta de destino.")
        if category_id is None:
            raise HTTPException(status_code=422, detail="Escolha uma categoria.")
        category = db.scalar(select(Category).where(Category.id == category_id, Category.user_id == user_id))
        if not category or category.kind != kind:
            raise HTTPException(status_code=422, detail="Categoria inválida para este tipo de lançamento.")
    return account, destination


def _balance_effect(db: Session, user_id: int, entry: LedgerEntry, direction: int = 1):
    if entry.scheduled:
        return
    account = _account(db, user_id, entry.account_id, allow_archived=True)
    amount = entry.amount_cents * direction
    if entry.kind == "Receita":
        account.balance_cents += amount
    elif entry.kind == "Despesa":
        account.balance_cents -= amount
    else:
        account.balance_cents -= amount
        target = _account(db, user_id, entry.destination_account_id, allow_archived=True)
        target.balance_cents += amount


def _add_months(value: date, months: int) -> date:
    month_index = value.month - 1 + months
    year = value.year + month_index // 12
    month = month_index % 12 + 1
    day = min(value.day, monthrange(year, month)[1])
    return date(year, month, day)


def serialize_entry(entry: LedgerEntry, accounts: dict[int, Account], categories: dict[int, Category]):
    account = accounts.get(entry.account_id)
    destination = accounts.get(entry.destination_account_id)
    category = categories.get(entry.category_id)
    return {
        "id": entry.id,
        "kind": entry.kind,
        "entry_date": entry.entry_date.isoformat(),
        "amount_cents": entry.amount_cents,
        "description": entry.description,
        "account_id": entry.account_id,
        "account_name": account.name if account else "Conta arquivada",
        "category_id": entry.category_id,
        "category_name": category.name if category else None,
        "destination_account_id": entry.destination_account_id,
        "destination_account_name": destination.name if destination else None,
        "scheduled": entry.scheduled,
        "installment_group": entry.installment_group,
        "installment_number": entry.installment_number,
        "installment_total": entry.installment_total,
    }


def _serialized_for_user(db: Session, entry: LedgerEntry, user_id: int):
    accounts = {row.id: row for row in db.scalars(select(Account).where(Account.user_id == user_id)).all()}
    categories = {row.id: row for row in db.scalars(select(Category).where(Category.user_id == user_id)).all()}
    return serialize_entry(entry, accounts, categories)


def create_entries(db: Session, user_id: int, payload: EntryCreate):
    description = payload.description.strip()
    if not description:
        raise HTTPException(status_code=422, detail="Informe uma descrição.")
    if payload.amount_cents < payload.installment_count:
        raise HTTPException(status_code=422, detail="O valor total precisa cobrir ao menos um centavo por parcela.")
    _validate_refs(db, user_id, payload.kind, payload.account_id, payload.category_id, payload.destination_account_id)
    group_id = str(uuid4()) if payload.installment_count > 1 else None
    base, remainder = divmod(payload.amount_cents, payload.installment_count)
    created = []
    for index in range(payload.installment_count):
        due_date = _add_months(payload.entry_date, index)
        amount = base + (1 if index < remainder else 0)
        scheduled = payload.scheduled or due_date > date.today()
        entry = LedgerEntry(
            user_id=user_id,
            kind=payload.kind,
            entry_date=due_date,
            amount_cents=amount,
            description=description,
            account_id=payload.account_id,
            category_id=payload.category_id,
            destination_account_id=payload.destination_account_id,
            scheduled=scheduled,
            installment_group=group_id,
            installment_number=index + 1 if group_id else None,
            installment_total=payload.installment_count if group_id else None,
        )
        db.add(entry)
        _balance_effect(db, user_id, entry)
        created.append(entry)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
    for entry in created:
        db.refresh(entry)
    return [_serialized_for_user(db, entry, user_id) for entry in created]


def list_entries(db: Session, user_id: int, date_from: date | None, date_to: date | None, include_scheduled: bool):
    query = select(LedgerEntry).where(LedgerEntry.user_id == user_id)
    if date_from:
        query = query.where(LedgerEntry.entry_date >= date_from)
    if date_to:
        query = query.where(LedgerEntry.entry_date <= date_to)
    if not include_scheduled:
        query = query.where(LedgerEntry.scheduled.is_(False))
    entries = db.scalars(query.order_by(LedgerEntry.entry_date.desc(), LedgerEntry.created_at.desc())).all()
    accounts = {row.id: row for row in db.scalars(select(Account).where(Account.user_id == user_id)).all()}
    categories = {row.id: row for row in db.scalars(select(Category).where(Category.user_id == user_id)).all()}
    return [serialize_entry(entry, accounts, categories) for entry in entries]


def update_entry(db: Session, user_id: int, entry_id: int, payload: EntryPatch):
    entry = db.scalar(select(LedgerEntry).where(LedgerEntry.id == entry_id, LedgerEntry.user_id == user_id))
    if not entry:
        raise HTTPException(status_code=404, detail="Lançamento não encontrado.")
    updates = payload.model_dump(exclude_unset=True)
    values = {
        "entry_date": updates.get("entry_date", entry.entry_date),
        "amount_cents": updates.get("amount_cents", entry.amount_cents),
        "description": updates.get("description", entry.description).strip(),
        "account_id": updates.get("account_id", entry.account_id),
        "category_id": updates.get("category_id", entry.category_id),
        "destination_account_id": updates.get("destination_account_id", entry.destination_account_id),
        "scheduled": updates.get("scheduled", entry.scheduled),
    }
    if not values["description"]:
        raise HTTPException(status_code=422, detail="Informe uma descrição.")
    _validate_refs(db, user_id, entry.kind, values["account_id"], values["category_id"], values["destination_account_id"])
    if values["entry_date"] > date.today() and not values["scheduled"]:
        values["scheduled"] = True
    _balance_effect(db, user_id, entry, direction=-1)
    for field, value in values.items():
        setattr(entry, field, value)
    _balance_effect(db, user_id, entry)
    db.commit()
    db.refresh(entry)
    return _serialized_for_user(db, entry, user_id)


def delete_entry(db: Session, user_id: int, entry_id: int):
    entry = db.scalar(select(LedgerEntry).where(LedgerEntry.id == entry_id, LedgerEntry.user_id == user_id))
    if not entry:
        raise HTTPException(status_code=404, detail="Lançamento não encontrado.")
    _balance_effect(db, user_id, entry, direction=-1)
    db.delete(entry)
    db.commit()


def realize_entry(db: Session, user_id: int, entry_id: int):
    entry = db.scalar(select(LedgerEntry).where(LedgerEntry.id == entry_id, LedgerEntry.user_id == user_id))
    if not entry:
        raise HTTPException(status_code=404, detail="Lançamento não encontrado.")
    if not entry.scheduled:
        raise HTTPException(status_code=409, detail="Este lançamento já está realizado.")
    if entry.entry_date > date.today():
        raise HTTPException(status_code=409, detail="Ainda não chegou a data deste lançamento.")
    entry.scheduled = False
    _balance_effect(db, user_id, entry)
    db.commit()
    db.refresh(entry)
    return _serialized_for_user(db, entry, user_id)
