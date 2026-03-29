"""
create-skill: Generates a skill.py scaffold for a new skill using an LLM call.
"""

import os
import textwrap
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()


class CreateSkillSkill:
    """
    Generates a skill.py scaffold file for a new skill and saves it to
    skills/{skill_name}/skill.py.
    """

    SYSTEM_PROMPT = textwrap.dedent("""\
        You are a senior Python engineer building skills for an LLM agent
        orchestration framework. A "skill" is a self-contained Python class
        that performs one well-defined task. When asked to scaffold a new skill,
        produce a clean, well-commented Python file containing:

        1. A module-level docstring describing the skill.
        2. A single class whose name is the PascalCase version of the skill name
           followed by "Skill" (e.g. skill_name="enrich-merchant" →
           class EnrichMerchantSkill).
        3. An __init__ method that accepts any configuration the skill needs.
        4. A run(self, **kwargs) method that performs the skill's core logic and
           returns a dict with at least {"result": ..., "status": "ok"|"error"}.
        5. Inline comments explaining non-obvious logic.
        6. A simple if __name__ == "__main__": demo block.

        Return ONLY the Python source code — no markdown fences, no explanation.
    """)

    def __init__(self, model: str = "gpt-4o-mini", output_base: str = "skills"):
        self.client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
        self.model = model
        self.output_base = Path(output_base)

    def _to_class_name(self, skill_name: str) -> str:
        return "".join(word.capitalize() for word in skill_name.replace("-", "_").split("_")) + "Skill"

    def run(self, skill_name: str, description: str) -> dict:
        """
        Generate a skill.py scaffold and save it to skills/{skill_name}/skill.py.

        Args:
            skill_name: kebab-case name for the new skill (e.g. "enrich-merchant")
            description: plain-English description of what the skill should do

        Returns:
            dict with keys: file_path, class_name, status
        """
        class_name = self._to_class_name(skill_name)
        user_prompt = (
            f"Scaffold a skill called '{skill_name}'.\n"
            f"Class name: {class_name}\n"
            f"Description: {description}\n"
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

        output_dir = self.output_base / skill_name
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / "skill.py"
        output_path.write_text(code, encoding="utf-8")

        return {
            "file_path": str(output_path),
            "class_name": class_name,
            "status": "ok",
        }


if __name__ == "__main__":
    skill = CreateSkillSkill()
    result = skill.run(
        skill_name="sample-skill",
        description="A sample skill that echoes its input back as uppercase.",
    )
    print(f"Created {result['class_name']} at {result['file_path']}")
