"""
run_evaluation.py: Loads sample transactions, runs the OrchestratorAgent,
and prints a formatted accuracy report table.
"""

import asyncio
import json
import sys
import os
from pathlib import Path

# Ensure repo root is on the path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agents.orchestrator_agent.agent import OrchestratorAgent


def _bar(score: float, width: int = 20) -> str:
    """Simple ASCII progress bar."""
    filled = round(score * width)
    return "[" + "#" * filled + "-" * (width - filled) + "]"


def print_report(result: dict):
    report = result.get("report", [])
    summary = result.get("summary", {})

    print("\n" + "=" * 72)
    print("  LLM Agent Skills Challenge — Evaluation Report")
    print("=" * 72)

    for i, entry in enumerate(report, 1):
        tx = entry.get("transaction", {})
        verdict = entry.get("verdict", {})
        field_scores = verdict.get("field_scores", {})
        conflicts = verdict.get("conflicts", [])
        final = verdict.get("final_score", 0.0)
        confidence = verdict.get("confidence", 0.0)

        print(f"\n  Transaction {i}: {tx.get('raw_descriptor', 'N/A')}")
        print(f"  Enriched name   : {tx.get('enriched_name', 'N/A')}")
        print(f"  Ground truth    : {tx.get('ground_truth_name', 'N/A')}")
        print(f"  {'─' * 60}")

        for field, score in (field_scores or {}).items():
            if score is not None:
                bar = _bar(score)
                print(f"  {field:<10} {bar}  {score:.4f}")

        print(f"  {'─' * 60}")
        print(f"  Final score : {_bar(final)}  {final:.4f}")
        print(f"  Confidence  : {_bar(confidence)}  {confidence:.4f}")

        if conflicts:
            print(f"  Conflicts   : {len(conflicts)}")
            for c in conflicts:
                print(f"    • {c}")

        errors = entry.get("errors", [])
        if errors:
            print(f"  Validator errors: {len(errors)}")

    print("\n" + "=" * 72)
    print("  SUMMARY")
    print(f"  Transactions   : {summary.get('total', 0)}")
    print(f"  Avg final score: {summary.get('avg_final_score', 0.0):.4f}")
    print(f"  Avg confidence : {summary.get('avg_confidence', 0.0):.4f}")
    print("=" * 72 + "\n")


def main():
    transactions_path = Path(__file__).resolve().parents[1] / "examples" / "sample_transactions.json"

    if not transactions_path.exists():
        print(f"Error: sample transactions file not found at {transactions_path}", file=sys.stderr)
        sys.exit(1)

    transactions = json.loads(transactions_path.read_text(encoding="utf-8"))
    print(f"Loaded {len(transactions)} sample transaction(s) from {transactions_path.name}")

    agent = OrchestratorAgent()
    print("Running orchestrator (this may take a moment)...\n")
    result = asyncio.run(agent.run(transactions))
    print_report(result)


if __name__ == "__main__":
    main()
