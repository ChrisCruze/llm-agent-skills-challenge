"""
validator-agent-vectorize: Saves transaction embeddings to a local JSON vector
store and checks whether similar past transactions had high or low accuracy.
"""

import os
import json
import hashlib
from pathlib import Path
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
        denom = np.linalg.norm(a_arr) * np.linalg.norm(b_arr)
        return float(np.dot(a_arr, b_arr) / denom) if denom > 0 else 0.0
    dot = sum(x * y for x, y in zip(a, b))
    mag_a = sum(x ** 2 for x in a) ** 0.5
    mag_b = sum(x ** 2 for x in b) ** 0.5
    return dot / (mag_a * mag_b) if (mag_a * mag_b) > 0 else 0.0


DEFAULT_STORE_PATH = Path("data/vector_store.json")
SIMILARITY_THRESHOLD = 0.85


class VectorizeValidatorAgent:
    """
    Maintains a local JSON vector store of (embedding, accuracy_score) pairs.

    On each validation:
    1. Embeds the raw descriptor.
    2. Looks up the top-k most similar past transactions.
    3. Returns a score based on the weighted average accuracy of similar past entries.
    4. Saves the current embedding to the store for future use.

    If no similar past entries exist, returns a neutral score of 0.5.
    """

    def __init__(
        self,
        store_path: str | Path = DEFAULT_STORE_PATH,
        st_model: str = "all-MiniLM-L6-v2",
        top_k: int = 5,
    ):
        self.store_path = Path(store_path)
        self.top_k = top_k
        self._store: list[dict] = []
        self._encoder = None

        # Load existing store
        self._load_store()

        # Set up encoder
        if _ST_AVAILABLE:
            self._encoder = SentenceTransformer(st_model)
        elif os.environ.get("OPENAI_API_KEY"):
            from openai import OpenAI
            self._openai_client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
            self._encoder = None  # Will use OpenAI fallback

    def _load_store(self):
        if self.store_path.exists():
            try:
                self._store = json.loads(self.store_path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, IOError):
                self._store = []
        else:
            self._store = []

    def _save_store(self):
        self.store_path.parent.mkdir(parents=True, exist_ok=True)
        self.store_path.write_text(
            json.dumps(self._store, indent=2), encoding="utf-8"
        )

    def _embed(self, text: str) -> list[float] | None:
        if self._encoder is not None:
            return self._encoder.encode(text, convert_to_numpy=True).tolist()
        if hasattr(self, "_openai_client"):
            response = self._openai_client.embeddings.create(
                model="text-embedding-3-small", input=[text]
            )
            return response.data[0].embedding
        return None

    def _tx_key(self, transaction: dict) -> str:
        """Stable hash for deduplication."""
        raw = f"{transaction.get('raw_descriptor','')}|{transaction.get('enriched_name','')}"
        return hashlib.sha256(raw.encode()).hexdigest()[:16]

    def validate(self, transaction: dict) -> dict:
        """
        Args:
            transaction: dict with raw_descriptor and enriched_name;
                         optionally 'accuracy_score' (float 0-1) to store feedback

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
            embedding = self._embed(f"{raw} {enriched}".strip())
        except Exception as exc:
            return {"scores": {}, "reasoning": f"Embedding error: {exc}", "status": "error"}

        if embedding is None:
            # No embedding backend — return neutral score
            return {
                "scores": {"name": 0.5},
                "reasoning": "No embedding backend; returning neutral score.",
                "status": "ok",
            }

        # --- Find similar past transactions ---
        similarities: list[tuple[float, dict]] = []
        for entry in self._store:
            stored_emb = entry.get("embedding")
            if stored_emb and len(stored_emb) == len(embedding):
                sim = _cosine_similarity(embedding, stored_emb)
                if sim >= SIMILARITY_THRESHOLD:
                    similarities.append((sim, entry))

        similarities.sort(key=lambda x: x[0], reverse=True)
        top = similarities[: self.top_k]

        if top:
            # Weighted average accuracy of similar past transactions
            total_w = sum(sim for sim, _ in top)
            weighted_acc = sum(sim * e.get("accuracy_score", 0.5) for sim, e in top) / total_w
            name_score = round(max(0.0, min(1.0, weighted_acc)), 4)
            reasoning = (
                f"Found {len(top)} similar past transaction(s) (sim ≥ {SIMILARITY_THRESHOLD}); "
                f"weighted avg accuracy = {name_score:.4f}"
            )
        else:
            name_score = 0.5
            reasoning = f"No similar past transactions found (threshold={SIMILARITY_THRESHOLD}); neutral score."

        # --- Persist current transaction to store ---
        accuracy_score = transaction.get("accuracy_score", None)
        self._store.append({
            "key": self._tx_key(transaction),
            "raw_descriptor": raw,
            "enriched_name": enriched,
            "embedding": embedding,
            "accuracy_score": accuracy_score if accuracy_score is not None else name_score,
        })
        self._save_store()

        return {
            "scores": {"name": name_score},
            "reasoning": reasoning,
            "status": "ok",
        }


if __name__ == "__main__":
    agent = VectorizeValidatorAgent(store_path="data/test_vector_store.json")
    result = agent.validate({
        "raw_descriptor": "SQ *BLUE BOTTLE NYC",
        "enriched_name": "Blue Bottle Coffee",
    })
    print(result)
