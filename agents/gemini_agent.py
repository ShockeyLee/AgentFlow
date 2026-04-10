"""Gemini agent — code review, validation, and result reporting."""

from .base import BaseAgent


REVIEW_VERDICT_APPROVED = "APPROVED"
REVIEW_VERDICT_REJECTED = "REJECTED"


class GeminiAgent(BaseAgent):
    """
    Wraps the Gemini CLI.

    Responsibilities in the pipeline:
    1. REVIEW step  — check code against spec and acceptance criteria.
                      Must output APPROVED or REJECTED as the first line.
    2. REPORT step  — summarize experiment results for Claude's final analysis.
    """

    def review(self, code: str, spec: str, task: dict, iteration: int) -> tuple[str, bool]:
        """
        Review code against spec.
        Returns (full_review_text, is_approved).
        """
        prompt = f"""You are a strict code reviewer and QA engineer.

## Task Being Reviewed
{task['name']}: {task['description']}

## Acceptance Criteria (from the spec)
{self._extract_criteria(spec)}

## Code to Review (iteration {iteration})
{code[:8000]}{'...[truncated]' if len(code) > 8000 else ''}

## Your job
1. Test each acceptance criterion against the code (mentally trace through it)
2. Check for: syntax errors, missing features, broken logic, usability issues
3. Give a verdict

## Output format (STRICTLY follow this)
Line 1: APPROVED  (if ALL criteria pass)
    OR: REJECTED  (if ANY criterion fails)

Then write your review:

### Verdict: APPROVED / REJECTED

### Criteria Check
- [PASS/FAIL] Criterion 1: ...
- [PASS/FAIL] Criterion 2: ...

### Issues Found (if REJECTED)
1. <specific issue with file and line if possible>
2. ...

### Summary
<1-2 sentence summary>
"""
        output, success = self.run(prompt)

        # Parse verdict from first line
        first_line = output.strip().split("\n")[0].strip().upper()
        is_approved = first_line.startswith(REVIEW_VERDICT_APPROVED)

        return output, is_approved

    def report(self, code: str, task: dict) -> str:
        """Summarize what was built for Claude's final analysis."""
        prompt = f"""You are reporting on a completed software project.

## Task
{task['name']}: {task['description']}

## Final Code
{code[:6000]}{'...[truncated]' if len(code) > 6000 else ''}

## Your job
Write a concise experiment report covering:
1. **What was built** — specific features implemented
2. **Code quality observations** — structure, readability, best practices
3. **Potential issues** — anything that might break in real use
4. **Test scenarios** — 3-5 specific things a user should try

Output clean markdown.
"""
        output, _ = self.run(prompt)
        return output

    @staticmethod
    def _extract_criteria(spec: str) -> str:
        """Try to extract the acceptance criteria section from the spec."""
        lines = spec.split("\n")
        in_criteria = False
        criteria_lines = []

        for line in lines:
            if "acceptance criteria" in line.lower() or "验收" in line.lower():
                in_criteria = True
            elif in_criteria and line.startswith("#") and "acceptance" not in line.lower():
                break
            if in_criteria:
                criteria_lines.append(line)

        if criteria_lines:
            return "\n".join(criteria_lines)
        # Fallback: return the whole spec (truncated)
        return spec[:1500] + ("...[truncated]" if len(spec) > 1500 else "")
