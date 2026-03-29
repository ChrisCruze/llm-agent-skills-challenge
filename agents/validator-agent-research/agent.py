"""
validator-agent-research: LLM research fallback that infers the most likely
merchant from a raw descriptor and compares against enriched data.
"""

import os
import json
from dotenv import load_dotenv

load_dotenv()

try:
    from openai import OpenAI
    _OPENAI_AVAILABLE = True
except ImportError:
    _OPENAI_AVAILABLE = False

try:
    from rapidfuzz import fuzz
    _RAPIDFUZZ_AVAILABLE = True
except ImportError:
    _RAPIDFUZZ_AVAILABLE = False


def _fuzzy_sim(a: str, b: str) -> float:
    if _RAPIDFUZZ_AVAILABLE:
        return fuzz.token_sort_ratio(a.lower(), b.lower()) / 100.0
    # Simple character overlap fallback
    a, b = set(a.lower()), set(b.lower())
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


RESEARCH_SYSTEM_PROMPT = """\
You are a financial data expert. Given a raw bank transaction descriptor,
identify the most likely merchant. Respond ONLY with a JSON object with these keys:
  "inferred_name": string — your best guess at the merchant name
  "inferred_category": string — e.g. "restaurant", "retail", "transportation"
  "confidence": float between 0.0 and 1.0
  "reasoning": string — brief explanation

Do NOT include markdown fences. Return raw JSON only.
"""


class ResearchValidatorAgent:
    """
    Uses an LLM to infer the merchant from the raw descriptor, then compares
    the inference against the enriched name using fuzzy matching.
    """

    def __init__(self, model: str = "gpt-4o-mini"):
        self.model = model
        self._client = None
        if _OPENAI_AVAILABLE and os.environ.get("OPENAI_API_KEY"):
            self._client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])

    def _research(self, raw_descriptor: str) -> dict:
        if self._client is None:
            # Fallback: return a neutral stub so the pipeline doesn't break
            return {
                "inferred_name": raw_descriptor,
                "inferred_category": "unknown",
                "confidence": 0.5,
                "reasoning": "OpenAI not available; using raw descriptor as-is.",
            }

        response = self._client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": RESEARCH_SYSTEM_PROMPT},
                {"role": "user", "content": f"Raw descriptor: {raw_descriptor}"},
            ],
            temperature=0.1,
        )
        content = response.choices[0].message.content.strip()

        # Strip markdown fences if present
        if content.startswith("```"):
            lines = content.splitlines()
            content = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])

        return json.loads(content)

    def validate(self, transaction: dict) -> dict:
        """
        Args:
            transaction: dict with raw_descriptor and enriched_name

        Returns:
            {
                "scores": {"name": float},
                "reasoning": str,
                "status": "ok" | "error"
            }
        """
        raw = transaction.get("raw_descriptor", "")
        enriched = transaction.get("enriched_name", "")

        if not raw:
            return {"scores": {}, "reasoning": "Missing raw_descriptor.", "status": "error"}

        try:
            research = self._research(raw)
            inferred = research.get("inferred_name", "")
            llm_confidence = float(research.get("confidence", 0.5))
            llm_reasoning = research.get("reasoning", "")

            if enriched and inferred:
                # Compare LLM's inference against the enriched name
                sim = _fuzzy_sim(inferred, enriched)
                # Blend similarity with LLM confidence
                name_score = round((sim * 0.7) + (llm_confidence * 0.3), 4)
                reasoning = (
                    f"LLM inferred '{inferred}' (confidence={llm_confidence:.2f}); "
                    f"similarity to enriched '{enriched}' = {sim:.4f}; "
                    f"blended score = {name_score:.4f}. LLM reasoning: {llm_reasoning}"
                )
            elif inferred:
                name_score = round(llm_confidence * 0.6, 4)  # Penalize for missing enriched name
                reasoning = f"LLM inferred '{inferred}'; no enriched name to compare. LLM reasoning: {llm_reasoning}"
            else:
                name_score = 0.0
                reasoning = "LLM returned no inference."

            return {
                "scores": {"name": name_score},
                "reasoning": reasoning,
                "status": "ok",
            }
        except Exception as exc:
            return {"scores": {}, "reasoning": f"Research error: {exc}", "status": "error"}


if __name__ == "__main__":
    agent = ResearchValidatorAgent()
    result = agent.validate({
        "raw_descriptor": "SQ *BLUE BOTTLE NYC",
        "enriched_name": "Blue Bottle Coffee",
    })
    print(result)
