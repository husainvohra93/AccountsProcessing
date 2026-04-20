"""
Bank Statement Agent — direct pipeline (zero API cost).

Calls parse → categorize → generate in sequence without Claude orchestration.
"""

import logging
import uuid
from pathlib import Path

from app.tools import ToolRegistry

logger = logging.getLogger(__name__)


class BankStatementAgent:

    def __init__(self, output_dir: Path, client_slug: str | None = None):
        self._output_dir = output_dir
        self._registry   = ToolRegistry(client_slug=client_slug)

    def process(self, file_path: str, file_type: str) -> dict:
        output_path = str(self._output_dir / f"{uuid.uuid4().hex}_summary.xlsx")

        # Step 1 — parse
        logger.info("Parsing %s (%s)", file_path, file_type)
        parse_result = self._registry.parse_bank_statement(file_path, file_type)
        if not parse_result.get("success"):
            return {"status": "error", "detail": parse_result.get("error", "Parsing failed.")}

        # Step 2 — categorise
        logger.info("Categorising %d transactions", parse_result["total_transactions"])
        cat_result = self._registry.categorize_transactions()
        if not cat_result.get("success"):
            return {"status": "error", "detail": cat_result.get("error", "Categorisation failed.")}

        # Step 3 — generate Excel
        logger.info("Generating Excel → %s", output_path)
        gen_result = self._registry.generate_excel_summary(output_path)
        if not gen_result.get("success"):
            return {"status": "error", "detail": gen_result.get("error", "Excel generation failed.")}

        stats = {
            "total_transactions": gen_result["total_transactions"],
            "credit_count":       gen_result["credit_count"],
            "debit_count":        gen_result["debit_count"],
            "credit_total":       gen_result["credit_total"],
            "debit_total":        gen_result["debit_total"],
            "net_balance":        gen_result["net_balance"],
        }

        # Build a simple programmatic summary (no API call)
        dr = parse_result["date_range"]
        breakdown = cat_result.get("category_breakdown", {})
        top = sorted(breakdown.items(), key=lambda x: -x[1]["total"])[:3]
        top_str = ", ".join(f"{cat} (₹{info['total']:,.0f})" for cat, info in top)
        summary = (
            f"Statement covers {dr['from']} to {dr['to']}. "
            f"{gen_result['credit_count']} credits totalling ₹{gen_result['credit_total']:,.2f}; "
            f"{gen_result['debit_count']} debits totalling ₹{gen_result['debit_total']:,.2f}. "
            + (f"Top categories: {top_str}." if top_str else "")
        )

        return {
            "status":   "ok",
            "filename": Path(output_path).name,
            "stats":    stats,
            "summary":  summary,
        }
