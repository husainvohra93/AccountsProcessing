"""
Tool definitions and implementations for the Bank Statement Agent.

Design: tools share state via the ToolRegistry instance so that large
transaction lists are never serialised into the message thread — Claude
only sees counts and summaries, keeping the context lean.
"""

from pathlib import Path

from app.parser import parse_pdf, parse_excel
from app.normalizer import normalize_transactions
from app.categorizer import categorize_transactions
from app.output import generate_summary_excel

# client_slug is threaded through ToolRegistry so the rule engine can load
# client-specific mappings without passing it through the Claude message thread.


# ── Tool schemas (passed to Claude) ──────────────────────────────────────────

TOOL_SCHEMAS = [
    {
        "name": "parse_bank_statement",
        "description": (
            "Parse a bank statement file (PDF or Excel) and extract all transactions. "
            "Transactions are stored internally. Returns a summary of what was found."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "file_path": {
                    "type": "string",
                    "description": "Absolute path to the bank statement file.",
                },
                "file_type": {
                    "type": "string",
                    "enum": ["pdf", "excel"],
                    "description": "File format — 'pdf' or 'excel'.",
                },
            },
            "required": ["file_path", "file_type"],
        },
    },
    {
        "name": "categorize_transactions",
        "description": (
            "Categorise all previously parsed transactions using Indian banking context. "
            "Results are stored internally. Returns a category-wise breakdown."
        ),
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": [],
        },
    },
    {
        "name": "generate_excel_summary",
        "description": (
            "Generate a formatted Excel workbook (Summary, Credit, Debit sheets) "
            "from the categorised transactions. Returns totals and the output path."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "output_path": {
                    "type": "string",
                    "description": "Absolute path where the Excel file should be saved.",
                },
            },
            "required": ["output_path"],
        },
    },
]


# ── Tool registry — holds shared state between tool calls ─────────────────────

class ToolRegistry:
    """
    Stateful container for tool implementations.
    Transactions flow through parse → categorize → generate
    without ever being serialised into the Claude message thread.
    """

    def __init__(self, client_slug: str | None = None):
        self._client_slug = client_slug
        self._transactions: list[dict] = []   # set by parse, read by categorize
        self._categorized: list[dict] = []    # set by categorize, read by generate

    # ── Tool: parse ───────────────────────────────────────────────────────────

    def parse_bank_statement(self, file_path: str, file_type: str) -> dict:
        try:
            df = parse_pdf(file_path) if file_type == "pdf" else parse_excel(file_path)
            self._transactions = normalize_transactions(df)

            if not self._transactions:
                return {
                    "success": False,
                    "error": "No transactions found. The file may not contain a valid transaction table.",
                }

            n_cr = sum(1 for t in self._transactions if t["type"] == "credit")
            n_dr = sum(1 for t in self._transactions if t["type"] == "debit")

            dates = [t["date"] for t in self._transactions]
            return {
                "success": True,
                "total_transactions": len(self._transactions),
                "credit_transactions": n_cr,
                "debit_transactions": n_dr,
                "date_range": {
                    "from": min(dates).strftime("%d/%m/%Y"),
                    "to":   max(dates).strftime("%d/%m/%Y"),
                },
                "message": f"Extracted {len(self._transactions)} transactions. Ready for categorisation.",
            }
        except Exception as exc:
            return {"success": False, "error": str(exc)}

    # ── Tool: categorize ─────────────────────────────────────────────────────

    def categorize_transactions(self) -> dict:
        if not self._transactions:
            return {"success": False, "error": "No transactions loaded. Run parse_bank_statement first."}

        try:
            self._categorized = categorize_transactions(
                [t.copy() for t in self._transactions],
                client_slug=self._client_slug,
            )

            # Build category breakdown for Claude's awareness
            breakdown: dict[str, dict] = {}
            for t in self._categorized:
                cat = t.get("category") or "Others"
                entry = breakdown.setdefault(cat, {"count": 0, "total": 0.0, "type": t["type"]})
                entry["count"] += 1
                entry["total"] = round(entry["total"] + t["amount"], 2)

            return {
                "success": True,
                "total_categorised": len(self._categorized),
                "category_breakdown": breakdown,
                "message": "All transactions categorised. Ready to generate Excel summary.",
            }
        except Exception as exc:
            return {"success": False, "error": str(exc)}

    # ── Tool: generate ────────────────────────────────────────────────────────

    def generate_excel_summary(self, output_path: str) -> dict:
        if not self._categorized:
            return {"success": False, "error": "No categorised transactions. Run categorize_transactions first."}

        try:
            credit_total, debit_total = generate_summary_excel(self._categorized, output_path)
            n_cr = sum(1 for t in self._categorized if t["type"] == "credit")
            n_dr = sum(1 for t in self._categorized if t["type"] == "debit")

            return {
                "success": True,
                "output_path": output_path,
                "filename": Path(output_path).name,
                "credit_total":  round(credit_total, 2),
                "debit_total":   round(debit_total, 2),
                "net_balance":   round(credit_total - debit_total, 2),
                "credit_count":  n_cr,
                "debit_count":   n_dr,
                "total_transactions": len(self._categorized),
                "message": "Excel summary generated successfully.",
            }
        except Exception as exc:
            return {"success": False, "error": str(exc)}

    # ── Dispatcher ────────────────────────────────────────────────────────────

    def execute(self, tool_name: str, tool_input: dict) -> dict:
        if tool_name == "parse_bank_statement":
            return self.parse_bank_statement(**tool_input)
        elif tool_name == "categorize_transactions":
            return self.categorize_transactions()
        elif tool_name == "generate_excel_summary":
            return self.generate_excel_summary(**tool_input)
        else:
            return {"success": False, "error": f"Unknown tool: {tool_name}"}
