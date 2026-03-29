# create-agent

Generates an `agent.py` scaffold for a new agent using an LLM call (OpenAI).

## What it does

Given an `agent_name`, `agent_type`, and a plain-English `description`, this
skill asks an LLM to produce a fully-structured Python class following the
project's agent conventions. The generated file is saved to
`agents/{agent_name}/agent.py`.

## Agent types

| Type | Interface method | Returns |
|---|---|---|
| `validator` | `validate(self, transaction: dict)` | scores per field + reasoning |
| `judge` | `judge(self, validator_outputs: list[dict])` | final score + confidence + conflicts |
| `orchestrator` | `run(self, transactions: list[dict])` | full report + summary |

## Usage

```python
from skills.create_agent.skill import CreateAgentSkill

creator = CreateAgentSkill()
result = creator.run(
    agent_name="zip-validator",
    agent_type="validator",
    description="Validates that the enriched zip code is consistent with the enriched city and state."
)
print(result)
# {'file_path': 'agents/zip-validator/agent.py', 'class_name': 'ZipValidatorAgent',
#  'agent_type': 'validator', 'status': 'ok'}
```

## Configuration

| Parameter | Default | Description |
|---|---|---|
| `model` | `gpt-4o-mini` | OpenAI model to use for code generation |
| `output_base` | `agents` | Base directory where agent folders are created |

## Requirements

- `OPENAI_API_KEY` environment variable must be set
- `openai>=1.0.0`, `python-dotenv`
