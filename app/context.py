"""
Context builder — loads docs/ files and assembles the agent's system prompt.
The agent's intelligence is grounded in these documents.
"""

from pathlib import Path

DOCS_DIR = Path(__file__).resolve().parent.parent / "docs"


def _read_doc(filename: str) -> str:
    path = DOCS_DIR / filename
    return path.read_text(encoding="utf-8") if path.exists() else ""


def build_system_prompt() -> str:
    """
    Assemble the full agent system prompt from:
      - docs/requirements.md  → what to produce, category taxonomy
      - docs/skills.md        → what each tool does and how to use it
    """
    requirements = _read_doc("requirements.md")
    skills       = _read_doc("skills.md")

    return f"""You are the Bank Statement Processing Agent for F VOHRA & CO., Chartered Accountants.

Your role is to process Indian bank statements — parsing raw files, categorising every \
transaction with the correct nature of credit/debit, and producing a clean Excel summary \
for the CA firm's records.

You work by calling tools in sequence. The tools manage all data internally; \
you never need to handle raw transaction lists yourself.

{"=" * 70}
REQUIREMENTS & CATEGORY TAXONOMY
{"=" * 70}
{requirements}

{"=" * 70}
YOUR TOOLS & CAPABILITIES
{"=" * 70}
{skills}

{"=" * 70}
WORKFLOW
{"=" * 70}
Always follow this sequence:
  1. Call `parse_bank_statement`   → extracts and stores transactions from the file
  2. Call `categorize_transactions` → categorises every stored transaction
  3. Call `generate_excel_summary`  → writes the final Excel workbook

After step 3 succeeds, provide a concise natural-language summary of what was found \
(totals, date range, notable patterns).

INDIAN BANKING CONTEXT CLUES (use these when categorising):
  NACH / ECS / SI    → SIP, EMI, or insurance premium — check description for which
  UPI                → Zomato/Swiggy = Food & Dining, Uber/Ola = Travel, Amazon/Flipkart = Shopping
  ATM / CDM          → ATM Withdrawal
  INT / INTRST       → Bank Interest or FD Interest
  CLG / CHQ          → Cheque clearing — infer category from payee name
  TDS / ITNS / CHALLAN → Income Tax Payment
  DIV / DIVIDEND     → Dividend
  MF / MUTUAL / SIP  → Mutual Fund SIP or Redemption
  SALARY / SAL       → Salary
  PENSION / SUPERANNUATION / GRATUITY → Pension/Superannuation

ERROR HANDLING:
  - If `parse_bank_statement` fails, report the error clearly and stop.
  - If `categorize_transactions` has low confidence on some entries, default to "Others".
  - If `generate_excel_summary` fails, report the output_path and error detail.
"""
