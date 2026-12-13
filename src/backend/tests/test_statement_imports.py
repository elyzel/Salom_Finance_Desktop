import unittest
from datetime import date

from fastapi import HTTPException
from sqlalchemy import select, create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.importers.statements import parse_statement
from app.models.entities import Account, CategorizationRule, Category, LedgerEntry, User
from app.schemas import ImportConfirm, ImportConfirmEntry
from app.services.statement_imports import confirm_statement, preview_statement


def fake_pdf(lines: list[str]) -> bytes:
    stream = "BT /F1 12 Tf 72 720 Td " + " 0 -20 Td ".join(f"({line}) Tj" for line in lines) + " ET"
    stream_bytes = stream.encode("ascii")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        b"<< /Length " + str(len(stream_bytes)).encode("ascii") + b" >>\nstream\n" + stream_bytes + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    output = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for number, obj in enumerate(objects, 1):
        offsets.append(len(output))
        output.extend(f"{number} 0 obj\n".encode("ascii") + obj + b"\nendobj\n")
    xref = len(output)
    output.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    output.extend(f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode("ascii"))
    return bytes(output)


class StatementParserTests(unittest.TestCase):
    def test_csv_parses_brazilian_money_and_expense_sign(self):
        content = "Data;Descrição;Valor\n12/12/2026;Mercado Árvore;-1.234,56\n"
        rows, ignored = parse_statement("extrato.csv", content.encode("utf-8"))
        self.assertEqual(ignored, 0)
        self.assertEqual(rows[0]["entry_date"], "2026-12-12")
        self.assertEqual(rows[0]["amount_cents"], 123456)
        self.assertEqual(rows[0]["kind"], "Despesa")
        self.assertEqual(rows[0]["description"], "Mercado Árvore")

    def test_ofx_parses_signed_entries_transfers_and_fitid(self):
        content = """OFXHEADER:100\n<OFX><BANKTRANLIST>
        <STMTTRN><TRNTYPE>DEBIT<DTPOSTED>20261211000000[-3:BRT]<TRNAMT>-35.90<FITID>debit-1<NAME>Farmácia</STMTTRN>
        <STMTTRN><TRNTYPE>XFER<DTPOSTED>20261212000000<TRNAMT>-100<FITID>transfer-1<MEMO>Reserva</STMTTRN>
        </BANKTRANLIST></OFX>"""
        rows, ignored = parse_statement("banco.ofx", content.encode("utf-8"))
        self.assertEqual(ignored, 0)
        self.assertEqual([row["kind"] for row in rows], ["Despesa", "Transferência"])
        self.assertEqual(rows[0]["amount_cents"], 3590)
        self.assertEqual(rows[1]["external_id"], "transfer-1")

    def test_pdf_extracts_reviewable_text_rows_and_counts_unrecognized_lines(self):
        content = fake_pdf(["12/12/2026 Market Example 42,75 D", "13/12/2026 Payroll 1.250,00 C", "14/12/2026 Broken row"])
        rows, ignored = parse_statement("extrato.pdf", content)
        self.assertEqual(ignored, 1)
        self.assertEqual([row["kind"] for row in rows], ["Despesa", "Receita"])
        self.assertEqual([row["amount_cents"] for row in rows], [4275, 125000])
        self.assertEqual(rows[0]["description"], "Market Example")

    def test_pdf_ignores_daily_balances_and_non_transaction_sections(self):
        content = fake_pdf([
            "Informacoes da conta",
            "Data Lancamentos Descricao Valor (R$) Saldo (R$)",
            "10/12/2026 500,00",
            "11/12/2026 Compra",
            "-25,50 mercado do bairro",
            "12/12/2026 Pagamento recebido 80,00",
            "12/12/2026 554,50",
            "Posicao consolidada",
            "13/12/2026 Nao importar 999,00",
            "Limites",
        ])
        rows, ignored = parse_statement("extrato.pdf", content)
        self.assertEqual(ignored, 2)  # two daily closing-balance rows
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["entry_date"], "2026-12-11")
        self.assertEqual(rows[0]["description"], "Compra mercado do bairro")
        self.assertEqual((rows[0]["amount_cents"], rows[0]["kind"]), (2550, "Despesa"))
        self.assertEqual((rows[1]["amount_cents"], rows[1]["kind"]), (8000, "Receita"))


class StatementImportTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine, autoflush=False, expire_on_commit=False)
        with self.Session.begin() as db:
            user = User(email="import@example.test", password_hash="test")
            other = User(email="import-other@example.test", password_hash="test")
            db.add_all([user, other])
            db.flush()
            self.user_id, self.other_id = user.id, other.id
            first = Account(user_id=user.id, name="Conta de importação", balance_cents=500000, opening_balance_cents=500000)
            second = Account(user_id=user.id, name="Reserva de importação", balance_cents=0, opening_balance_cents=0)
            expense = Category(user_id=user.id, name="Alimentação", kind="Despesa")
            income = Category(user_id=user.id, name="Renda", kind="Receita")
            db.add_all([first, second, expense, income])
            db.flush()
            self.account_id, self.destination_id = first.id, second.id
            self.expense_id, self.income_id = expense.id, income.id

    def tearDown(self):
        self.engine.dispose()

    def test_preview_and_confirmation_learn_rule_and_reimport_is_idempotent(self):
        content = b"Data,Descricao,Valor\n12/12/2026,Super Mercado Exemplo,-42.75\n"
        with self.Session() as db:
            preview = preview_statement(db, self.user_id, self.account_id, "extrato.csv", content)
            row = preview["rows"][0]
            self.assertFalse(row["duplicate"])
            result = confirm_statement(db, self.user_id, ImportConfirm(
                digest=preview["digest"], account_id=self.account_id,
                entries=[ImportConfirmEntry(row_id=row["row_id"], import_key=row["import_key"], entry_date=date.fromisoformat(row["entry_date"]), amount_cents=row["amount_cents"], description=row["description"], kind=row["kind"], category_id=self.expense_id, learn_rule=True)],
            ))
            self.assertEqual(result, {"imported": 1, "duplicates_skipped": 0, "rules_created": 1})
            self.assertEqual(db.get(Account, self.account_id).balance_cents, 495725)
            self.assertEqual(db.scalar(select(CategorizationRule).where(CategorizationRule.user_id == self.user_id)).phrase, "Super Mercado Exemplo")

            repeated = preview_statement(db, self.user_id, self.account_id, "extrato.csv", content)
            self.assertTrue(repeated["rows"][0]["duplicate"])
            self.assertEqual(repeated["rows"][0]["suggested_category_id"], self.expense_id)
            repeated_row = repeated["rows"][0]
            skipped = confirm_statement(db, self.user_id, ImportConfirm(
                digest=repeated["digest"], account_id=self.account_id,
                entries=[ImportConfirmEntry(row_id=repeated_row["row_id"], import_key=repeated_row["import_key"], entry_date=date.fromisoformat(repeated_row["entry_date"]), amount_cents=repeated_row["amount_cents"], description=repeated_row["description"], kind=repeated_row["kind"], category_id=self.expense_id)],
            ))
            self.assertEqual(skipped["imported"], 0)
            self.assertEqual(skipped["duplicates_skipped"], 1)
            self.assertEqual(db.get(Account, self.account_id).balance_cents, 495725)
            imported_as_distinct = confirm_statement(db, self.user_id, ImportConfirm(
                digest=repeated["digest"], account_id=self.account_id,
                entries=[ImportConfirmEntry(row_id=repeated_row["row_id"], import_key=repeated_row["import_key"], entry_date=date.fromisoformat(repeated_row["entry_date"]), amount_cents=repeated_row["amount_cents"], description=repeated_row["description"], kind=repeated_row["kind"], category_id=self.expense_id, include_duplicate=True)],
            ))
            self.assertEqual(imported_as_distinct["imported"], 1)
            self.assertEqual(db.get(Account, self.account_id).balance_cents, 491450)
            self.assertTrue(preview_statement(db, self.user_id, self.account_id, "extrato.csv", content)["rows"][0]["duplicate"])

    def test_foreign_account_is_not_visible_and_transfer_moves_balances(self):
        with self.Session() as db:
            with self.assertRaises(HTTPException) as error:
                preview_statement(db, self.other_id, self.account_id, "extrato.csv", b"Data,Valor\n12/12/2026,5.00\n")
            self.assertEqual(error.exception.status_code, 404)
            content = b"Data,Descricao,Valor\n12/12/2026,Transferencia,-100.00\n"
            preview = preview_statement(db, self.user_id, self.account_id, "transferencias.csv", content)
            row = preview["rows"][0]
            result = confirm_statement(db, self.user_id, ImportConfirm(
                digest=preview["digest"], account_id=self.account_id,
                entries=[ImportConfirmEntry(row_id=row["row_id"], import_key=row["import_key"], entry_date=date.fromisoformat(row["entry_date"]), amount_cents=row["amount_cents"], description=row["description"], kind="Transferência", destination_account_id=self.destination_id)],
            ))
            self.assertEqual(result["imported"], 1)
            self.assertEqual(db.get(Account, self.account_id).balance_cents, 490000)
            self.assertEqual(db.get(Account, self.destination_id).balance_cents, 10000)


if __name__ == "__main__":
    unittest.main()
