"""Importa JSON legado para a base Salom sem alterar a origem. Dry-run por padrão."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "src" / "backend"
sys.path.insert(0, str(BACKEND))

from sqlalchemy import func, select  # noqa: E402
from app.core.config import SECRET_KEY  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models import Account, BudgetCategoryTarget, Category, Goal, Investment, LedgerEntry, MigrationRecord, User  # noqa: E402
from app.services.auth import normalize_email  # noqa: E402


def cents(value) -> int:
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError(f"Valor monetário inválido no JSON: {value!r}") from exc
    if not amount.is_finite():
        raise ValueError("O JSON contém um valor monetário não finito.")
    return int((amount * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def parse_date(value):
    for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(value, fmt).date()
        except (TypeError, ValueError):
            pass
    raise ValueError(f"Data fora dos formatos dd/mm/aaaa ou aaaa-mm-dd: {value!r}")


def inspect(source: Path):
    raw = source.read_bytes()
    data = json.loads(raw.decode("utf-8-sig"))
    if not isinstance(data, dict) or not isinstance(data.get("contas", {}), dict):
        raise ValueError("Formato de JSON não reconhecido (contas ausente ou inválido).")
    txs = data.get("transacoes", [])
    goals = data.get("metas", [])
    shares = data.get("acoes", [])
    if not all(isinstance(x, list) for x in (txs, goals, shares)):
        raise ValueError("Listas de transações, metas e ações devem ser arrays.")
    for balance in data.get("contas", {}).values():
        cents(balance)
    for row in txs:
        cents(row.get("valor", 0))
        parse_date(row.get("data"))
        if row.get("tipo") not in {"Receita", "Despesa", "Transferência"}:
            raise ValueError("O JSON contém tipo de lançamento desconhecido.")
    for row in goals:
        cents(row.get("valor_alvo", 0))
        cents(row.get("valor_atual", 0))
    for row in shares:
        cents(row.get("preco_medio", 0))
    targets = data.get("metas_orcamento", {}) or {}
    for percent in targets.values():
        cents(percent)
    summary = {"accounts": len(data.get("contas", {})), "transactions": len(txs), "goals": len(goals), "stocks": len(shares), "budget_targets": len(targets)}
    return data, hashlib.sha256(raw).hexdigest(), summary


def apply(data, digest: str, source: Path, email: str):
    if len(SECRET_KEY) < 32:
        raise RuntimeError("Configure SALOM_SECRET_KEY em .env antes de migrar.")
    with SessionLocal.begin() as db:
        user = db.scalar(select(User).where(User.email == normalize_email(email)))
        if not user:
            raise RuntimeError("Crie sua conta pela interface web antes de importar o JSON.")
        if db.scalar(select(MigrationRecord.id).where(MigrationRecord.user_id == user.id, MigrationRecord.source_digest == digest)):
            raise RuntimeError("Este arquivo já foi importado para este usuário.")
        occupied = any((
            db.scalar(select(func.count()).select_from(Account).where(Account.user_id == user.id)),
            db.scalar(select(func.count()).select_from(LedgerEntry).where(LedgerEntry.user_id == user.id)),
            db.scalar(select(func.count()).select_from(Goal).where(Goal.user_id == user.id)),
            db.scalar(select(func.count()).select_from(Investment).where(Investment.user_id == user.id)),
            db.scalar(select(func.count()).select_from(BudgetCategoryTarget).where(BudgetCategoryTarget.user_id == user.id)),
        ))
        if occupied:
            raise RuntimeError("A conta de destino já tem dados financeiros. Use uma conta vazia para evitar mesclar conjuntos sem revisão.")
        account_by_name = {}
        for name, balance in data.get("contas", {}).items():
            account = Account(user_id=user.id, name=str(name), balance_cents=cents(balance), opening_balance_cents=cents(balance))
            db.add(account)
            db.flush()
            account_by_name[str(name)] = account
        category_by_name = {}

        def category_for(name: str, kind: str):
            key = (name or "Outros", kind)
            if key not in category_by_name:
                category = Category(user_id=user.id, name=key[0], kind=kind)
                db.add(category)
                db.flush()
                category_by_name[key] = category
            return category_by_name[key]

        imported = {"accounts": len(account_by_name), "transactions": 0, "goals": 0, "investments": 0, "budget_targets": 0}
        for row in data.get("transacoes", []):
            kind = str(row.get("tipo", ""))
            if kind not in {"Receita", "Despesa", "Transferência"}:
                raise ValueError(f"Tipo de transação não reconhecido: {kind!r}")
            account_name = str(row.get("conta", ""))
            if account_name not in account_by_name:
                raise ValueError("Há transação referenciando conta que não existe no JSON.")
            dest_name = row.get("conta_destino")
            if dest_name and dest_name not in account_by_name:
                raise ValueError("Há transferência para uma conta ausente no JSON.")
            installment = row.get("parcelamento") or {}
            total = int(installment.get("total_parcelas", row.get("total_parcelas", 1)) or 1)
            current = int(installment.get("parcela_atual", row.get("parcela_atual", 1)) or 1)
            group = installment.get("id_grupo")
            db.add(LedgerEntry(
                user_id=user.id, source_id=str(row.get("id", "")) or None, kind=kind,
                entry_date=parse_date(row.get("data")), amount_cents=cents(row.get("valor", 0)),
                description=str(row.get("descricao", "")), account_id=account_by_name[account_name].id,
                category_id=category_for(str(row.get("categoria", "Outros")), kind).id,
                destination_account_id=account_by_name[dest_name].id if dest_name else None,
                scheduled=bool(row.get("agendado", row.get("agendada", False))),
                installment_group=str(group) if group else None,
                installment_number=current if total > 1 else None,
                installment_total=total if total > 1 else None,
            ))
            imported["transactions"] += 1
        for row in data.get("metas", []):
            db.add(Goal(user_id=user.id, source_id=str(row.get("id", "")) or None,
                        name=str(row.get("nome", "Meta")), target_cents=cents(row.get("valor_alvo", 0)),
                        saved_cents=cents(row.get("valor_atual", 0)), emoji=str(row.get("emoji", "🎯")),
                        priority=bool(row.get("prioritaria", False))))
            imported["goals"] += 1
        cdb = data.get("cdb", {}) or {}
        if cents(cdb.get("valor", 0)) or cents(cdb.get("meta", 0)):
            db.add(Investment(user_id=user.id, kind="CDB", name="CDB / Reserva", balance_cents=cents(cdb.get("valor", 0)), target_cents=cents(cdb.get("meta", 0))))
            imported["investments"] += 1
        for row in data.get("acoes", []):
            quantity = int(row.get("quantidade", 0))
            db.add(Investment(user_id=user.id, source_id=str(row.get("id", "")) or None, kind="Ação",
                              name=str(row.get("ticker", "")), quantity=quantity,
                              average_price_cents=cents(row.get("preco_medio", 0)),
                              balance_cents=quantity * cents(row.get("preco_medio", 0))))
            imported["investments"] += 1
        for name, percent in (data.get("metas_orcamento", {}) or {}).items():
            db.add(BudgetCategoryTarget(user_id=user.id, name=str(name), percentage_bps=int(Decimal(str(percent)) * 100)))
            imported["budget_targets"] += 1
        db.add(MigrationRecord(user_id=user.id, source_digest=digest, source_name=source.name))
        return imported


def verify(data, email: str):
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == normalize_email(email)))
        if not user:
            raise RuntimeError("Usuário não encontrado após a importação.")
        account_rows = db.scalars(select(Account).where(Account.user_id == user.id)).all()
        accounts = {row.name: row.balance_cents for row in account_rows}
        expected_accounts = {str(name): cents(value) for name, value in data.get("contas", {}).items()}
        expected_totals = {kind: sum(cents(row.get("valor", 0)) for row in data.get("transacoes", []) if row.get("tipo") == kind) for kind in ("Receita", "Despesa", "Transferência")}
        actual_totals = dict(db.execute(select(LedgerEntry.kind, func.sum(LedgerEntry.amount_cents)).where(LedgerEntry.user_id == user.id).group_by(LedgerEntry.kind)).all())
        actual_totals = {kind: int(actual_totals.get(kind, 0) or 0) for kind in expected_totals}
        expected_investments = len(data.get("acoes", [])) + int(bool(cents((data.get("cdb", {}) or {}).get("valor", 0)) or cents((data.get("cdb", {}) or {}).get("meta", 0))))
        actual_counts = {
            "transactions": db.scalar(select(func.count()).select_from(LedgerEntry).where(LedgerEntry.user_id == user.id)),
            "goals": db.scalar(select(func.count()).select_from(Goal).where(Goal.user_id == user.id)),
            "investments": db.scalar(select(func.count()).select_from(Investment).where(Investment.user_id == user.id)),
            "budget_targets": db.scalar(select(func.count()).select_from(BudgetCategoryTarget).where(BudgetCategoryTarget.user_id == user.id)),
        }
        expected_counts = {"transactions": len(data.get("transacoes", [])), "goals": len(data.get("metas", [])), "investments": expected_investments, "budget_targets": len(data.get("metas_orcamento", {}) or {})}
        return {
            "account_balances_match": accounts == expected_accounts,
            "transaction_totals_match": actual_totals == expected_totals,
            "counts_match": actual_counts == expected_counts,
            "all_checks_passed": accounts == expected_accounts and actual_totals == expected_totals and actual_counts == expected_counts,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path, help="JSON de origem; nunca será alterado")
    parser.add_argument("--email", help="E-mail da conta criada no Salom Finance (necessário com --apply)")
    parser.add_argument("--apply", action="store_true", help="Grava em data/salom.db; sem esta opção só valida e resume")
    args = parser.parse_args()
    source = args.source.resolve()
    if not source.is_file():
        parser.error(f"Arquivo não encontrado: {source}")
    data, digest, summary = inspect(source)
    print(f"Origem: {source.name} | SHA-256: {digest}")
    print("Resumo sem dados pessoais:", json.dumps(summary, ensure_ascii=False, default=str))
    if not args.apply:
        print("Prévia validada. Nenhum dado foi gravado. Use --apply --email ... após criar sua conta.")
        return
    if not args.email:
        parser.error("--email é obrigatório com --apply")
    result = apply(data, digest, source, args.email)
    print("Importação concluída:", json.dumps(result, ensure_ascii=False))
    check = verify(data, args.email)
    print("Reconciliação:", json.dumps(check, ensure_ascii=False))
    print("Aviso: saldos de conta foram preservados como saldos de abertura; o JSON não registra histórico de aportes de metas.")
    if not check["all_checks_passed"]:
        raise SystemExit("A importação foi gravada, mas a reconciliação apontou diferenças. Preserve ambas as bases e não repita a migração.")


if __name__ == "__main__":
    main()
