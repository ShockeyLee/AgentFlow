"""
AgentFlow Orchestrator
======================
Coordinates Claude Code, Codex, and Gemini CLI in a review-loop pipeline.

Pipeline:
  [Claude] DESIGN spec
      ↓
  [Codex] IMPLEMENT code
      ↓
  [Gemini] REVIEW ──REJECTED──→ [Codex] FIX ──→ back to REVIEW
      │ APPROVED (or max iterations reached)
      ↓
  [Gemini] REPORT results
      ↓
  [Claude] ANALYZE final output
"""

import logging
import sys
import time
import uuid
import yaml
from pathlib import Path
from datetime import datetime

from agents import ClaudeAgent, CodexAgent, GeminiAgent
from pipeline.state import PipelineState, StateManager
from pipeline.steps import (
    step_design, step_implement, step_review,
    step_fix, step_report, step_analyze,
)


def setup_logging(logs_dir: Path, run_id: str) -> Path:
    logs_dir.mkdir(parents=True, exist_ok=True)
    log_file = logs_dir / f"run_{run_id}.log"

    fmt = "%(asctime)s  %(levelname)-7s  %(message)s"
    logging.basicConfig(
        level=logging.INFO,
        format=fmt,
        handlers=[
            logging.FileHandler(log_file, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )
    return log_file


def load_config(config_path: str = "config.yaml") -> dict:
    with open(config_path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_task(task_path: str) -> dict:
    with open(task_path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def build_agents(config: dict, shared_dir: Path):
    agent_cfgs = config["agents"]
    claude = ClaudeAgent("claude", agent_cfgs["claude"], shared_dir)
    codex  = CodexAgent("codex",   agent_cfgs["codex"],  shared_dir)
    gemini = GeminiAgent("gemini", agent_cfgs["gemini"], shared_dir)
    return claude, codex, gemini


def run_pipeline(task_path: str, config_path: str = "config.yaml") -> Path:
    """
    Main entry point. Returns the run directory path.
    """
    config = load_config(config_path)
    task   = load_task(task_path)

    # ── Setup ─────────────────────────────────────────────────────────────
    run_id    = datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + str(uuid.uuid4())[:6]
    base_dir  = Path(__file__).parent
    shared_dir = base_dir / config["pipeline"]["shared_dir"]
    logs_dir   = base_dir / config["pipeline"]["logs_dir"]
    run_dir    = shared_dir / run_id

    run_dir.mkdir(parents=True, exist_ok=True)
    log_file = setup_logging(logs_dir, run_id)
    logger   = logging.getLogger("agentflow")

    logger.info("=" * 70)
    logger.info(f"AgentFlow Pipeline Start")
    logger.info(f"Task    : {task['name']}")
    logger.info(f"Run ID  : {run_id}")
    logger.info(f"Run dir : {run_dir}")
    logger.info(f"Log     : {log_file}")
    logger.info("=" * 70)

    # ── Init agents and state ──────────────────────────────────────────────
    claude, codex, gemini = build_agents(config, shared_dir)
    state = PipelineState(task_name=task["name"], run_id=run_id)
    sm    = StateManager(run_dir)
    sm.save(state)

    max_iter = config["pipeline"]["max_review_iterations"]
    t_start  = time.time()

    try:
        # ── Step 1: Design ─────────────────────────────────────────────────
        state.step = "design"
        sm.save(state)
        spec = step_design(claude, task, state, sm)

        # ── Step 2: Implement ──────────────────────────────────────────────
        state.step = "implement"
        sm.save(state)
        code = step_implement(codex, task, spec, state, sm)

        # ── Step 3-4: Review / Fix loop ────────────────────────────────────
        final_review = ""
        for iteration in range(1, max_iter + 1):
            state.step = "review"
            state.review_iteration = iteration
            sm.save(state)

            review, approved = step_review(gemini, code, spec, task, iteration, state, sm)
            final_review = review

            if approved:
                state.approved = True
                logger.info(f"Pipeline approved after {iteration} review(s).")
                break

            if iteration == max_iter:
                logger.warning(f"Max iterations ({max_iter}) reached — proceeding with last code.")
                break

            # Codex fixes
            state.step = "fix"
            sm.save(state)
            code = step_fix(codex, code, review, spec, iteration, state, sm)

        # ── Step 5: Report ─────────────────────────────────────────────────
        state.step = "report"
        sm.save(state)
        _report = step_report(gemini, code, task, state, sm)

        # ── Step 6: Analyze ────────────────────────────────────────────────
        state.step = "analyze"
        sm.save(state)
        analysis = step_analyze(
            claude, task, spec, code, final_review,
            state.review_iteration, state, sm
        )

        # ── Done ───────────────────────────────────────────────────────────
        state.step = "done"
        sm.save(state)

        total = time.time() - t_start
        logger.info("=" * 70)
        logger.info(f"Pipeline COMPLETE in {total:.1f}s")
        logger.info(f"Output files : {run_dir / 'output'}")
        logger.info(f"Final analysis: {run_dir / 'final_analysis.md'}")
        logger.info("=" * 70)

        _print_summary(state, run_dir, total)
        return run_dir

    except KeyboardInterrupt:
        logger.warning("Interrupted by user.")
        state.failed = True
        state.failure_reason = "KeyboardInterrupt"
        sm.save(state)
        return run_dir

    except Exception as e:
        logger.exception(f"Pipeline failed: {e}")
        state.failed = True
        state.failure_reason = str(e)
        sm.save(state)
        raise


def _print_summary(state: PipelineState, run_dir: Path, total: float):
    print()
    print("╔══════════════════════════════════════════════════════════╗")
    print("║              AgentFlow — Run Summary                     ║")
    print("╠══════════════════════════════════════════════════════════╣")
    print(f"║  Task        : {state.task_name:<42} ║")
    print(f"║  Status      : {'APPROVED' if state.approved else 'COMPLETED (unverified)':<42} ║")
    print(f"║  Iterations  : {state.review_iteration:<42} ║")
    print(f"║  Total time  : {total:.1f}s{'':<38} ║")
    print("╠══════════════════════════════════════════════════════════╣")
    print(f"║  Output      : {str(run_dir / 'output'):<42} ║")
    print(f"║  Analysis    : {str(run_dir / 'final_analysis.md'):<42} ║")
    print("╚══════════════════════════════════════════════════════════╝")
    print()

    # Step timing
    if state.step_durations:
        print("Step timings:")
        for step, dur in state.step_durations.items():
            print(f"  {step:<20} {dur:.1f}s")
    print()
