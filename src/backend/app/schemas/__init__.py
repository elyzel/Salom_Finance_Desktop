from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, StrictInt


class Credentials(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=12, max_length=256)


class PublicUser(BaseModel):
    id: int
    email: str


class ThemePreferenceUpdate(BaseModel):
    mode: Literal["light", "dark", "system"]


TransactionKind = Literal["Receita", "Despesa", "Transferência"]


class AccountCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    opening_balance_cents: StrictInt = 0


class AccountPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    archived: bool | None = None


class CategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    kind: Literal["Receita", "Despesa"]
    color: str = Field(default="#64748b", pattern=r"^#[0-9A-Fa-f]{6}$")


class EntryCreate(BaseModel):
    kind: TransactionKind
    entry_date: date
    amount_cents: StrictInt = Field(gt=0)
    description: str = Field(min_length=1, max_length=250)
    account_id: int = Field(gt=0)
    category_id: int | None = Field(default=None, gt=0)
    destination_account_id: int | None = Field(default=None, gt=0)
    scheduled: bool = False
    installment_count: int = Field(default=1, ge=1, le=60)


class EntryPatch(BaseModel):
    entry_date: date | None = None
    amount_cents: StrictInt | None = Field(default=None, gt=0)
    description: str | None = Field(default=None, min_length=1, max_length=250)
    account_id: int | None = Field(default=None, gt=0)
    category_id: int | None = Field(default=None, gt=0)
    destination_account_id: int | None = Field(default=None, gt=0)
    scheduled: bool | None = None


class BudgetExpense(BaseModel):
    name: str = Field(min_length=1, max_length=140)
    planned_cents: StrictInt = Field(ge=0)


class BudgetUpdate(BaseModel):
    fixed_income_cents: StrictInt = Field(ge=0)
    fixed_expenses: list[BudgetExpense] = Field(default_factory=list, max_length=100)
    planned_investment_cents: StrictInt = Field(default=0, ge=0)


class ImportConfirmEntry(BaseModel):
    row_id: int = Field(ge=1)
    import_key: str = Field(pattern=r"^stmt:[0-9a-f]{64}$", min_length=69, max_length=69)
    entry_date: date
    amount_cents: StrictInt = Field(gt=0, le=9_000_000_000_000_000)
    description: str = Field(min_length=1, max_length=250)
    kind: TransactionKind
    category_id: int | None = Field(default=None, gt=0)
    destination_account_id: int | None = Field(default=None, gt=0)
    suggested_category_id: int | None = Field(default=None, gt=0)
    learn_rule: bool = False
    include_duplicate: bool = False


class ImportConfirm(BaseModel):
    digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    account_id: int = Field(gt=0)
    entries: list[ImportConfirmEntry] = Field(min_length=1, max_length=1000)
