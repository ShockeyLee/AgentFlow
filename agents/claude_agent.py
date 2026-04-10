"""Claude Code agent — top-level design and final analysis."""

from .base import BaseAgent


class ClaudeAgent(BaseAgent):
    """
    Wraps the Claude Code CLI (`claude --print`).

    Responsibilities in the pipeline:
    1. DESIGN step  — given a task description, produce a detailed spec:
       feature list, acceptance criteria, file structure, tech choices.
    2. ANALYZE step — given final code + Gemini review, produce a
       structured analysis report and recommendations.
    """

    def design(self, task: dict) -> str:
        prompt = f"""You are the lead architect on a software project.

## Task
Name: {task['name']}
Description: {task['description']}

## Your job
Produce a detailed implementation specification that a coder can follow directly.
Include:
1. **Feature list** — numbered, concrete, testable features
2. **Acceptance criteria** — what Gemini will check to approve the result
3. **File structure** — which files to create and what each contains
4. **Tech stack** — specific choices (e.g., vanilla HTML/CSS/JS, no build tools)
5. **Key implementation notes** — gotchas, constraints, edge cases to handle

Output clean markdown. Be specific and actionable.
"""
        output, success = self.run(prompt)
        return output

    def analyze(self, task: dict, spec: str, code: str, review: str, iterations: int) -> str:
        prompt = f"""You are the lead architect reviewing a completed project.

## Original Task
{task['name']}: {task['description']}

## Implementation Spec (you wrote this)
{spec}

## Final Code Produced
{code[:4000]}{'...[truncated]' if len(code) > 4000 else ''}

## Final Review by Gemini
{review}

## Pipeline Stats
- Review iterations needed: {iterations}

## Your job
Write a final analysis report covering:
1. **Result quality** — does the output meet the original spec?
2. **What went well** — specific strengths
3. **What could be improved** — concrete suggestions
4. **Next steps** — if this were a real project, what would you do next?
5. **Pipeline efficiency** — was the agent collaboration effective?

Output clean markdown.
"""
        output, success = self.run(prompt)
        return output
