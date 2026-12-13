import unittest
from datetime import date

from fastapi import HTTPException
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.models.entities import Account, Category, LedgerEntry, User
from app.schemas import EntryCreate, EntryPatch
from app.services.ledger import create_entries, delete_entry, list_entries, realize_entry, update_entry


class LedgerServiceTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine, autoflush=False, expire_on_commit=False)
        with self.Session.begin() as db:
            user = User(email="ledger@example.test", password_hash="test")
            db.add(user)
            db.flush()
            self.user_id = user.id
            self.first = Account(user_id=user.id, name="Conta fictícia", balance_cents=20000, opening_balance_cents=20000)
            self.second = Account(user_id=user.id, name="Reserva fictícia", balance_cents=0, opening_balance_cents=0)
            self.expenses = Category(user_id=user.id, name="Categoria despesa", kind="Despesa")
            self.income = Category(user_id=user.id, name="Categoria receita", kind="Receita")
            db.add_all([self.first, self.second, self.expenses, self.income])
            db.flush()
            self.account_id, self.destination_id = self.first.id, self.second.id
            self.expense_category_id, self.income_category_id = self.expenses.id, self.income.id

    def tearDown(self):
        self.engine.dispose()

    def _balance(self, account_id):
        with self.Session() as db:
            return db.get(Account, account_id).balance_cents

    def test_installments_split_cents_and_only_due_item_changes_balance(self):
        with self.Session() as db:
            created = create_entries(db, self.user_id, EntryCreate(
                kind="Despesa", entry_date=date.today(), amount_cents=10001, description="Compra fictícia",
                account_id=self.account_id, category_id=self.expense_category_id, installment_count=3,
            ))
        self.assertEqual([row["amount_cents"] for row in created], [3334, 3334, 3333])
        self.assertEqual(sum(row["amount_cents"] for row in created), 10001)
        self.assertEqual([row["scheduled"] for row in created], [False, True, True])
        self.assertEqual(self._balance(self.account_id), 16666)

    def test_scheduled_transfer_reversal_and_realization(self):
        with self.Session() as db:
            transfer = create_entries(db, self.user_id, EntryCreate(
                kind="Transferência", entry_date=date.today(), amount_cents=500, description="Movimento fictício",
                account_id=self.account_id, destination_account_id=self.destination_id,
            ))[0]
        self.assertEqual(transfer["kind"], "Transferência")
        self.assertEqual(self._balance(self.account_id), 19500)
        self.assertEqual(self._balance(self.destination_id), 500)

        with self.Session() as db:
            pending = create_entries(db, self.user_id, EntryCreate(
                kind="Receita", entry_date=date.today(), amount_cents=800, description="Receita programada fictícia",
                account_id=self.account_id, category_id=self.income_category_id, scheduled=True,
            ))[0]
        self.assertTrue(pending["scheduled"])
        self.assertEqual(self._balance(self.account_id), 19500)
        with self.Session() as db:
            realized = realize_entry(db, self.user_id, pending["id"])
        self.assertFalse(realized["scheduled"])
        self.assertEqual(self._balance(self.account_id), 20300)

        with self.Session() as db:
            delete_entry(db, self.user_id, transfer["id"])
        self.assertEqual(self._balance(self.account_id), 20800)
        self.assertEqual(self._balance(self.destination_id), 0)

    def test_edit_reverses_old_balance_before_applying_new_values(self):
        with self.Session() as db:
            created = create_entries(db, self.user_id, EntryCreate(
                kind="Despesa", entry_date=date.today(), amount_cents=1000, description="Despesa fictícia",
                account_id=self.account_id, category_id=self.expense_category_id,
            ))[0]
            edited = update_entry(db, self.user_id, created["id"], EntryPatch(amount_cents=2500, description="Atualizada"))
        self.assertEqual(edited["amount_cents"], 2500)
        self.assertEqual(edited["description"], "Atualizada")
        self.assertEqual(self._balance(self.account_id), 17500)

    def test_queries_and_mutations_are_scoped_to_owner(self):
        with self.Session.begin() as db:
            other = User(email="other-ledger@example.test", password_hash="test")
            db.add(other)
            db.flush()
            other_id = other.id
        with self.Session() as db:
            entry = create_entries(db, self.user_id, EntryCreate(
                kind="Receita", entry_date=date.today(), amount_cents=100, description="Entrada fictícia",
                account_id=self.account_id, category_id=self.income_category_id,
            ))[0]
            self.assertEqual(list_entries(db, other_id, None, None, True), [])
            with self.assertRaises(HTTPException) as error:
                delete_entry(db, other_id, entry["id"])
            self.assertEqual(error.exception.status_code, 404)
        with self.Session() as db:
            self.assertIsNotNone(db.scalar(select(LedgerEntry).where(LedgerEntry.id == entry["id"])))


if __name__ == "__main__":
    unittest.main()
