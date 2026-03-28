"""
validator-agent-semantic: Validates merchant name accuracy using embedding
cosine similarity (OpenAI text-embedding-3-small or sentence-transformers).
"""

import os
from dotenv import load_dotenv

load_dotenv()

try:
    import numpy as np
    _NUMPY_AVAILABLE = True
except ImportError:
    _NUMPY_AVAILABLE = False

try:
    from sentence_transformers import SentenceTransformer
    _ST_AVAILABLE = True
except ImportError:
    _ST_AVAILABLE = False


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    if _NUMPY_AVAILABLE:
        a_arr = np.array(a, dtype=float)
        b_arr = np.array(b, dtype=float)
        denom = (np.linalg.norm(a_arr) * np.linalg.norm(b_arr))
        if denom == 0:
            return 0.0
        return float(np.dot(a_arr, b_arr) / denom)
    # Pure-Python fallback
    dot = sum(x * y for x, y in zip(a, b))
    mag_a = sum(x ** 2 for x in a) ** 0.5
    mag_b = sum(x ** 2 for x in b) ** 0.5
    return dot / (mag_a * mag_b) if (mag_a * mag_b) > 0 else 0.0


class SemanticValidatorAgent:
    """
    Compares the enriched merchant name against the raw descriptor using
    embedding cosine similarity. Tries sentence-transformers first; falls back
    to OpenAI embeddings if not available.
    """

    def __init__(self, st_model: str = "all-MiniLM-L6-v2", openai_model: str = "text-embedding-3-small"):
        self.openai_model = openai_model
        self._st_encoder = None
        self._openai_client = None

        if _ST_AVAILABLE:
            self._st_encoder = SentenceTransformer(st_model)
        elif os.environ.get("OPENAI_API_KEY"):
            from openai import OpenAI
            self._openai_client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])

    def _embed(self, text: str) -> list[float]:
        if self._st_encoder is not None:
            return self._st_encoder.encode(text, convert_to_numpy=True).tolist()
        if self._openai_client is not None:
            response = self._openai_client.embeddings.create(
                model=self.openai_model, input=[text]
            )
            return response.data[0].embedding
        raise RuntimeError("No embedding backend available (install sentence-transformers or set OPENAI_API_KEY).")

    def validate(self, transaction: dict) -> dict:
        """
        Args:
            transaction: dict with at least raw_descriptor and enriched_name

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

        try:
            emb_raw = self._embed(raw)
            emb_enriched = self._embed(enriched)
            sim = _cosine_similarity(emb_raw, emb_enriched)
            # Cosine similarity can be slightly above 1.0 due to floating point; clamp it
            sim = round(max(0.0, min(1.0, sim)), 4)

            return {
                "scores": {"name": sim},
                "reasoning": f"Embedding cosine similarity between '{raw}' and '{enriched}': {sim:.4f}",
                "status": "ok",
            }
        except Exception as exc:
            return {"scores": {}, "reasoning": str(exc), "status": "error"}


if __name__ == "__main__":
    agent = SemanticValidatorAgent()
    result = agent.validate({
        "raw_descriptor": "SQ *BLUE BOTTLE NYC",
        "enriched_name": "Blue Bottle Coffee",
    })
    print(result)
