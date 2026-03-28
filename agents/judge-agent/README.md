# judge-agent

Synthesizes outputs from multiple validator agents into a final weighted
accuracy verdict. Detects conflicts between validators and computes a
confidence score based on inter-validator agreement.

## Interface

```python
from agents.judge_agent.agent import JudgeAgent

judge = JudgeAgent()
verdict = judge.judge(validator_outputs)
```

### Input

A list of validator output dicts:

```json
[
  {
    "validator": "FuzzyValidatorAgent",
    "scores": {"name": 0.95, "address": 0.70},
    "reasoning": "High Levenshtein similarity",
    "status": "ok"
  },
  ...
]
```

### Output

```json
{
  "final_score": 0.87,
  "confidence": 0.92,
  "explanation": "final_score=0.8700, confidence=0.9200",
  "conflicts": [],
  "field_scores": {
    "name": 0.91,
    "address": 0.70,
    "phone": 0.90,
    "logo": 1.0
  },
  "status": "ok"
}
```

## Scoring

1. Each validator is assigned a weight from `DEFAULT_WEIGHTS` (matched by class name substring).
2. Per-field scores are computed as weighted averages across all validators that scored that field.
3. The composite `final_score` uses TEVE's field weights: name 40%, address 25%, phone 20%, logo 15%.
4. `confidence` = `1 - (std / mean)` of per-validator composite scores, clamped to [0, 1].

## Conflict detection

A conflict is flagged when two validators score the same field more than 0.3 apart.

## Configuration

Pass a custom `validator_weights` dict to override the default ensemble weights:

```python
judge = JudgeAgent(validator_weights={"Semantic": 0.5, "Fuzzy": 0.5})
```
