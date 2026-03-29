"""
create-agent: Generates an agent.py scaffold for a new agent using an LLM call.
"""

import os
import textwrap
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

AGENT_TYPE_GUIDANCE = {
    "validator": textwrap.dedent("""\
        A validator agent inspects one or more fields of an enriched transaction
        and returns a score between 0.0 and 1.0 for each field, plus a brief
        reasoning string. It should implement:
          - validate(self, transaction: dict) -> dict
            Returns {"scores": {"field": float, ...}, "reasoning": str, "status": "ok"|"error"}
    """),
    "judge": textwrap.dedent("""\
        A judge agent receives outputs from multiple validator agents and
        synthesizes them into a final verdict. It should implement:
          - judge(self, validator_outputs: list[dict]) -> dict
            Returns {"final_score": float, "confidence": float,
                     "explanation": str, "conflicts": list[str], "status": "ok"|"error"}
    """),
    "orchestrator": textwrap.dedent("""\
        An orchestrator agent coordinates multiple sub-agents. It should implement:
          - run(self, transactions: list[dict]) -> dict
            Returns {"report": list[dict], "summary": dict, "status": "ok"|"error"}
        Use asyncio to fan out to sub-agents in parallel where possible.
    """),
}


class CreateAgentSkill:
    """
    Generates an agent.py scaffold and saves it to agents/{agent_name}/agent.py.
    """

    SYSTEM_PROMPT = textwrap.dedent("""\
        You are a senior Python engineer building agents for an LLM agent
        orchestration framework for transaction enrichment validation.
        When asked to scaffold a new agent, produce a clean, well-commented
        Python file containing:

        1. A module-level docstring.
        2. A single class whose name is the PascalCase version of the agent name
           followed by "Agent" (e.g. agent_name="semantic-validator" →
           class SemanticValidatorAgent).
        3. An __init__ method with sensible defaults.
        4. The interface methods described in the agent type guidance.
        5. Inline comments explaining the logic.
        6. A simple if __name__ == "__main__": demo block.

        Return ONLY the Python source code — no markdown fences, no explanation.
    """)

    def __init__(self, model: str = "gpt-4o-mini", output_base: str = "agents"):
        self.client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
        self.model = model
        self.output_base = Path(output_base)

    def _to_class_name(self, agent_name: str) -> str:
        return "".join(word.capitalize() for word in agent_name.replace("-", "_").split("_")) + "Agent"

    def run(self, agent_name: str, agent_type: str, description: str) -> dict:
        """
        Generate an agent.py scaffold and save it to agents/{agent_name}/agent.py.

        Args:
            agent_name:  kebab-case name for the new agent (e.g. "phone-validator")
            agent_type:  one of "validator", "judge", "orchestrator"
            description: plain-English description of what the agent should do

        Returns:
            dict with keys: file_path, class_name, agent_type, status
        """
        if agent_type not in AGENT_TYPE_GUIDANCE:
            return {
                "status": "error",
                "error": f"agent_type must be one of {list(AGENT_TYPE_GUIDANCE.keys())}",
            }

        class_name = self._to_class_name(agent_name)
        type_guidance = AGENT_TYPE_GUIDANCE[agent_type]

        user_prompt = (
            f"Scaffold an agent called '{agent_name}' of type '{agent_type}'.\n"
            f"Class name: {class_name}\n"
            f"Description: {description}\n\n"
            f"Agent type interface requirements:\n{type_guidance}"
        )

        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": self.SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.2,
        )

        code = response.choices[0].message.content.strip()

        # Strip markdown fences if the model included them despite instructions
        if code.startswith("```"):
            lines = code.splitlines()
            code = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])

        output_dir = self.output_base / agent_name
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / "agent.py"
        output_path.write_text(code, encoding="utf-8")

        return {
            "file_path": str(output_path),
            "class_name": class_name,
            "agent_type": agent_type,
            "status": "ok",
        }


if __name__ == "__main__":
    skill = CreateAgentSkill()
    result = skill.run(
        agent_name="sample-validator",
        agent_type="validator",
        description="A sample validator that always returns a score of 1.0.",
    )
    print(f"Created {result['class_name']} at {result['file_path']}")
