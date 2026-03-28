# LLM Agent Skills Challenge

**An orchestration framework for LLM-powered transaction enrichment validation**

---

## Challenge Overview

This repository extends the [Transaction Enrichment Validation Engine (TEVE)](https://github.com/ChrisCruze/transaction-enrichment-validation-engine) by wrapping its enrichment scoring logic in a modular LLM agent orchestration layer. Where TEVE provides direct Python functions for scoring merchant name, address, phone, and logo accuracy, this framework exposes those same scoring dimensions through a set of specialized agents—each with explicit, reusable skills.

The key idea: every enrichment field can be validated from multiple angles (semantic similarity, fuzzy matching, regex patterns, knowledge graph lookup, LLM-powered research, and vector-based memory). An orchestrator fans out to all validator agents in parallel, then a judge agent synthesizes their outputs into a final accuracy verdict.

---

## Architecture

```
                        ┌─────────────────────┐
                        │  OrchestratorAgent  │
                        │  (fan-out + report) │
                        └────────┬────────────┘
                                 │  asyncio fan-out
          ┌──────────────────────┼──────────────────────┐
          │                      │                      │
   ┌──────▼──────┐        ┌──────▼──────┐       ┌──────▼──────┐
   │  Validator  │  ...   │  Validator  │       │  Validator  │
   │   Semantic  │        │    Fuzzy    │       │  Vectorize  │
   └──────┬──────┘        └──────┬──────┘       └──────┬──────┘
          │                      │                      │
          └──────────────────────┼──────────────────────┘
                                 │  scores + reasoning
                        ┌────────▼────────────┐
                        │     JudgeAgent      │
                        │ (weighted ensemble) │
                        └────────┬────────────┘
                                 │
                        ┌────────▼────────────┐
                        │   Final Verdict     │
                        │ accuracy + confidence│
                        └─────────────────────┘

                    Skills Layer (code generation)
                    ┌──────────────┬──────────────┐
                    │ create-skill │ create-agent │
                    └──────────────┴──────────────┘
```

---

## Agent Catalog

| Agent | Path | Role |
|---|---|---|
| `orchestrator-agent` | `agents/orchestrator-agent/` | Fans out to all 7 validators, collects results, calls judge |
| `judge-agent` | `agents/judge-agent/` | Weighted ensemble scoring, conflict detection, final verdict |
| `validator-agent-semantic` | `agents/validator-agent-semantic/` | Cosine similarity on embeddings (OpenAI / sentence-transformers) |
| `validator-agent-knowledge-graph` | `agents/validator-agent-knowledge-graph/` | Merchant KB lookup + MCC code cross-reference |
| `validator-agent-fuzzy` | `agents/validator-agent-fuzzy/` | RapidFuzz Levenshtein + token sort ratio |
| `validator-agent-consistency` | `agents/validator-agent-consistency/` | Internal consistency checks (address ↔ phone region, category ↔ name) |
| `validator-agent-regex` | `agents/validator-agent-regex/` | Phone (E.164/NANP), address, URL, zip code pattern validation |
| `validator-agent-research` | `agents/validator-agent-research/` | LLM research fallback — infers merchant from raw descriptor |
| `validator-agent-vectorize` | `agents/validator-agent-vectorize/` | Local vector store for transaction memory + similarity lookup |

---

## Skills Catalog

| Skill | Path | Role |
|---|---|---|
| `create-skill` | `skills/create-skill/` | Generates a `skill.py` scaffold for a new skill using an LLM |
| `create-agent` | `skills/create-agent/` | Generates an `agent.py` scaffold for a new validator/judge/orchestrator |

---

## Repository Structure

```
llm-agent-skills-challenge/
├── README.md
├── requirements.txt
├── agents/
│   ├── orchestrator-agent/
│   │   ├── agent.py
│   │   └── README.md
│   ├── judge-agent/
│   │   ├── agent.py
│   │   └── README.md
│   ├── validator-agent-semantic/
│   │   └── agent.py
│   ├── validator-agent-knowledge-graph/
│   │   └── agent.py
│   ├── validator-agent-fuzzy/
│   │   └── agent.py
│   ├── validator-agent-consistency/
│   │   └── agent.py
│   ├── validator-agent-regex/
│   │   └── agent.py
│   ├── validator-agent-research/
│   │   └── agent.py
│   └── validator-agent-vectorize/
│       └── agent.py
├── skills/
│   ├── create-skill/
│   │   ├── skill.py
│   │   └── README.md
│   └── create-agent/
│       ├── skill.py
│       └── README.md
├── scripts/
│   └── run_evaluation.py
├── examples/
│   └── sample_transactions.json
└── research/
    └── TEVE_context.md
```

---

## Setup

**Requirements:** Python 3.11+

```bash
git clone https://github.com/ChrisCruze/llm-agent-skills-challenge.git
cd llm-agent-skills-challenge
pip install -r requirements.txt
```

Set your OpenAI API key:

```bash
export OPENAI_API_KEY=sk-...
# or create a .env file:
echo "OPENAI_API_KEY=sk-..." > .env
```

---

## Usage

Run the orchestrator against the sample transactions:

```bash
python scripts/run_evaluation.py
```

Or use the orchestrator programmatically:

```python
import asyncio
from agents.orchestrator_agent.agent import OrchestratorAgent

transactions = [
    {
        "raw_descriptor": "SQ *BLUE BOTTLE NYC",
        "enriched_name": "Blue Bottle Coffee",
        "enriched_address": "450 W 15th St, New York, NY 10011",
        "enriched_phone": "+12125551234",
        "enriched_logo_url": "https://example.com/bluebottle.png",
        "ground_truth_name": "Blue Bottle Coffee"
    }
]

agent = OrchestratorAgent()
report = asyncio.run(agent.run(transactions))
print(report)
```

---

## Scoring Dimensions

Aligned with TEVE's composite score weights:

| Field | Weight |
|---|---|
| Merchant Name | 40% |
| Address | 25% |
| Phone | 20% |
| Logo URL | 15% |
