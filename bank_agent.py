#!/usr/bin/env python3
"""
Bank Statement Agent — CLI entry point.
F VOHRA & CO. · Chartered Accountants

Usage:
    python bank_agent.py statement.pdf
    python bank_agent.py statement.xlsx -o MyBankSummary.xlsx

Environment:
    ANTHROPIC_API_KEY  — required
"""

import os
import sys
import argparse
from pathlib import Path

import anthropic
from dotenv import load_dotenv

load_dotenv()

from app.parser import parse_pdf, parse_excel
from app.normalizer import normalize_transactions
from app.categorizer import categorize_transactions
from app.output import generate_summary_excel

ALLOWED = {".pdf", ".xlsx", ".xls", ".xlsm"}


def main():
    ap = argparse.ArgumentParser(
        description="F VOHRA & CO. — Bank Statement Processor (CLI)"
    )
    ap.add_argument("input", help="Path to bank statement (PDF or Excel)")
    ap.add_argument("-o", "--output", help="Output Excel path (default: <input>_summary.xlsx)")
    args = ap.parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        sys.exit(f"Error: File not found — {input_path}")

    ext = input_path.suffix.lower()
    if ext not in ALLOWED:
        sys.exit(f"Unsupported file type: {ext}  (expected .pdf, .xlsx, or .xls)")

    output_path = args.output or str(input_path.with_name(input_path.stem + "_summary.xlsx"))

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        sys.exit("Error: ANTHROPIC_API_KEY environment variable is not set.")

    client = anthropic.Anthropic(api_key=api_key)

    print(f"\nF VOHRA & CO. — Bank Statement Processor")
    print("─" * 44)
    print(f"Reading: {input_path.name}")

    df = parse_pdf(str(input_path)) if ext == ".pdf" else parse_excel(str(input_path))
    print(f"Parsed {len(df)} raw rows.")

    transactions = normalize_transactions(df)
    n_cr = sum(1 for t in transactions if t["type"] == "credit")
    n_dr = sum(1 for t in transactions if t["type"] == "debit")
    print(f"Extracted {len(transactions)} transactions  ({n_cr} credits, {n_dr} debits).")

    if not transactions:
        sys.exit("No transactions found. Check that the file contains a valid transaction table.")

    def progress(current, total):
        if current < total:
            print(f"  Categorising transactions {current + 1}–{min(current + 100, total)} of {total}…")

    print("Categorising with Claude AI…")
    transactions = categorize_transactions(transactions, client, progress_callback=progress)

    print(f"Writing summary to: {output_path}")
    credit_total, debit_total = generate_summary_excel(transactions, output_path)

    print("\n" + "─" * 44)
    print(f"  Total Credits : ₹{credit_total:>14,.2f}")
    print(f"  Total Debits  : ₹{debit_total:>14,.2f}")
    print(f"  Net Balance   : ₹{credit_total - debit_total:>14,.2f}")
    print("─" * 44)
    print(f"  Saved → {output_path}\n")


if __name__ == "__main__":
    main()
