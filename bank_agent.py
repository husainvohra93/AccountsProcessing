#!/usr/bin/env python3
"""
Bank Statement Agent — CLI entry point.
F VOHRA & CO. · Chartered Accountants

Usage:
    python bank_agent.py statement.pdf
    python bank_agent.py statement.xlsx -o MyBankSummary.xlsx

Environment:
    ANTHROPIC_API_KEY  — required (or set in .env)
"""

import os
import sys
import argparse
from pathlib import Path

import anthropic
from dotenv import load_dotenv

load_dotenv()

from app.agent import BankStatementAgent

ALLOWED = {".pdf", ".xlsx", ".xls", ".xlsm"}
OUTPUT_DIR = Path(__file__).parent / "temp_outputs"
OUTPUT_DIR.mkdir(exist_ok=True)


def main():
    ap = argparse.ArgumentParser(
        description="F VOHRA & CO. — Bank Statement Agent (CLI)"
    )
    ap.add_argument("input", help="Path to bank statement (PDF or Excel)")
    ap.add_argument("-o", "--output", help="Output Excel path (default: temp_outputs/)")
    args = ap.parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        sys.exit(f"Error: File not found — {input_path}")

    ext = input_path.suffix.lower()
    if ext not in ALLOWED:
        sys.exit(f"Unsupported file type: {ext}  (expected .pdf, .xlsx, or .xls)")

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        sys.exit("Error: ANTHROPIC_API_KEY is not set. Add it to your .env file.")

    print(f"\nF VOHRA & CO. — Bank Statement Agent")
    print("─" * 44)
    print(f"File   : {input_path.name}")
    print(f"Model  : {os.getenv('CLAUDE_MODEL', 'claude-sonnet-4-6')}")
    print("─" * 44)

    # Override output dir if custom path given
    out_dir = Path(args.output).parent if args.output else OUTPUT_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    client    = anthropic.Anthropic(api_key=api_key)
    agent     = BankStatementAgent(client=client, output_dir=out_dir)
    file_type = "pdf" if ext == ".pdf" else "excel"

    print("Starting agent...\n")
    result = agent.process(file_path=str(input_path), file_type=file_type)

    if result.get("status") != "ok":
        sys.exit(f"\nFailed: {result.get('detail', 'Unknown error')}")

    s = result["stats"]
    print("\n" + "─" * 44)
    print(f"  Total Credits : ₹{s['credit_total']:>14,.2f}  ({s['credit_count']} txns)")
    print(f"  Total Debits  : ₹{s['debit_total']:>14,.2f}  ({s['debit_count']} txns)")
    print(f"  Net Balance   : ₹{s['net_balance']:>14,.2f}")
    print("─" * 44)

    if result.get("summary"):
        print(f"\nAgent summary:\n{result['summary']}")

    output_path = out_dir / result["filename"]
    if args.output:
        import shutil
        shutil.move(str(output_path), args.output)
        output_path = Path(args.output)

    print(f"\n  Saved → {output_path}\n")


if __name__ == "__main__":
    main()
