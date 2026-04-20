"""
Rule-based transaction categoriser.
Replaces the previous Claude API batch categorisation.
Unmatched transactions are labelled "Suspense".
"""

from app.rule_engine import RuleEngine


def categorize_transactions(
    transactions: list[dict],
    client_slug: str | None = None,
    progress_callback=None,
) -> list[dict]:
    """
    Categorise all transactions using the rule engine.

    Args:
        transactions:      list of normalised transaction dicts
        client_slug:       slug of the active client (loads client-specific rules)
        progress_callback: optional callable(current, total) for UI progress
    """
    if not transactions:
        return transactions

    engine = RuleEngine(client_slug=client_slug)
    total  = len(transactions)

    for i, txn in enumerate(transactions):
        txn["category"] = engine.categorize(
            description=txn.get("description", ""),
            txn_type=txn.get("type", "debit"),
        )
        txn["comment"] = engine.get_comment(
            description=txn.get("description", ""),
            txn_type=txn.get("type", "debit"),
        )
        if progress_callback:
            progress_callback(i + 1, total)

    if progress_callback:
        progress_callback(total, total)

    return transactions
