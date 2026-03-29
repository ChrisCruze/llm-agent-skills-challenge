# TEVE Context: Connecting LLM Agent Skills Challenge to TEVE

## What is TEVE?

The [Transaction Enrichment Validation Engine (TEVE)](https://github.com/ChrisCruze/transaction-enrichment-validation-engine)
is a Python framework for scoring the accuracy of enriched transaction data.
Given a raw bank transaction descriptor (e.g. `SQ *BLUE BOTTLE NYC`) and an
enriched record (merchant name, address, phone, logo URL), TEVE computes a
composite accuracy score by comparing each enriched field against ground truth
using direct Python functions.

### TEVE Composite Score Weights

| Field | Weight |
|---|---|
| Merchant Name | 40% |
| Address | 25% |
| Phone | 20% |
| Logo URL | 15% |

---

## How This Repo Extends TEVE

This repository reimplements TEVE's scoring dimensions through an LLM agent
orchestration layer. Instead of calling Python functions directly, each
scoring dimension is encapsulated in a specialized validator agent that can
apply more nuanced, multi-method scoring:

| TEVE dimension | Agent in this repo | Approach |
|---|---|---|
| Merchant name accuracy | `validator-agent-semantic` | Embedding cosine similarity |
| Merchant name accuracy | `validator-agent-fuzzy` | RapidFuzz Levenshtein + token sort |
| Merchant name accuracy | `validator-agent-knowledge-graph` | KB lookup + MCC code check |
| Merchant name accuracy | `validator-agent-research` | LLM inference from raw descriptor |
| Address accuracy | `validator-agent-consistency` | Area code ↔ state cross-check |
| Address format | `validator-agent-regex` | Compiled street address regex |
| Phone accuracy | `validator-agent-regex` | E.164/NANP pattern matching |
| Phone consistency | `validator-agent-consistency` | Area code ↔ address state |
| Logo URL validity | `validator-agent-regex` | URL format regex |
| Cross-field memory | `validator-agent-vectorize` | Local vector store + similarity lookup |

The `judge-agent` then applies TEVE's field weights (40/25/20/15) as the final
ensemble aggregation step, producing a composite score aligned with TEVE's
output.

---

## Why an Agent Layer?

TEVE's direct Python functions are deterministic and fast but limited:
- Name matching is hard-coded as string similarity (e.g. Jaro-Winkler).
- There is no mechanism to incorporate external knowledge (e.g. MCC codes, LLM
  inference) without modifying core functions.
- Scoring logic cannot be extended without changing the engine itself.

The agent layer addresses these limitations by:
1. **Modularity**: each validator is independently deployable and replaceable.
2. **Extensibility**: new validators (e.g. address geocoding, WHOIS lookup) can
   be added without touching existing code.
3. **LLM integration**: the research agent can leverage LLM reasoning as a
   fallback when heuristic methods disagree.
4. **Memory**: the vectorize agent enables accuracy improvement over time by
   learning from past validated transactions.

---

## Composite Scoring Alignment

The `judge-agent` uses the same TEVE weights:

```python
FIELD_WEIGHTS = {"name": 0.40, "address": 0.25, "phone": 0.20, "logo": 0.15}

final_score = (
    0.40 * name_score
    + 0.25 * address_score
    + 0.20 * phone_score
    + 0.15 * logo_score
)
```

The key difference: each field score in this framework is itself a weighted
ensemble over multiple validator agents, rather than a single function output.

---

## Future Directions

- **Real-time enrichment**: connect validator agents to live data sources
  (Google Places API, Clearbit, etc.) instead of local stubs.
- **Active learning loop**: use `validator-agent-vectorize`'s store to identify
  low-confidence transactions and route them to human review.
- **TEVE compatibility layer**: expose a TEVE-compatible Python API so this
  framework can be used as a drop-in replacement for TEVE's scoring functions.
- **Streaming orchestration**: use async generators to stream per-field scores
  back to callers as validators complete, rather than waiting for all validators.
- **Confidence-weighted ground truth**: when ground truth is available, feed
  actual accuracy back into the vector store to improve future predictions.
