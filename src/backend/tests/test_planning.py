import unittest
from datetime import date, timedelta

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.models.entities import Account, BudgetPlan, Category, LedgerEntry, User
from app.schemas import BudgetExpense, BudgetUpdate
from app.services.planning import get_budget, get_dashboard, update_budget


class PlanningTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine, autoflush=False, expire_on_commit=False)
        with self.Session.begin() as db:
            self.user = User(email="planning@example.test", password_hash="test")
            other = User(email="planning-other@example.test", password_hash="test")
            db.add_all([self.user, other])
            db.flush()
            self.user_id, self.other_id = self.user.id, other.id
            self.account = Account(user_id=self.user.id, name="Conta de teste", opening_balance_cents=100000, balance_cents=100000)
            self.category = Category(user_id=self.user.id, name="Moradia", kind="Despesa")
            db.add_all([self.account, self.category])
            db.flush()
            self.account_id, self.category_id = self.account.id, self.category.id

    def tearDown(self):
        self.engine.dispose()

    def test_monthly_budget_replaces_user_period_and_computes_plan(self):
        payload = BudgetUpdate(fixed_income_cents=500000, fixed_expenses=[BudgetExpense(name="Aluguel", planned_cents=150000), BudgetExpense(name="Internet", planned_cents=10000)], planned_investment_cents=50000)
        with self.Session() as db:
            result = update_budget(db, self.user_id, "2026-12", payload)
            self.assertEqual(result["fixed_income_cents"], 500000)
            self.assertEqual(sum(row["planned_cents"] for row in result["fixed_expenses"]), 160000)
            self.assertEqual(get_budget(db, self.other_id, "2026-12")["fixed_income_cents"], 0)
            update_budget(db, self.user_id, "2026-12", payload)
            self.assertEqual(db.query(BudgetPlan).filter_by(user_id=self.user_id, period="2026-12").count(), 4)

    def test_rejects_invalid_period_and_duplicate_expense_names(self):
        with self.Session() as db:
            with self.assertRaises(HTTPException):
                get_budget(db, self.user_id, "dezembro")
            with self.assertRaises(HTTPException):
                update_budget(db, self.user_id, "2026-12", BudgetUpdate(fixed_income_cents=100, fixed_expenses=[BudgetExpense(name="Casa", planned_cents=50), BudgetExpense(name=" casa ", planned_cents=25)]))

    def test_dashboard_reconciles_confirmed_income_expenses_and_categories(self):
        with self.Session.begin() as db:
            db.add_all([
                LedgerEntry(user_id=self.user_id, kind="Receita", entry_date=date(2026, 12, 3), amount_cents=250000, description="Entrada", account_id=self.account_id, scheduled=False),
                LedgerEntry(user_id=self.user_id, kind="Despesa", entry_date=date(2026, 12, 4), amount_cents=45000, description="Conta", account_id=self.account_id, category_id=self.category_id, scheduled=False),
                LedgerEntry(user_id=self.user_id, kind="Despesa", entry_date=date(2026, 12, 5), amount_cents=8000, description="Conta futura", account_id=self.account_id, category_id=self.category_id, scheduled=True),
                LedgerEntry(user_id=self.user_id, kind="Transferência", entry_date=date(2026, 12, 6), amount_cents=20000, description="Transferência", account_id=self.account_id, scheduled=False),
            ])
        with self.Session() as db:
            dashboard = get_dashboard(db, db.get(User, self.user_id), "2026-12")
        self.assertEqual(dashboard["income_cents"], 250000)
        self.assertEqual(dashboard["expense_cents"], 45000)
        self.assertEqual(dashboard["surplus_cents"], 205000)
        self.assertEqual(dashboard["categories"], [{"name": "Moradia", "value_cents": 45000}])
        self.assertEqual(len(dashboard["daily"]), 2)

    def test_dashboard_groups_active_installments_and_shows_final_date(self):
        today = date.today()
        with self.Session.begin() as db:
            db.add_all([
                LedgerEntry(user_id=self.user_id, kind="Despesa", entry_date=today + timedelta(days=1), amount_cents=10000, description="Compra parcelada", account_id=self.account_id, category_id=self.category_id, scheduled=True, installment_group="fake-group", installment_number=2, installment_total=3),
                LedgerEntry(user_id=self.user_id, kind="Despesa", entry_date=today + timedelta(days=31), amount_cents=10000, description="Compra parcelada", account_id=self.account_id, category_id=self.category_id, scheduled=True, installment_group="fake-group", installment_number=3, installment_total=3),
            ])
        with self.Session() as db:
            dashboard = get_dashboard(db, db.get(User, self.user_id), today.strftime("%Y-%m"))
        self.assertEqual(len(dashboard["installments"]), 1)
        self.assertEqual(dashboard["installments"][0]["next_number"], 2)
        self.assertEqual(dashboard["installments"][0]["total"], 3)
        self.assertEqual(dashboard["installments"][0]["final_date"], (today + timedelta(days=31)).isoformat())


if __name__ == "__main__":
    unittest.main()
