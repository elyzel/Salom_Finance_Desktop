import asyncio
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

ROOT = Path(__file__).resolve().parents[3]
BACKEND = ROOT / "src" / "backend"
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(ROOT / "scripts"))

from app.api.deps import get_db
from app.db.base import Base
from app.main import app
from app.services.auth import _hasher, create_session
import migrar_json


class FoundationTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine, autoflush=False, expire_on_commit=False)

        def override_db():
            db = self.Session()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_db

    def tearDown(self):
        app.dependency_overrides.clear()
        self.engine.dispose()

    def test_registration_csrf_cookie_session_and_logout(self):
        async def exercise_flow():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as client:
                origin = {"Origin": "http://127.0.0.1:5173"}
                token = (await client.get("/api/auth/csrf", headers=origin)).json()["csrf_token"]
                response = await client.post("/api/auth/register", headers={**origin, "X-CSRF-Token": token}, json={"email": "local@example.test", "password": "senha-local-ficticia-123"})
                self.assertEqual(response.status_code, 201)
                self.assertIn("httponly", response.headers.get("set-cookie", "").lower())
                self.assertEqual((await client.get("/api/auth/me")).status_code, 200)
                token = (await client.get("/api/auth/csrf", headers=origin)).json()["csrf_token"]
                logged_out = await client.post("/api/auth/logout", headers={**origin, "X-CSRF-Token": token})
                self.assertEqual(logged_out.status_code, 200)
                self.assertEqual((await client.get("/api/auth/me")).status_code, 401)
                token = (await client.get("/api/auth/csrf", headers=origin)).json()["csrf_token"]
                logged_in = await client.post("/api/auth/login", headers={**origin, "X-CSRF-Token": token}, json={"email": "local@example.test", "password": "senha-local-ficticia-123"})
                self.assertEqual(logged_in.status_code, 200)
                self.assertEqual((await client.get("/api/auth/me")).status_code, 200)

        asyncio.run(exercise_flow())

    def test_admin_access_creates_local_session_without_password(self):
        async def exercise_admin():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as client:
                origin = {"Origin": "http://127.0.0.1:5173"}
                token = (await client.get("/api/auth/csrf", headers=origin)).json()["csrf_token"]
                response = await client.post("/api/auth/admin", headers={**origin, "X-CSRF-Token": token}, json={})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["user"]["email"], "admin@salom.local")
                self.assertEqual((await client.get("/api/auth/me")).status_code, 200)
                self.assertEqual((await client.get("/api/accounts")).json(), [])

        asyncio.run(exercise_admin())

    def test_theme_preference_is_saved_per_user_with_csrf(self):
        from app.models import User
        with self.Session.begin() as db:
            first = User(email="theme-first@example.test", password_hash="unused-test-hash")
            second = User(email="theme-second@example.test", password_hash="unused-test-hash")
            db.add_all([first, second])
            db.flush()
            first_id, second_id = first.id, second.id
        with self.Session() as db:
            first_token, first_csrf = create_session(db, first_id)
            second_token, second_csrf = create_session(db, second_id)

        async def exercise_preferences():
            origin = {"Origin": "http://127.0.0.1:5173"}
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as first_client:
                first_client.cookies.set("salom_session", first_token)
                first_client.cookies.set("salom_csrf", first_csrf)
                self.assertEqual((await first_client.get("/api/preferences/theme")).json(), {"mode": "system"})
                denied = await first_client.put("/api/preferences/theme", headers=origin, json={"mode": "dark"})
                self.assertEqual(denied.status_code, 403)
                saved = await first_client.put("/api/preferences/theme", headers={**origin, "X-CSRF-Token": first_csrf}, json={"mode": "dark"})
                self.assertEqual(saved.status_code, 200)
                self.assertEqual(saved.json(), {"mode": "dark"})
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as second_client:
                second_client.cookies.set("salom_session", second_token)
                second_client.cookies.set("salom_csrf", second_csrf)
                self.assertEqual((await second_client.get("/api/preferences/theme")).json(), {"mode": "system"})

        asyncio.run(exercise_preferences())

    def test_json_migration_preview_and_reconciliation_with_fake_data(self):
        fixture = {
            "contas": {"Conta Fictícia": 1500, "Reserva Fictícia": 500},
            "transacoes": [
                {"id": "fake-in", "tipo": "Receita", "data": "01/03/2026", "conta": "Conta Fictícia", "categoria": "Trabalho", "valor": 2000, "descricao": "Salário teste"},
                {"id": "fake-out", "tipo": "Despesa", "data": "02/03/2026", "conta": "Conta Fictícia", "categoria": "Mercado", "valor": 100, "descricao": "Compra fictícia"},
                {"id": "fake-transfer", "tipo": "Transferência", "data": "03/03/2026", "conta": "Conta Fictícia", "conta_destino": "Reserva Fictícia", "categoria": "Transferência", "valor": 50, "descricao": "Movimento de teste"},
            ],
            "metas": [{"id": "fake-goal", "nome": "Meta fictícia", "valor_alvo": 200, "valor_atual": 50}],
            "acoes": [{"id": "fake-stock", "ticker": "TEST", "quantidade": 2, "preco_medio": 10}],
            "cdb": {"valor": 20, "meta": 100},
            "metas_orcamento": {"Alimentação fictícia": 20},
        }
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "fixture.json"
            source.write_text(json.dumps(fixture, ensure_ascii=False), encoding="utf-8")
            data, digest, summary = migrar_json.inspect(source)
            self.assertEqual(summary["transactions"], 3)
            with self.Session.begin() as db:
                from app.models import User
                db.add(User(email="migration@example.test", password_hash=_hasher.hash("senha-ficticia-12345")))
            with patch.object(migrar_json, "SessionLocal", self.Session):
                imported = migrar_json.apply(data, digest, source, "migration@example.test")
                check = migrar_json.verify(data, "migration@example.test")
                self.assertEqual(imported["transactions"], 3)
                self.assertTrue(check["all_checks_passed"])
                with self.assertRaises(RuntimeError):
                    migrar_json.apply(data, digest, source, "migration@example.test")

    def test_financial_api_enforces_user_scope_and_csrf(self):
        from app.models import User
        with self.Session.begin() as db:
            first = User(email="first@example.test", password_hash="unused-test-hash")
            second = User(email="second@example.test", password_hash="unused-test-hash")
            db.add_all([first, second])
            db.flush()
            first_id, second_id = first.id, second.id
        with self.Session() as db:
            first_token, first_csrf = create_session(db, first_id)
            second_token, second_csrf = create_session(db, second_id)

        async def exercise_scope():
            origin = {"Origin": "http://127.0.0.1:5173"}
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as owner:
                owner.cookies.set("salom_session", first_token)
                owner.cookies.set("salom_csrf", first_csrf)
                denied = await owner.post("/api/accounts", headers=origin, json={"name": "Conta teste", "opening_balance_cents": 100000})
                self.assertEqual(denied.status_code, 403)
                headers = {**origin, "X-CSRF-Token": first_csrf}
                created_account = await owner.post("/api/accounts", headers=headers, json={"name": "Conta teste", "opening_balance_cents": 100000})
                self.assertEqual(created_account.status_code, 201)
                account_id = created_account.json()["id"]
                created_category = await owner.post("/api/categories", headers=headers, json={"name": "Categoria teste", "kind": "Receita"})
                self.assertEqual(created_category.status_code, 201)
                created_entry = await owner.post("/api/entries", headers=headers, json={"kind": "Receita", "entry_date": "2026-03-01", "amount_cents": 1250, "description": "Receita fictícia", "account_id": account_id, "category_id": created_category.json()["id"]})
                self.assertEqual(created_entry.status_code, 201)
                self.assertEqual((await owner.get("/api/accounts")).json()[0]["balance_cents"], 101250)
                entry_id = created_entry.json()[0]["id"]
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as other:
                other.cookies.set("salom_session", second_token)
                other.cookies.set("salom_csrf", second_csrf)
                self.assertEqual((await other.get("/api/accounts")).json(), [])
                self.assertEqual((await other.get("/api/entries")).json(), [])
                headers = {**origin, "X-CSRF-Token": second_csrf}
                denied_entry = await other.delete(f"/api/entries/{entry_id}", headers=headers)
                denied_account = await other.patch(f"/api/accounts/{account_id}", headers=headers, json={"name": "Conta alheia"})
                self.assertEqual(denied_entry.status_code, 404)
                self.assertEqual(denied_account.status_code, 404)

        asyncio.run(exercise_scope())

    def test_statement_import_requires_csrf_and_persists_only_reviewed_rows(self):
        from app.models import Account, Category, User
        with self.Session.begin() as db:
            user = User(email="statement-route@example.test", password_hash="unused-test-hash")
            db.add(user)
            db.flush()
            account = Account(user_id=user.id, name="Conta de extrato teste", balance_cents=20000, opening_balance_cents=20000)
            category = Category(user_id=user.id, name="Categoria fictícia", kind="Despesa")
            db.add_all([account, category])
            db.flush()
            user_id, account_id, category_id = user.id, account.id, category.id
        with self.Session() as db:
            token, csrf = create_session(db, user_id)

        async def exercise_import():
            origin = {"Origin": "http://127.0.0.1:5173"}
            content = b"Data,Descricao,Valor\n12/12/2026,Compra ficticia,-25.00\n"
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as client:
                client.cookies.set("salom_session", token)
                client.cookies.set("salom_csrf", csrf)
                preview_path = f"/api/imports/preview?account_id={account_id}&filename=extrato.csv"
                denied = await client.post(preview_path, content=content, headers={**origin, "Content-Type": "application/octet-stream"})
                self.assertEqual(denied.status_code, 403)
                headers = {**origin, "Content-Type": "application/octet-stream", "X-CSRF-Token": csrf}
                preview = await client.post(preview_path, content=content, headers=headers)
                self.assertEqual(preview.status_code, 200)
                row = preview.json()["rows"][0]
                confirmed = await client.post("/api/imports/confirm", headers={**origin, "X-CSRF-Token": csrf}, json={
                    "digest": preview.json()["digest"], "account_id": account_id,
                    "entries": [{"row_id": row["row_id"], "import_key": row["import_key"], "entry_date": row["entry_date"], "amount_cents": row["amount_cents"], "description": row["description"], "kind": row["kind"], "category_id": category_id}],
                })
                self.assertEqual(confirmed.status_code, 200)
                self.assertEqual(confirmed.json()["imported"], 1)
        asyncio.run(exercise_import())


if __name__ == "__main__":
    unittest.main()
