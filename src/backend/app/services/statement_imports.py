import hashlib
import json

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.importers.statements import normalized_description, parse_statement
from app.models.entities import Account, CategorizationRule, Category, ImportBatch, LedgerEntry
from app.schemas import ImportConfirm
from app.services.ledger import _balance_effect, _validate_refs

MAX_FILE_BYTES = 5 * 1024 * 1024


def _import_key(account_id: int, row: dict) -> str:
    fitid = (row.get("external_id") or "").strip().casefold()
    identity = {"account": account_id, "fitid": fitid} if fitid else {
        "account": account_id,
        "date": row["entry_date"],
        "amount": row["amount_cents"],
        "kind": row["kind"],
        "description": normalized_description(row["description"]),
    }
    digest = hashlib.sha256(json.dumps(identity, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
    return f"stmt:{digest}"


def _rules_for_user(db: Session, user_id: int):
    return db.scalars(select(CategorizationRule).where(CategorizationRule.user_id == user_id).order_by(CategorizationRule.id)).all()


def preview_statement(db: Session, user_id: int, account_id: int, filename: str, raw: bytes):
    if len(raw) > MAX_FILE_BYTES:
        raise HTTPException(status_code=413, detail="O arquivo excede o limite de 5 MB.")
    account = db.scalar(select(Account).where(Account.id == account_id, Account.user_id == user_id, Account.archived.is_(False)))
    if not account:
        raise HTTPException(status_code=404, detail="Conta não encontrada ou arquivada.")
    try:
        parsed, ignored_rows = parse_statement(filename, raw)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    digest = hashlib.sha256(raw).hexdigest()
    categories = {row.id: row for row in db.scalars(select(Category).where(Category.user_id == user_id)).all()}
    rules = _rules_for_user(db, user_id)
    rules.sort(key=lambda rule: (-len(normalized_description(rule.phrase)), rule.id))
    rows, keys_in_file = [], set()
    for position, parsed_row in enumerate(parsed, 1):
        import_key = _import_key(account_id, parsed_row)
        previous = db.scalar(select(LedgerEntry.id).where(LedgerEntry.user_id == user_id, LedgerEntry.import_key.like(f"{import_key}%")).limit(1))
        duplicate = bool(previous) or import_key in keys_in_file
        keys_in_file.add(import_key)
        normalized_description_value = normalized_description(parsed_row["description"])
        matched_rule = next((rule for rule in rules if rule.transaction_kind == parsed_row["kind"] and normalized_description(rule.phrase) and normalized_description(rule.phrase) in normalized_description_value and rule.category_id in categories and categories[rule.category_id].kind == parsed_row["kind"]), None)
        rows.append({
            "row_id": position,
            "import_key": import_key,
            "entry_date": parsed_row["entry_date"],
            "amount_cents": parsed_row["amount_cents"],
            "description": parsed_row["description"][:250],
            "kind": parsed_row["kind"],
            "external_id": bool(parsed_row.get("external_id")),
            "suggested_category_id": matched_rule.category_id if matched_rule else None,
            "matched_rule": matched_rule.phrase if matched_rule else None,
            "duplicate": duplicate,
        })
    return {"digest": digest, "filename": filename[:255], "account_id": account_id, "rows": rows, "duplicates": sum(row["duplicate"] for row in rows), "rules_applied": sum(row["matched_rule"] is not None for row in rows), "ignored_rows": ignored_rows}


def _exists_for_key(db: Session, user_id: int, import_key: str) -> bool:
    return db.scalar(select(LedgerEntry.id).where(LedgerEntry.user_id == user_id, LedgerEntry.import_key.like(f"{import_key}%")).limit(1)) is not None


def confirm_statement(db: Session, user_id: int, payload: ImportConfirm):
    account = db.scalar(select(Account).where(Account.id == payload.account_id, Account.user_id == user_id, Account.archived.is_(False)))
    if not account:
        raise HTTPException(status_code=404, detail="Conta não encontrada ou arquivada.")
    category_rows = db.scalars(select(Category).where(Category.user_id == user_id)).all()
    categories = {row.id: row for row in category_rows}
    rules = _rules_for_user(db, user_id)
    rules_by_phrase = {(normalized_description(rule.phrase), rule.transaction_kind): rule for rule in rules}
    imported, duplicate_count, rules_saved = 0, 0, 0
    seen_rows, claimed_keys = set(), set()
    try:
        for item in payload.entries:
            if item.row_id in seen_rows:
                raise HTTPException(status_code=422, detail="A lista de revisão contém linhas repetidas.")
            seen_rows.add(item.row_id)
            description = item.description.strip()
            if not description:
                raise HTTPException(status_code=422, detail=f"A linha {item.row_id} está sem descrição.")
            if item.kind == "Transferência":
                destination = item.destination_account_id
                if destination is None:
                    raise HTTPException(status_code=422, detail=f"Escolha a conta de destino da linha {item.row_id}.")
                _validate_refs(db, user_id, item.kind, account.id, None, destination)
                category_id = None
            else:
                if item.destination_account_id is not None:
                    raise HTTPException(status_code=422, detail=f"A linha {item.row_id} não pode ter conta de destino.")
                category = categories.get(item.category_id)
                if not category or category.kind != item.kind:
                    raise HTTPException(status_code=422, detail=f"Escolha uma categoria válida para a linha {item.row_id}.")
                category_id = category.id
                _validate_refs(db, user_id, item.kind, account.id, category_id, None)

            base_key = item.import_key
            already_imported = base_key in claimed_keys or _exists_for_key(db, user_id, base_key)
            if already_imported and not item.include_duplicate:
                duplicate_count += 1
                continue
            final_key = base_key
            if already_imported:
                suffix = 1
                while final_key in claimed_keys or _exists_for_key(db, user_id, final_key):
                    final_key = f"{base_key}:dup{suffix}"
                    suffix += 1
            claimed_keys.add(final_key)
            entry = LedgerEntry(
                user_id=user_id,
                import_key=final_key,
                kind=item.kind,
                entry_date=item.entry_date,
                amount_cents=item.amount_cents,
                description=description,
                account_id=account.id,
                category_id=category_id,
                destination_account_id=item.destination_account_id,
                scheduled=False,
            )
            db.add(entry)
            _balance_effect(db, user_id, entry)
            imported += 1

            if item.learn_rule and item.kind != "Transferência" and category_id and category_id != item.suggested_category_id:
                phrase = description[:200]
                rule_key = (normalized_description(phrase), item.kind)
                existing_rule = rules_by_phrase.get(rule_key)
                if existing_rule and existing_rule.category_id != category_id:
                    existing_rule.category_id = category_id
                    rules_saved += 1
                elif not existing_rule:
                    rule = CategorizationRule(user_id=user_id, phrase=phrase, category_id=category_id, transaction_kind=item.kind)
                    db.add(rule)
                    rules_by_phrase[rule_key] = rule
                    rules_saved += 1

        db.add(ImportBatch(user_id=user_id, file_digest=payload.digest, state="imported" if imported else "duplicates"))
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Uma ou mais linhas foram importadas em outra sessão. Atualize a prévia e tente novamente.") from exc
    except Exception:
        db.rollback()
        raise
    return {"imported": imported, "duplicates_skipped": duplicate_count, "rules_created": rules_saved}


def list_rules(db: Session, user_id: int):
    rules = _rules_for_user(db, user_id)
    categories = {row.id: row for row in db.scalars(select(Category).where(Category.user_id == user_id)).all()}
    return [{"id": rule.id, "phrase": rule.phrase, "kind": rule.transaction_kind, "category_id": rule.category_id, "category_name": categories[rule.category_id].name if rule.category_id in categories else "Categoria removida"} for rule in rules]


def delete_rule(db: Session, user_id: int, rule_id: int):
    rule = db.scalar(select(CategorizationRule).where(CategorizationRule.id == rule_id, CategorizationRule.user_id == user_id))
    if not rule:
        raise HTTPException(status_code=404, detail="Regra não encontrada.")
    db.delete(rule)
    db.commit()
