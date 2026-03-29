"""
validator-agent-fuzzy: Validates merchant name using RapidFuzz Levenshtein
distance and token sort ratio, with a configurable match threshold.
"""

try:
    from rapidfuzz import fuzz, utils as rfutils
    _RAPIDFUZZ_AVAILABLE = True
except ImportError:
    _RAPIDFUZZ_AVAILABLE = False


def _simple_ratio(a: str, b: str) -> float:
    """Pure-Python fallback: character overlap ratio."""
    a, b = a.lower(), b.lower()
    if not a or not b:
        return 0.0
    matches = sum(1 for c in a if c in b)
    return matches / max(len(a), len(b))


class FuzzyValidatorAgent:
    """
    Scores name matching using RapidFuzz (preferred) or a simple fallback.

    Two metrics are computed and averaged:
    - WRatio   : weighted ratio combining multiple fuzzy algorithms
    - token_sort_ratio: handles word-order differences (e.g. "BOTTLE BLUE" vs "Blue Bottle")
    """

    def __init__(self, threshold: float = 0.60):
        """
        Args:
            threshold: scores below this value are treated as low-confidence (still
                       returned accurately; the threshold is informational).
        """
        self.threshold = threshold

    def _score(self, raw: str, enriched: str) -> tuple[float, str]:
        if not _RAPIDFUZZ_AVAILABLE:
            ratio = _simple_ratio(raw, enriched)
            return ratio, f"simple_ratio={ratio:.4f} (rapidfuzz not installed)"

        # Normalize: lowercase + strip punctuation
        raw_n = rfutils.default_process(raw)
        enriched_n = rfutils.default_process(enriched)

        w_ratio = fuzz.WRatio(raw_n, enriched_n) / 100.0
        token_sort = fuzz.token_sort_ratio(raw_n, enriched_n) / 100.0
        combined = round((w_ratio + token_sort) / 2, 4)

        reasoning = (
            f"WRatio={w_ratio:.4f}, token_sort_ratio={token_sort:.4f}, "
            f"combined={combined:.4f} (threshold={self.threshold})"
        )
        return combined, reasoning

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

        if not raw or not enriched:
            return {"scores": {}, "reasoning": "Missing raw_descriptor or enriched_name.", "status": "error"}

        score, reasoning = self._score(raw, enriched)
        return {
            "scores": {"name": score},
            "reasoning": reasoning,
            "status": "ok",
        }


if __name__ == "__main__":
    agent = FuzzyValidatorAgent()
    result = agent.validate({
        "raw_descriptor": "SQ *BLUE BOTTLE NYC",
        "enriched_name": "Blue Bottle Coffee",
    })
    print(result)
