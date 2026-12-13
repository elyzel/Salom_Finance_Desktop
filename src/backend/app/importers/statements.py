import csv
import io
import re
import unicodedata
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from html import unescape

MAX_ROWS = 10_000
MAX_AMOUNT_CENTS = 9_000_000_000_000_000
MAX_PDF_PAGES = 500
MAX_PDF_TEXT_CHARS = 10_000_000
DATE_COLUMNS = {"DATA", "DATE", "DT LANCAMENTO", "DATA LANCAMENTO", "POSTED DATE"}
DESCRIPTION_COLUMNS = {"DESCRICAO", "HISTORICO", "DESCRIPTION", "MEMO", "LANCAMENTO", "DETALHES", "NAME"}
AMOUNT_COLUMNS = {"VALOR", "AMOUNT", "VALOR R$", "VALOR (R$)", "TRANSACTION AMOUNT"}
TYPE_COLUMNS = {"TIPO", "TYPE", "TRANSACTION TYPE"}
CREDIT_COLUMNS = {"CREDITO", "CREDIT", "DEPOSITO", "DEPOSIT"}
DEBIT_COLUMNS = {"DEBITO", "DEBIT", "SAQUE", "WITHDRAWAL"}
PDF_DATE = re.compile(r"^\s*(\d{2}/\d{2}/\d{4}|\d{4}-\d{2}-\d{2})\b")
PDF_AMOUNT = re.compile(r"(?<!\S)(?P<amount>-?\(?\s*(?:R\$\s*)?[\d.]+,\d{2}\s*\)?)(?:\s*(?P<marker>[DC]))?(?!\S)", re.IGNORECASE)
PDF_DATE_ROW = re.compile(r"^\s*(?P<date>\d{2}/\d{2}/\d{4}|\d{4}-\d{2}-\d{2})\b\s*(?P<rest>.*)$")


def _normalize(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value or "")
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch)).strip().upper()


def _date(value: str) -> date | None:
    value = (value or "").strip()
    for fmt in ("%Y%m%d", "%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%m/%d/%Y"):
        try:
            return datetime.strptime(value[:8] if fmt == "%Y%m%d" else value, fmt).date()
        except ValueError:
            continue
    return None


def _money(value: str) -> tuple[int, int] | None:
    raw = (value or "").strip().replace("R$", "").replace(" ", "").replace("\u00a0", "")
    negative = raw.startswith("-") or (raw.startswith("(") and raw.endswith(")"))
    raw = raw.strip("()")
    raw = raw.lstrip("+-")
    if not raw:
        return None
    if "," in raw and "." in raw:
        decimal_mark = "," if raw.rfind(",") > raw.rfind(".") else "."
        grouping_mark = "." if decimal_mark == "," else ","
        raw = raw.replace(grouping_mark, "").replace(decimal_mark, ".")
    elif "," in raw:
        tail = raw.rsplit(",", 1)[1]
        raw = raw.replace(",", ".") if len(tail) <= 2 else raw.replace(",", "")
    elif "." in raw:
        tail = raw.rsplit(".", 1)[1]
        if len(tail) > 2:
            raw = raw.replace(".", "")
    try:
        decimal = Decimal(raw)
        cents = int((abs(decimal) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    except (InvalidOperation, ValueError):
        return None
    if cents > MAX_AMOUNT_CENTS:
        raise ValueError("O extrato contém um valor acima do limite suportado.")
    return (cents, -1 if negative else 1)


def _kind(raw: str | None, sign: int) -> str:
    text = _normalize(raw or "")
    if text in {"XFER", "TRANSFER", "TRANSFERENCIA", "TRANSFERENCIA ENTRE CONTAS", "TRN"}:
        return "Transferência"
    if text in {"CREDIT", "CREDITO", "C", "RECEITA", "INCOME", "DEP", "DIRECTDEP", "DEPOSITO", "DEPOSIT", "SALARIO"}:
        return "Receita"
    if text in {"DEBIT", "DEBITO", "D", "DESPESA", "EXPENSE", "ATM", "POS", "CHECK", "FEE", "SAQUE"}:
        return "Despesa"
    return "Receita" if sign >= 0 else "Despesa"


def parse_ofx(content: str) -> tuple[list[dict], int]:
    rows = []
    ignored = 0
    for block in re.findall(r"<STMTTRN\b[^>]*>(.*?)</STMTTRN\s*>", content, re.IGNORECASE | re.DOTALL):
        def field(tag: str) -> str | None:
            match = re.search(rf"<{tag}\s*>([^\r\n<]*)", block, re.IGNORECASE)
            return unescape(match.group(1).strip()) if match else None

        occurred_on = _date(field("DTPOSTED") or "")
        money = _money(field("TRNAMT") or "")
        if not occurred_on or money is None:
            ignored += 1
            continue
        cents, sign = money
        if cents <= 0:
            ignored += 1
            continue
        description = (field("MEMO") or field("NAME") or "Lançamento sem descrição").strip()[:250]
        rows.append({"entry_date": occurred_on.isoformat(), "amount_cents": cents, "kind": _kind(field("TRNTYPE"), sign), "description": description, "external_id": field("FITID")})
        if len(rows) > MAX_ROWS:
            raise ValueError("O extrato excede o limite de 10.000 lançamentos.")
    return rows, ignored


def _csv_rows(content: str) -> tuple[list[dict], int]:
    try:
        delimiter = csv.Sniffer().sniff(content[:4096], delimiters=";,").delimiter
    except csv.Error:
        delimiter = ";" if content[:4096].count(";") > content[:4096].count(",") else ","
    records = list(csv.reader(io.StringIO(content), delimiter=delimiter))
    if not records:
        return [], 0
    headers = [_normalize(cell) for cell in records[0]]
    def index(candidates: set[str]) -> int | None:
        return next((position for position, header in enumerate(headers) if header in candidates), None)

    date_index, desc_index, amount_index = index(DATE_COLUMNS), index(DESCRIPTION_COLUMNS), index(AMOUNT_COLUMNS)
    credit_index, debit_index, type_index = index(CREDIT_COLUMNS), index(DEBIT_COLUMNS), index(TYPE_COLUMNS)
    if date_index is None or (amount_index is None and credit_index is None and debit_index is None):
        raise ValueError("Não identifiquei as colunas de data e valor. Use cabeçalhos como Data, Descrição e Valor.")
    rows = []
    ignored = 0
    for record in records[1:]:
        if not record or date_index >= len(record) or not record[date_index].strip():
            continue
        occurred_on = _date(record[date_index])
        if not occurred_on:
            ignored += 1
            continue
        amount = None
        if amount_index is not None and amount_index < len(record) and record[amount_index].strip():
            amount = _money(record[amount_index])
        elif credit_index is not None and credit_index < len(record) and record[credit_index].strip():
            amount = _money(record[credit_index])
            if amount:
                amount = (amount[0], 1)
        elif debit_index is not None and debit_index < len(record) and record[debit_index].strip():
            amount = _money(record[debit_index])
            if amount:
                amount = (amount[0], -1)
        if amount is None:
            ignored += 1
            continue
        cents, sign = amount
        if cents <= 0:
            ignored += 1
            continue
        description = record[desc_index].strip()[:250] if desc_index is not None and desc_index < len(record) else "Lançamento sem descrição"
        type_value = record[type_index] if type_index is not None and type_index < len(record) else None
        rows.append({"entry_date": occurred_on.isoformat(), "amount_cents": cents, "kind": _kind(type_value, sign), "description": description or "Lançamento sem descrição", "external_id": None})
        if len(rows) > MAX_ROWS:
            raise ValueError("O extrato excede o limite de 10.000 lançamentos.")
    return rows, ignored


def _pdf_rows(raw: bytes) -> tuple[list[dict], int]:
    try:
        import pdfplumber
    except ImportError as exc:
        raise ValueError("A leitura de PDF requer a dependência pdfplumber. Reinstale os requisitos do backend.") from exc
    try:
        with pdfplumber.open(io.BytesIO(raw)) as pdf:
            if len(pdf.pages) > MAX_PDF_PAGES:
                raise ValueError("O PDF excede o limite de 500 páginas.")
            text_parts = []
            text_size = 0
            for page in pdf.pages:
                page_text = page.extract_text() or ""
                text_size += len(page_text)
                if text_size > MAX_PDF_TEXT_CHARS:
                    raise ValueError("O PDF contém texto demais para gerar uma prévia segura.")
                text_parts.append(page_text)
            text = "\n".join(text_parts)
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Não foi possível ler o PDF. Ele pode estar corrompido ou protegido por senha.") from exc
    if not text.strip():
        raise ValueError("O PDF não contém texto extraível. PDFs digitalizados por imagem precisam de OCR, ainda não disponível.")
    # Bank statements often place the daily closing balance on a date-only row.
    # Parse only within the transaction table, and require both description and amount.
    lines = text.splitlines()
    normalized = [_normalize(line) for line in lines]
    has_statement_table = any("LANCAMENTOS" in line and "DESCRICAO" in line and "VALOR" in line for line in normalized)
    in_table = not has_statement_table
    rows, ignored = [], 0
    pending: tuple[date, str] | None = None

    def save_pending(value: tuple[date, str] | None) -> None:
        nonlocal ignored
        if value is None:
            return
        occurred_on, content = value
        matches = list(PDF_AMOUNT.finditer(content))
        if not matches:
            if content.strip():
                ignored += 1
            return
        # The first amount is the transaction value; later numbers in descriptions
        # (e.g. installment counts) are uncommon, so use the final table value.
        match = matches[-1]
        description = (content[:match.start()] + " " + content[match.end():]).strip(" -\t")
        description = " ".join(description.split())
        amount = _money(match.group("amount"))
        if not description or amount is None or amount[0] <= 0:
            ignored += 1
            return
        cents, sign = amount
        marker = (match.group("marker") or "").upper()
        rows.append({"entry_date": occurred_on.isoformat(), "amount_cents": cents, "kind": _kind(marker, sign), "description": description[:250], "external_id": None})
        if len(rows) > MAX_ROWS:
            raise ValueError("O extrato excede o limite de 10.000 lançamentos.")

    for index, line in enumerate(lines):
        norm = normalized[index]
        if has_statement_table and not in_table:
            if "DATA" in norm and "LANCAMENTOS" in norm and "DESCRICAO" in norm:
                in_table = True
            continue
        if has_statement_table and ("POSICAO CONSOLIDADA" in norm or norm.strip() == "LIMITES"):
            save_pending(pending)
            pending = None
            break
        date_match = PDF_DATE_ROW.match(line)
        if date_match:
            save_pending(pending)
            occurred_on = _date(date_match.group("date"))
            rest = date_match.group("rest").strip()
            # Date followed by a bare monetary value is a daily balance, not a transaction.
            amount_matches = list(PDF_AMOUNT.finditer(rest))
            remainder = PDF_AMOUNT.sub("", rest).strip(" -\t")
            if occurred_on and remainder:
                pending = (occurred_on, rest)
            else:
                pending = None
                if occurred_on and rest and amount_matches:
                    ignored += 1
            continue
        if pending and line.strip():
            # Some extractors put the transaction amount at the start of the next
            # physical line and leave the wrapped description after it.
            pending = (pending[0], f"{pending[1]} {line.strip()}")
    save_pending(pending)
    return rows, ignored


def parse_statement(filename: str, raw: bytes) -> tuple[list[dict], int]:
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension not in {"ofx", "qfx", "csv", "pdf"}:
        raise ValueError("Formato não suportado. Selecione um arquivo OFX, QFX, CSV ou PDF.")
    if extension == "pdf":
        rows, ignored = _pdf_rows(raw)
        if not rows:
            raise ValueError("Não encontrei lançamentos válidos no PDF. A extração é aproximada; use um PDF com texto selecionável e linhas com data, descrição e valor.")
        return rows, ignored
    try:
        content = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        content = raw.decode("cp1252")
    rows, ignored = parse_ofx(content) if extension in {"ofx", "qfx"} else _csv_rows(content)
    if not rows:
        raise ValueError("Não encontrei lançamentos válidos neste arquivo.")
    return rows, ignored


def normalized_description(value: str) -> str:
    return " ".join(_normalize(value).split())
