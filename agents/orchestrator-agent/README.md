# orchestrator-agent

Fans out to all 7 validator agents in parallel using `asyncio`, collects their
scores and reasoning, then calls the judge agent for a final weighted verdict.

## Interface

```python
agent = OrchestratorAgent()
report = asyncio.run(agent.run(transactions))
```

### Input

A list of transaction dicts:

```json
{
  "raw_descriptor": "SQ *BLUE BOTTLE NYC",
  "enriched_name": "Blue Bottle Coffee",
  "enriched_address": "450 W 15th St, New York, NY 10011",
  "enriched_phone": "+12125551234",
  "enriched_logo_url": "https://example.com/bluebottle.png",
  "ground_truth_name": "Blue Bottle Coffee"
}
```

### Output

```json
{
  "report": [
    {
      "transaction": {...},
      "validator_outputs": [...],
      "verdict": {
        "final_score": 0.87,
        "confidence": 0.91,
        "explanation": "...",
        "conflicts": []
      }
    }
  ],
  "summary": {
    "total": 5,
    "avg_final_score": 0.84,
    "avg_confidence": 0.88
  },
  "status": "ok"
}
```

## Architecture

Each validator runs in a thread pool via `asyncio.get_event_loop().run_in_executor`
so synchronous validator code doesn't block the event loop.
