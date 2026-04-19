"""
Transaction normalizer — detects columns and converts raw DataFrames into
a clean list of transaction dicts.
"""

import re
from datetime import datetime
from typing import Optional

import pandas as pd


DATE_FORMATS = [
    "%d/%m/%Y", "%d-%m-%Y", "%d/%m/%y", "%d-%m-%y",
    "%d %b %Y", "%d %B %Y", "%d-%b-%Y", "%d/%b/%Y",
    "%d %b %y", "%d-%b-%y", "%d/%b/%y",
    "%Y-%m-%d", "%Y/%m/%d",
    "%d.%m.%Y", "%d.%m.%y",
]

# Lower-case substrings that identify each standard column role
COLUMN_ALIASES: dict[str, list[str]] = {
    "date": [
        "tran date", "txn date", "transaction date", "value date",
        "posting date", "date",
    ],
    "description": [
        "particulars", "narration", "description", "transaction details",
        "transaction remarks", "remarks", "details", "chq/ref number",
        "ref no./cheque no.", "mode/ref no./chq no./narration", "mode",
    ],
    "debit": [
        "withdrawal amount", "withdrawal amt", "withdrawals", "withdrawal",
        "debit amount", "debit amt", "debit(dr)", "dr amount", "debit", "dr",
        "amount debited",
    ],
    "credit": [
        "deposit amount", "deposit amt", "deposits", "deposit",
        "credit amount", "credit amt", "credit(cr)", "cr amount", "credit", "cr",
        "amount credited",
    ],
    "balance": [
        "closing balance", "available balance", "running balance", "balance",
    ],
    "cheque": [
        "cheque number", "cheque no", "chq no", "chq/ref no",
        "ref no", "reference no", "cheque", "chq",
    ],
}


# ── Helpers ───────────────────────────────────────────────────────────────────

def parse_date(value) -> Optional[datetime]:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, pd.Timestamp):
        return value.to_pydatetime()
    text = str(value).strip()
    if not text or text.lower() in ("nan", "none", "nat", "-"):
        return None
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


def clean_amount(value) -> Optional[float]:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        v = float(value)
        return v if v > 0 else None
    text = str(value).strip()
    if not text or text.lower() in ("nan", "none", "-", ""):
        return None
    text = re.sub(r"[₹Rs\s,]", "", text)
    try:
        amt = float(text)
        return amt if amt > 0 else None
    except ValueError:
        return None


def detect_columns(df: pd.DataFrame) -> dict:
    """Return a mapping of standard field name → actual column name in df."""
    mapping: dict[str, str] = {}
    for std_name, aliases in COLUMN_ALIASES.items():
        for col in df.columns:
            h = str(col).lower().strip()
            if any(alias in h for alias in aliases):
                if std_name not in mapping:
                    mapping[std_name] = col
                break
    return mapping


def find_header_row(df: pd.DataFrame) -> int:
    """Scan the first 20 rows for the one that looks like a table header."""
    date_hints = {"date", "tran", "txn", "transaction"}
    amount_hints = {"debit", "credit", "withdrawal", "deposit", "amount"}
    for i in range(min(20, len(df))):
        vals = [str(v).lower().strip() for v in df.iloc[i] if pd.notna(v)]
        has_date = any(any(h in v for h in date_hints) for v in vals)
        has_amt = any(any(h in v for h in amount_hints) for v in vals)
        if has_date and has_amt:
            return i
    return 0


# ── Normalization ─────────────────────────────────────────────────────────────

def normalize_transactions(df: pd.DataFrame) -> list[dict]:
    """Convert a raw DataFrame into a clean list of transaction dicts."""
    col_map = detect_columns(df)

    if "date" not in col_map:
        raise ValueError(
            f"Could not detect a date column. Found columns: {list(df.columns)}"
        )
    if "debit" not in col_map and "credit" not in col_map:
        raise ValueError(
            f"Could not detect debit/credit columns. Found columns: {list(df.columns)}"
        )

    transactions: list[dict] = []

    for _, row in df.iterrows():
        dt = parse_date(row.get(col_map["date"]))
        if dt is None:
            continue

        desc = str(row.get(col_map.get("description", "__missing__"), "")).strip()
        if desc.lower() in ("nan", "none", ""):
            desc = ""

        debit = clean_amount(row.get(col_map["debit"])) if "debit" in col_map else None
        credit = clean_amount(row.get(col_map["credit"])) if "credit" in col_map else None

        cheque = None
        if "cheque" in col_map:
            raw = str(row.get(col_map["cheque"], "")).strip()
            if raw and raw.lower() not in ("nan", "none", "", "-"):
                cheque = raw

        if debit:
            transactions.append({
                "date": dt, "description": desc,
                "amount": debit, "type": "debit",
                "cheque": cheque, "category": None,
            })
        if credit:
            transactions.append({
                "date": dt, "description": desc,
                "amount": credit, "type": "credit",
                "cheque": cheque, "category": None,
            })

    return transactions
