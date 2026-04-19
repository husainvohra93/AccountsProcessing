"""
Bank Statement Agent — agentic loop.

Claude orchestrates the full pipeline using three tools:
  parse_bank_statement → categorize_transactions → generate_excel_summary

Context (system prompt) is built from docs/ so the agent's behaviour
is fully driven by the project's requirements and skills documentation.
"""

import json
import logging
import os
import uuid
from pathlib import Path

import anthropic

from app.context import build_system_prompt
from app.tools import TOOL_SCHEMAS, ToolRegistry

logger = logging.getLogger(__name__)

CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-4-6")
MAX_ITERATIONS = 10  # safety cap on the agentic loop


class BankStatementAgent:
    """
    Stateful agent that processes one bank statement per instance.
    Each request to the web app creates a fresh agent.
    """

    def __init__(self, client: anthropic.Anthropic, output_dir: Path):
        self._client     = client
        self._output_dir = output_dir
        self._system     = build_system_prompt()   # grounded in docs/
        self._registry   = ToolRegistry(client)    # owns transaction state
        self._stats: dict = {}

    # ── Public entry point ────────────────────────────────────────────────────

    def process(self, file_path: str, file_type: str) -> dict:
        """
        Run the full agentic pipeline and return a result dict with:
          status, filename, stats, summary (Claude's natural-language report)
        """
        output_path = str(self._output_dir / f"{uuid.uuid4().hex}_summary.xlsx")

        messages = [
            {
                "role": "user",
                "content": (
                    f"Please process the bank statement at '{file_path}' "
                    f"(file type: {file_type}). "
                    f"Save the Excel summary to '{output_path}'."
                ),
            }
        ]

        for iteration in range(MAX_ITERATIONS):
            logger.info("Agent iteration %d", iteration + 1)

            response = self._client.messages.create(
                model=CLAUDE_MODEL,
                max_tokens=8192,
                system=self._system,
                tools=TOOL_SCHEMAS,
                messages=messages,
            )

            # Append Claude's response to the thread
            messages.append({"role": "assistant", "content": response.content})

            # ── Agent finished ─────────────────────────────────────────────
            if response.stop_reason == "end_turn":
                summary = " ".join(
                    b.text for b in response.content if hasattr(b, "text")
                ).strip()
                return {
                    "status":   "ok",
                    "filename": Path(output_path).name,
                    "stats":    self._stats,
                    "summary":  summary,
                }

            # ── Agent called tools ─────────────────────────────────────────
            if response.stop_reason == "tool_use":
                tool_results = []

                for block in response.content:
                    if block.type != "tool_use":
                        continue

                    logger.info("Tool call: %s  inputs: %s", block.name, block.input)
                    result = self._registry.execute(block.name, block.input)
                    logger.info("Tool result: %s", result)

                    # Capture stats when the Excel is generated
                    if block.name == "generate_excel_summary" and result.get("success"):
                        self._stats = {
                            "total_transactions": result["total_transactions"],
                            "credit_count":       result["credit_count"],
                            "debit_count":        result["debit_count"],
                            "credit_total":       result["credit_total"],
                            "debit_total":        result["debit_total"],
                            "net_balance":        result["net_balance"],
                        }

                    tool_results.append({
                        "type":        "tool_result",
                        "tool_use_id": block.id,
                        "content":     json.dumps(result),
                    })

                messages.append({"role": "user", "content": tool_results})
                continue

            # Unexpected stop reason
            logger.warning("Unexpected stop_reason: %s", response.stop_reason)
            break

        return {
            "status": "error",
            "detail": "Agent did not complete within the allowed iterations.",
        }
