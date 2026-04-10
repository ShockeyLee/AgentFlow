"""Pipeline step functions — each step calls one agent and updates state."""

import logging
import time
from pathlib import Path

from agents import ClaudeAgent, CodexAgent, GeminiAgent
from pipeline.state import PipelineState, StateManager

logger = logging.getLogger("agentflow")


def step_design(
    claude: ClaudeAgent,
    task: dict,
    state: PipelineState,
    sm: StateManager,
) -> str:
    """Claude generates the implementation spec."""
    logger.info("=" * 60)
    logger.info("STEP 1 — DESIGN  (Claude)")
    logger.info("=" * 60)

    t0 = time.time()
    spec = claude.design(task)
    state.step_durations["design"] = time.time() - t0

    sm.write_artifact("spec.md", spec, state)
    logger.info(f"Spec written ({len(spec)} chars)")
    return spec


def step_implement(
    codex: CodexAgent,
    task: dict,
    spec: str,
    state: PipelineState,
    sm: StateManager,
) -> str:
    """Codex generates the initial code from the spec."""
    logger.info("=" * 60)
    logger.info("STEP 2 — IMPLEMENT  (Codex)")
    logger.info("=" * 60)

    t0 = time.time()
    code = codex.implement(spec, task)
    state.step_durations["implement"] = time.time() - t0

    sm.write_artifact("code_v0.txt", code, state)
    _extract_and_save_files(code, sm.run_dir / "output")
    logger.info(f"Code written ({len(code)} chars)")
    return code


def step_review(
    gemini: GeminiAgent,
    code: str,
    spec: str,
    task: dict,
    iteration: int,
    state: PipelineState,
    sm: StateManager,
) -> tuple[str, bool]:
    """Gemini reviews the code. Returns (review_text, is_approved)."""
    logger.info("=" * 60)
    logger.info(f"STEP 3 — REVIEW  (Gemini, iteration {iteration})")
    logger.info("=" * 60)

    t0 = time.time()
    review, approved = gemini.review(code, spec, task, iteration)
    elapsed = time.time() - t0
    state.step_durations[f"review_{iteration}"] = elapsed

    verdict = "APPROVED" if approved else "REJECTED"
    sm.write_artifact(f"review_{iteration}.md", review, state)
    logger.info(f"Gemini verdict: {verdict} ({elapsed:.1f}s)")
    return review, approved


def step_fix(
    codex: CodexAgent,
    current_code: str,
    review: str,
    spec: str,
    iteration: int,
    state: PipelineState,
    sm: StateManager,
) -> str:
    """Codex fixes the code based on Gemini's rejection feedback."""
    logger.info("=" * 60)
    logger.info(f"STEP 4 — FIX  (Codex, iteration {iteration})")
    logger.info("=" * 60)

    t0 = time.time()
    fixed_code = codex.fix(current_code, review, spec, iteration)
    state.step_durations[f"fix_{iteration}"] = time.time() - t0

    sm.write_artifact(f"code_v{iteration}.txt", fixed_code, state)
    _extract_and_save_files(fixed_code, sm.run_dir / "output")
    logger.info(f"Fixed code written ({len(fixed_code)} chars)")
    return fixed_code


def step_report(
    gemini: GeminiAgent,
    final_code: str,
    task: dict,
    state: PipelineState,
    sm: StateManager,
) -> str:
    """Gemini produces a summary report of the final result."""
    logger.info("=" * 60)
    logger.info("STEP 5 — REPORT  (Gemini)")
    logger.info("=" * 60)

    t0 = time.time()
    report = gemini.report(final_code, task)
    state.step_durations["report"] = time.time() - t0

    sm.write_artifact("gemini_report.md", report, state)
    logger.info(f"Report written ({len(report)} chars)")
    return report


def step_analyze(
    claude: ClaudeAgent,
    task: dict,
    spec: str,
    final_code: str,
    final_review: str,
    iterations: int,
    state: PipelineState,
    sm: StateManager,
) -> str:
    """Claude produces the final analysis report."""
    logger.info("=" * 60)
    logger.info("STEP 6 — ANALYZE  (Claude)")
    logger.info("=" * 60)

    t0 = time.time()
    analysis = claude.analyze(task, spec, final_code, final_review, iterations)
    state.step_durations["analyze"] = time.time() - t0

    sm.write_artifact("final_analysis.md", analysis, state)
    logger.info(f"Analysis written ({len(analysis)} chars)")
    return analysis


# ── Utility ───────────────────────────────────────────────────────────────────

def _extract_and_save_files(code_block: str, output_dir: Path):
    """
    Parse the === FILE: <name> === ... === END FILE === format
    and write each file to output_dir.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    import re
    pattern = re.compile(
        r"=== FILE: (.+?) ===\n(.*?)\n=== END FILE ===",
        re.DOTALL
    )
    matches = pattern.findall(code_block)
    if not matches:
        # Fallback: save raw output as main file
        (output_dir / "output.txt").write_text(code_block, encoding="utf-8")
        logger.warning("No FILE blocks found in code output; saved raw to output.txt")
        return

    for filename, content in matches:
        filename = filename.strip()
        dest = output_dir / filename
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8")
        logger.info(f"  Extracted: {filename} ({len(content)} chars)")
