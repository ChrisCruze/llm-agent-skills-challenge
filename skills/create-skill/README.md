# create-skill

Generates a `skill.py` scaffold for a new skill using an LLM call (OpenAI).

## What it does

Given a `skill_name` and a plain-English `description`, this skill asks an LLM
to produce a fully-structured Python class following the project's skill
conventions. The generated file is saved to `skills/{skill_name}/skill.py`.

## Usage

```python
from skills.create_skill.skill import CreateSkillSkill

creator = CreateSkillSkill()
result = creator.run(
    skill_name="normalize-address",
    description="Takes a raw address string and returns a standardized USPS-format address."
)
print(result)
# {'file_path': 'skills/normalize-address/skill.py', 'class_name': 'NormalizeAddressSkill', 'status': 'ok'}
```

## Output convention

The generated class will:
- Be named `{PascalCase(skill_name)}Skill`
- Have an `__init__(self, ...)` for configuration
- Have a `run(self, **kwargs) -> dict` method returning `{"result": ..., "status": "ok"|"error"}`

## Configuration

| Parameter | Default | Description |
|---|---|---|
| `model` | `gpt-4o-mini` | OpenAI model to use for code generation |
| `output_base` | `skills` | Base directory where skill folders are created |

## Requirements

- `OPENAI_API_KEY` environment variable must be set
- `openai>=1.0.0`, `python-dotenv`
