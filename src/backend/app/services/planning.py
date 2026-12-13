import re
from calendar import monthrange
from datetime import date

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import Account, BudgetPlan, Category, LedgerEntry, User

INCOME_ROW = "__receita_fixa__"
INVESTMENT_ROW = "__investimento_planejado__"


def _month_range(period: str) -> tuple[date, date]:
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", period):
        raise HTTPException(status_code=422, detail="O período deve estar no formato AAAA-MM.")
    year, month = map(int, period.split("-"))
    return date(year, month, 1), date(year, month, monthrange(year, month)[1])


def get_budget(db: Session, user_id: int, period: str):
    _month_range(period)
    rows = db.scalars(select(BudgetPlan).where(BudgetPlan.user_id == user_id, BudgetPlan.period == period).order_by(BudgetPlan.id)).all()
    return _serialize_budget(rows)


def _serialize_budget(rows: list[BudgetPlan]):
    return {
        "fixed_income_cents": sum(row.planned_cents for row in rows if row.kind == "income"),
        "fixed_expenses": [{"id": row.id, "name": row.name, "planned_cents": row.planned_cents} for row in rows if row.kind == "fixed_expense"],
        "planned_investment_cents": sum(row.planned_cents for row in rows if row.kind == "investment"),
    }


def update_budget(db: Session, user_id: int, period: str, payload):
    _month_range(period)
    names = [item.name.strip() for item in payload.fixed_expenses]
    if any(not name or name in {INCOME_ROW, INVESTMENT_ROW} for name in names):
        raise HTTPException(status_code=422, detail="Informe nomes válidos para as despesas fixas.")
    if len(set(name.casefold() for name in names)) != len(names):
        raise HTTPException(status_code=422, detail="Os nomes das despesas fixas não podem se repetir.")
    db.query(BudgetPlan).filter(BudgetPlan.user_id == user_id, BudgetPlan.period == period).delete(synchronize_session=False)
    rows = []
    if payload.fixed_income_cents:
        rows.append(BudgetPlan(user_id=user_id, period=period, name=INCOME_ROW, planned_cents=payload.fixed_income_cents, kind="income"))
    rows.extend(BudgetPlan(user_id=user_id, period=period, name=name, planned_cents=item.planned_cents, kind="fixed_expense") for name, item in zip(names, payload.fixed_expenses))
    if payload.planned_investment_cents:
        rows.append(BudgetPlan(user_id=user_id, period=period, name=INVESTMENT_ROW, planned_cents=payload.planned_investment_cents, kind="investment"))
    db.add_all(rows)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
    return _serialize_budget(rows)


def get_dashboard(db: Session, user: User, period: str):
    start, end = _month_range(period)
    user_id = user.id
    entries = db.scalars(select(LedgerEntry).where(
        LedgerEntry.user_id == user_id,
        LedgerEntry.entry_date >= start,
        LedgerEntry.entry_date <= end,
        LedgerEntry.scheduled.is_(False),
    ).order_by(LedgerEntry.entry_date, LedgerEntry.id)).all()
    budget = get_budget(db, user_id, period)
    accounts = db.scalars(select(Account).where(Account.user_id == user_id, Account.archived.is_(False))).all()
    categories = {row.id: row.name for row in db.scalars(select(Category).where(Category.user_id == user_id)).all()}
    income = expenses = 0
    category_totals: dict[str, int] = {}
    daily: dict[str, dict[str, int]] = {}
    for entry in entries:
        if entry.kind == "Receita":
            bucket = daily.setdefault(entry.entry_date.isoformat(), {"income_cents": 0, "expense_cents": 0})
            income += entry.amount_cents
            bucket["income_cents"] += entry.amount_cents
        elif entry.kind == "Despesa":
            bucket = daily.setdefault(entry.entry_date.isoformat(), {"income_cents": 0, "expense_cents": 0})
            expenses += entry.amount_cents
            bucket["expense_cents"] += entry.amount_cents
            name = categories.get(entry.category_id, "Sem categoria")
            category_totals[name] = category_totals.get(name, 0) + entry.amount_cents
    upcoming = db.scalars(select(LedgerEntry).where(
        LedgerEntry.user_id == user_id,
        LedgerEntry.entry_date >= date.today(),
        LedgerEntry.scheduled.is_(True),
        LedgerEntry.kind != "Transferência",
        LedgerEntry.installment_group.is_(None),
    ).order_by(LedgerEntry.entry_date, LedgerEntry.id).limit(6)).all()
    installment_rows = db.scalars(select(LedgerEntry).where(
        LedgerEntry.user_id == user_id,
        LedgerEntry.installment_group.is_not(None),
    ).order_by(LedgerEntry.entry_date, LedgerEntry.id)).all()
    installment_groups: dict[str, list[LedgerEntry]] = {}
    for row in installment_rows:
        installment_groups.setdefault(row.installment_group, []).append(row)
    installments = []
    for group_id, group_rows in installment_groups.items():
        pending = [row for row in group_rows if row.scheduled]
        if not pending:
            continue
        next_entry = min(pending, key=lambda row: (row.entry_date, row.id))
        last_entry = max(group_rows, key=lambda row: (row.entry_date, row.id))
        installments.append({
            "id": group_id,
            "description": next_entry.description,
            "amount_cents": next_entry.amount_cents,
            "next_date": next_entry.entry_date.isoformat(),
            "final_date": last_entry.entry_date.isoformat(),
            "next_number": next_entry.installment_number,
            "total": next_entry.installment_total,
            "pending_count": len(pending),
        })
    installments.sort(key=lambda item: item["next_date"])
    categories_data = [{"name": name, "value_cents": amount} for name, amount in sorted(category_totals.items(), key=lambda item: item[1], reverse=True)]
    fixed_planned = sum(item["planned_cents"] for item in budget["fixed_expenses"])
    planned_expenses = fixed_planned + budget["planned_investment_cents"]
    return {
        "period": period,
        "account_balance_cents": sum(account.balance_cents for account in accounts),
        "income_cents": income,
        "expense_cents": expenses,
        "surplus_cents": income - expenses,
        "budget": {
            **budget,
            "fixed_expenses_planned_cents": fixed_planned,
            "planned_expenses_cents": planned_expenses,
            "planned_surplus_cents": budget["fixed_income_cents"] - planned_expenses,
            "actual_expenses_cents": expenses,
            "expense_percent": round(expenses * 100 / budget["fixed_income_cents"], 2) if budget["fixed_income_cents"] else None,
        },
        "daily": [{"date": key, **value} for key, value in sorted(daily.items())],
        "categories": categories_data[:6],
        "upcoming": [{"id": row.id, "kind": row.kind, "entry_date": row.entry_date.isoformat(), "amount_cents": row.amount_cents, "description": row.description} for row in upcoming],
        "installments": installments[:6],
    }
