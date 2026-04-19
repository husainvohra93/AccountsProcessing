"""
AI-powered transaction categorizer.
Uses Claude to batch-classify transactions with Indian banking context.
"""

import json
import re

import os
import anthropic
from dotenv import load_dotenv

load_dotenv()

CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-4-6")
BATCH_SIZE = 100

CATEGORIZATION_SYSTEM = """You are an expert Indian Chartered Accountant helping to categorize bank transactions
for a personal or HNI account. Analyze each transaction and assign the single best-fit category.

CREDIT categories (choose one):
  Salary | Business Income | Bank Interest | FD Interest | Mutual Fund Redemption |
  LIC Maturity/Claim | Pension/Superannuation | Dividend | Rental Income |
  Refund/Reversal | Tax Refund | Gift/Transfer Received | Loan Disbursed | Others

DEBIT categories (choose one):
  Rent | Mutual Fund SIP | Mutual Fund Investment | LIC/Insurance Premium |
  Income Tax Payment | GST/TDS Payment | Food & Dining | Utilities |
  Mobile/Internet/DTH | Medical | Shopping | Travel & Transport |
  EMI/Loan Repayment | Credit Card Payment | ATM Withdrawal |
  Transfer to Family/Friends | Education | Entertainment |
  Charity/Donation | Bank Charges | Investment | Others

Key context clues for Indian transactions:
  NACH / ECS / SI    → SIP, EMI, insurance premium (check description)
  NEFT / RTGS / IMPS → electronic transfer (infer from name)
  UPI                → Zomato/Swiggy=Food, Uber/Ola=Travel, Amazon=Shopping, etc.
  ATM / CDM          → ATM Withdrawal
  INT / INTRST       → Bank Interest or FD Interest
  CLG / CHQ          → Cheque clearing
  TDS / ITNS / CHALLAN → Income Tax Payment or Tax Refund
  DIV                → Dividend
  MF / MUTUAL / FOLIO → Mutual Fund SIP or Redemption
  SUPERANNUATION / PENSION / LIC → Pension/Superannuation or LIC Maturity

Return ONLY a JSON array — no explanation, no markdown:
[{"index": 0, "category": "Salary", "cheque_no": null}, ...]

"cheque_no": if a cheque or reference number appears in the description extract it, else null.
"""


def categorize_transactions(
    transactions: list[dict],
    client: anthropic.Anthropic,
    progress_callback=None,
) -> list[dict]:
    """
    Batch-categorize all transactions using Claude.

    Args:
        transactions:       list of normalized transaction dicts
        client:             initialized Anthropic client
        progress_callback:  optional callable(current, total) for UI progress
    """
    if not transactions:
        return transactions

    total = len(transactions)

    for batch_start in range(0, total, BATCH_SIZE):
        batch = transactions[batch_start: batch_start + BATCH_SIZE]
        end = min(batch_start + BATCH_SIZE, total)

        if progress_callback:
            progress_callback(batch_start, total)

        payload = [
            {
                "index": i,
                "date": t["date"].strftime("%d/%m/%Y"),
                "description": t["description"],
                "amount": t["amount"],
                "type": t["type"],
            }
            for i, t in enumerate(batch)
        ]

        message = client.messages.create(
            model=CLAUDE_MODEL,
            max_tokens=4096,
            system=CATEGORIZATION_SYSTEM,
            messages=[{
                "role": "user",
                "content": (
                    "Categorize these Indian bank transactions and return ONLY the JSON array:\n\n"
                    + json.dumps(payload, indent=2)
                ),
            }],
        )

        raw = message.content[0].text.strip()
        match = re.search(r"\[.*\]", raw, re.DOTALL)
        if not match:
            for t in batch:
                if t["category"] is None:
                    t["category"] = "Others"
            continue

        results = json.loads(match.group())
        for item in results:
            idx = batch_start + item["index"]
            transactions[idx]["category"] = item.get("category", "Others")
            if not transactions[idx]["cheque"] and item.get("cheque_no"):
                transactions[idx]["cheque"] = str(item["cheque_no"])

    if progress_callback:
        progress_callback(total, total)

    return transactions
