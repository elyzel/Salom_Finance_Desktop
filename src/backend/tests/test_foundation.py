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
from app.services.auth import _hasher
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


if __name__ == "__main__":
    unittest.main()
