"""
judge-agent: Synthesizes outputs from multiple validator agents into a final
weighted accuracy verdict with conflict detection.
"""

from __future__ import annotations


# Default weights per validator type (keys are substrings of class names)
DEFAULT_WEIGHTS = {
    "Semantic": 0.20,
    "KnowledgeGraph": 0.15,
    "Fuzzy": 0.20,
    "Consistency": 0.15,
    "Regex": 0.10,
    "Research": 0.15,
    "Vectorize": 0.05,
}

# Fields scored by validators; each validator may return a subset
SCORED_FIELDS = ["name", "address", "phone", "logo"]

# TEVE composite weights
FIELD_WEIGHTS = {"name": 0.40, "address": 0.25, "phone": 0.20, "logo": 0.15}


class JudgeAgent:
    """
    Applies a configurable weighted ensemble over validator outputs and
    produces a final accuracy verdict.
    """

    def __init__(self, validator_weights: dict | None = None):
        """
        Args:
            validator_weights: optional override mapping validator name
                               substrings to weight floats (must sum to ~1.0
                               across validators that actually return results).
        """
        self.validator_weights = validator_weights or DEFAULT_WEIGHTS

    def _get_weight(self, validator_name: str) -> float:
        for key, w in self.validator_weights.items():
            if key.lower() in validator_name.lower():
                return w
        # Default equal weight for unknown validators
        return 1.0 / max(len(self.validator_weights), 1)

    def _detect_conflicts(self, validator_outputs: list[dict]) -> list[str]:
        """
        Flag fields where validators disagree by more than 0.3 in score.
        """
        conflicts = []
        field_scores: dict[str, list[tuple[str, float]]] = {f: [] for f in SCORED_FIELDS}

        for output in validator_outputs:
            scores = output.get("scores", {})
            vname = output.get("validator", "unknown")
            for field in SCORED_FIELDS:
                if field in scores:
                    field_scores[field].append((vname, scores[field]))

        for field, entries in field_scores.items():
            if len(entries) < 2:
                continue
            values = [v for _, v in entries]
            spread = max(values) - min(values)
            if spread > 0.3:
                high = max(entries, key=lambda x: x[1])
                low = min(entries, key=lambda x: x[1])
                conflicts.append(
                    f"{field}: {high[0]} scored {high[1]:.2f} vs "
                    f"{low[0]} scored {low[1]:.2f} (spread={spread:.2f})"
                )
        return conflicts

    def judge(self, validator_outputs: list[dict]) -> dict:
        """
        Produce a final verdict from multiple validator outputs.

        Args:
            validator_outputs: list of dicts, each from a validator's .validate()
                               method. Expected shape per item:
                               {
                                 "scores": {"name": float, "address": float, ...},
                                 "reasoning": str,
                                 "validator": str,
                                 "status": "ok"
                               }

        Returns:
            {
                "final_score": float,       # weighted composite, 0.0–1.0
                "confidence": float,        # 1 - normalised_std across validators
                "explanation": str,
                "conflicts": list[str],
                "field_scores": dict,       # per-field weighted averages
                "status": "ok" | "error"
            }
        """
        if not validator_outputs:
            return {
                "final_score": 0.0,
                "confidence": 0.0,
                "explanation": "No validator outputs received.",
                "conflicts": [],
                "field_scores": {},
                "status": "error",
            }

        # Accumulate weighted field scores
        weighted_field_totals: dict[str, float] = {f: 0.0 for f in SCORED_FIELDS}
        weight_sums: dict[str, float] = {f: 0.0 for f in SCORED_FIELDS}
        validator_composites: list[float] = []

        for output in validator_outputs:
            scores = output.get("scores", {})
            vname = output.get("validator", "")
            w = self._get_weight(vname)

            # Compute this validator's composite (field-weighted)
            composite_num = 0.0
            composite_den = 0.0
            for field, fw in FIELD_WEIGHTS.items():
                if field in scores:
                    score = float(scores[field])
                    weighted_field_totals[field] += w * score
                    weight_sums[field] += w
                    composite_num += fw * score
                    composite_den += fw

            if composite_den > 0:
                validator_composites.append(composite_num / composite_den)

        # Final per-field averages
        field_scores = {
            f: round(weighted_field_totals[f] / weight_sums[f], 4)
            if weight_sums[f] > 0 else None
            for f in SCORED_FIELDS
        }

        # Composite final score using TEVE field weights
        final_num = sum(
            FIELD_WEIGHTS[f] * field_scores[f]
            for f in SCORED_FIELDS
            if field_scores[f] is not None
        )
        final_den = sum(
            FIELD_WEIGHTS[f] for f in SCORED_FIELDS if field_scores[f] is not None
        )
        final_score = round(final_num / final_den, 4) if final_den > 0 else 0.0

        # Confidence: 1 - (std / mean) of validator composites, clamped to [0,1]
        if len(validator_composites) > 1:
            mean_c = sum(validator_composites) / len(validator_composites)
            variance = sum((x - mean_c) ** 2 for x in validator_composites) / len(validator_composites)
            std_c = variance ** 0.5
            confidence = round(max(0.0, 1.0 - (std_c / (mean_c + 1e-9))), 4)
        elif validator_composites:
            confidence = 1.0
        else:
            confidence = 0.0

        conflicts = self._detect_conflicts(validator_outputs)

        explanation_parts = [f"final_score={final_score:.4f}, confidence={confidence:.4f}"]
        if conflicts:
            explanation_parts.append(f"{len(conflicts)} conflict(s) detected")
        explanation = "; ".join(explanation_parts)

        return {
            "final_score": final_score,
            "confidence": confidence,
            "explanation": explanation,
            "conflicts": conflicts,
            "field_scores": field_scores,
            "status": "ok",
        }


if __name__ == "__main__":
    import json

    sample_outputs = [
        {
            "validator": "FuzzyValidatorAgent",
            "scores": {"name": 0.95, "address": 0.70},
            "reasoning": "High name similarity",
            "status": "ok",
        },
        {
            "validator": "SemanticValidatorAgent",
            "scores": {"name": 0.88},
            "reasoning": "Embedding cosine sim 0.88",
            "status": "ok",
        },
        {
            "validator": "RegexValidatorAgent",
            "scores": {"phone": 0.90, "logo": 1.0},
            "reasoning": "Phone and URL valid",
            "status": "ok",
        },
    ]

    judge = JudgeAgent()
    verdict = judge.judge(sample_outputs)
    print(json.dumps(verdict, indent=2))
