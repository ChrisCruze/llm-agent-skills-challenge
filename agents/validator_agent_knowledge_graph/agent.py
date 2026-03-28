"""
validator-agent-knowledge-graph: Validates merchant name and category using a
local merchant knowledge graph (dict-based stub) with MCC code cross-reference.
"""

# Stub merchant knowledge graph:
# Maps normalized merchant name → {"mcc": str, "category": str, "aliases": [str]}
MERCHANT_KB: dict[str, dict] = {
    "blue bottle coffee": {"mcc": "5812", "category": "restaurant", "aliases": ["blue bottle", "blue bottle nyc"]},
    "starbucks": {"mcc": "5812", "category": "restaurant", "aliases": ["starbucks coffee", "sbux"]},
    "amazon": {"mcc": "5999", "category": "retail", "aliases": ["amazon.com", "amzn mktp"]},
    "uber": {"mcc": "4121", "category": "transportation", "aliases": ["uber trip", "uber *trip"]},
    "lyft": {"mcc": "4121", "category": "transportation", "aliases": ["lyft *ride", "lyft"]},
    "whole foods": {"mcc": "5411", "category": "grocery", "aliases": ["whole foods market", "wfm"]},
    "netflix": {"mcc": "7841", "category": "entertainment", "aliases": ["netflix.com"]},
    "spotify": {"mcc": "7929", "category": "entertainment", "aliases": ["spotify ab"]},
    "apple": {"mcc": "5732", "category": "electronics", "aliases": ["apple.com", "apple store"]},
    "cvs pharmacy": {"mcc": "5912", "category": "pharmacy", "aliases": ["cvs", "cvs/pharmacy"]},
}

# MCC category descriptions for cross-referencing
MCC_CATEGORIES: dict[str, str] = {
    "5812": "eating places and restaurants",
    "5999": "miscellaneous retail",
    "4121": "taxicabs and limousines",
    "5411": "grocery stores",
    "7841": "video tape rental stores",
    "7929": "bands, orchestras, actors",
    "5732": "electronics stores",
    "5912": "drug stores and pharmacies",
}


class KnowledgeGraphValidatorAgent:
    """
    Looks up the enriched merchant name in a local knowledge graph and checks
    whether the enriched category (if present) matches the MCC-derived category.
    """

    def __init__(self, kb: dict | None = None):
        self.kb = kb or MERCHANT_KB

    def _lookup(self, name: str) -> dict | None:
        normalized = name.lower().strip()
        # Direct match
        if normalized in self.kb:
            return self.kb[normalized]
        # Alias match
        for entry in self.kb.values():
            if normalized in [a.lower() for a in entry.get("aliases", [])]:
                return entry
        # Substring match (partial)
        for key, entry in self.kb.items():
            if key in normalized or normalized in key:
                return entry
        return None

    def validate(self, transaction: dict) -> dict:
        """
        Args:
            transaction: dict with enriched_name; optionally enriched_category

        Returns:
            {
                "scores": {"name": float, "address": float (optional)},
                "reasoning": str,
                "status": "ok" | "error"
            }
        """
        enriched_name = transaction.get("enriched_name", "")
        if not enriched_name:
            return {"scores": {}, "reasoning": "Missing enriched_name.", "status": "error"}

        entry = self._lookup(enriched_name)

        if entry is None:
            # Not in KB — give a neutral score (0.5) since absence isn't a failure
            return {
                "scores": {"name": 0.5},
                "reasoning": f"'{enriched_name}' not found in knowledge graph; neutral score assigned.",
                "status": "ok",
            }

        # Found in KB — high confidence in name
        name_score = 0.9

        # Cross-check category if provided
        enriched_category = transaction.get("enriched_category", "").lower()
        kb_category = entry.get("category", "").lower()
        mcc = entry.get("mcc", "")

        reasoning_parts = [
            f"'{enriched_name}' found in KB (MCC {mcc}: {MCC_CATEGORIES.get(mcc, 'unknown')})"
        ]

        if enriched_category and kb_category:
            if enriched_category == kb_category or enriched_category in kb_category:
                name_score = 1.0
                reasoning_parts.append(f"category '{enriched_category}' matches KB category '{kb_category}'")
            else:
                name_score = 0.6
                reasoning_parts.append(
                    f"category mismatch: enriched='{enriched_category}', KB='{kb_category}'"
                )

        return {
            "scores": {"name": round(name_score, 4)},
            "reasoning": "; ".join(reasoning_parts),
            "status": "ok",
        }


if __name__ == "__main__":
    agent = KnowledgeGraphValidatorAgent()
    result = agent.validate({"enriched_name": "Blue Bottle Coffee"})
    print(result)
