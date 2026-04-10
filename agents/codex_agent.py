"""Codex agent — code framework implementation and iterative fixing."""

from .base import BaseAgent


class CodexAgent(BaseAgent):
    """
    Wraps the Codex CLI.

    Responsibilities in the pipeline:
    1. IMPLEMENT step — given Claude's spec, produce complete, runnable code.
    2. FIX step       — given Gemini's rejection + specific issues, fix the code.
    """

    def implement(self, spec: str, task: dict) -> str:
        prompt = f"""You are an expert software developer.

## Task
{task['name']}: {task['description']}

## Implementation Specification
{spec}

## Your job
Write the complete, runnable implementation.

Rules:
- Output ONLY the code files, no explanations before or after
- Use this exact format for each file:

=== FILE: <filename> ===
<file contents>
=== END FILE ===

- Make the code complete and self-contained (no missing pieces)
- The result must work by opening the main file in a browser (no build step)
- Follow every constraint in the spec exactly
"""
        output, success = self.run(prompt)
        return output

    def fix(self, current_code: str, review_feedback: str, spec: str, iteration: int) -> str:
        prompt = f"""You are an expert software developer fixing code based on review feedback.

## Review Feedback (issues to fix)
{review_feedback}

## Original Specification (must still be followed)
{spec[:2000]}{'...[truncated]' if len(spec) > 2000 else ''}

## Current Code
{current_code[:6000]}{'...[truncated]' if len(current_code) > 6000 else ''}

## Your job (iteration {iteration})
Fix ALL issues mentioned in the review feedback.
Output the complete corrected code using the same format:

=== FILE: <filename> ===
<file contents>
=== END FILE ===

Output ALL files, not just the changed ones. Make the code complete and runnable.
"""
        output, success = self.run(prompt)
        return output
