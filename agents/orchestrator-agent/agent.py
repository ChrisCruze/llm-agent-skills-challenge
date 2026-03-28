"""
orchestrator-agent: Fans out to all 7 validator agents in parallel, then
passes their outputs to the judge agent for a final accuracy verdict.
"""

import asyncio
import sys
import os
from pathlib import Path

# Allow running from repo root
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from agents.validator_agent_semantic.agent import SemanticValidatorAgent
from agents.validator_agent_knowledge_graph.agent import KnowledgeGraphValidatorAgent
from agents.validator_agent_fuzzy.agent import FuzzyValidatorAgent
from agents.validator_agent_consistency.agent import ConsistencyValidatorAgent
from agents.validator_agent_regex.agent import RegexValidatorAgent
from agents.validator_agent_research.agent import ResearchValidatorAgent
from agents.validator_agent_vectorize.agent import VectorizeValidatorAgent
from agents.judge_agent.agent import JudgeAgent


class OrchestratorAgent:
    """
    Coordinates all validator agents and the judge agent to produce a
    per-transaction accuracy report.

    Scoring weights (aligned with TEVE composite score):
        name    40%
        address 25%
        phone   20%
        logo    15%
    """

    def __init__(self):
        # Instantiate all validators once; they are stateless per call
        self.validators = [
            SemanticValidatorAgent(),
            KnowledgeGraphValidatorAgent(),
            FuzzyValidatorAgent(),
            ConsistencyValidatorAgent(),
            RegexValidatorAgent(),
            ResearchValidatorAgent(),
            VectorizeValidatorAgent(),
        ]
        self.judge = JudgeAgent()

    async def _run_validator(self, validator, transaction: dict) -> dict:
        """Run a single validator in the thread pool to avoid blocking the event loop."""
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(None, validator.validate, transaction)
        result["validator"] = type(validator).__name__
        return result

    async def _process_transaction(self, transaction: dict) -> dict:
        """Fan out to all validators concurrently, then judge."""
        tasks = [self._run_validator(v, transaction) for v in self.validators]
        validator_outputs = await asyncio.gather(*tasks, return_exceptions=False)

        # Filter out any error responses before judging
        valid_outputs = [o for o in validator_outputs if o.get("status") == "ok"]
        error_outputs = [o for o in validator_outputs if o.get("status") != "ok"]

        verdict = self.judge.judge(valid_outputs)

        return {
            "transaction": transaction,
            "validator_outputs": list(validator_outputs),
            "errors": error_outputs,
            "verdict": verdict,
        }

    async def run(self, transactions: list) -> dict:
        """
        Process a list of transactions through the full pipeline.

        Args:
            transactions: list of dicts, each with keys:
                raw_descriptor, enriched_name, enriched_address,
                enriched_phone, enriched_logo_url, ground_truth_name (optional)

        Returns:
            {
                "report": [per-transaction result dicts],
                "summary": {
                    "total": int,
                    "avg_final_score": float,
                    "avg_confidence": float,
                },
                "status": "ok"
            }
        """
        tasks = [self._process_transaction(tx) for tx in transactions]
        report = await asyncio.gather(*tasks)

        scores = [r["verdict"].get("final_score", 0.0) for r in report]
        confidences = [r["verdict"].get("confidence", 0.0) for r in report]
        n = len(report)

        summary = {
            "total": n,
            "avg_final_score": round(sum(scores) / n, 4) if n else 0.0,
            "avg_confidence": round(sum(confidences) / n, 4) if n else 0.0,
        }

        return {"report": list(report), "summary": summary, "status": "ok"}


if __name__ == "__main__":
    sample = [
        {
            "raw_descriptor": "SQ *BLUE BOTTLE NYC",
            "enriched_name": "Blue Bottle Coffee",
            "enriched_address": "450 W 15th St, New York, NY 10011",
            "enriched_phone": "+12125551234",
            "enriched_logo_url": "https://example.com/bluebottle.png",
            "ground_truth_name": "Blue Bottle Coffee",
        }
    ]
    agent = OrchestratorAgent()
    result = asyncio.run(agent.run(sample))
    import json
    print(json.dumps(result, indent=2, default=str))
