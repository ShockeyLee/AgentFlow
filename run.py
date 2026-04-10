#!/usr/bin/env python3
"""
AgentFlow — Entry Point
Usage:
    python run.py tasks/sokoban.yaml
    python run.py tasks/sokoban.yaml --config config.yaml
    python run.py tasks/sokoban.yaml --mock          # dry-run with mock agents
    python run.py tasks/sokoban.yaml --mock-claude   # mock only Claude
"""

import argparse
import sys
from pathlib import Path

# Allow imports from project root
sys.path.insert(0, str(Path(__file__).parent))


def parse_args():
    p = argparse.ArgumentParser(
        description="AgentFlow multi-agent pipeline runner"
    )
    p.add_argument("task", help="Path to task YAML file (e.g., tasks/sokoban.yaml)")
    p.add_argument("--config", default="config.yaml", help="Path to config YAML")
    p.add_argument(
        "--mock", action="store_true",
        help="Enable mock mode for ALL agents (dry-run, no CLI calls)"
    )
    p.add_argument("--mock-claude", action="store_true", help="Mock Claude only")
    p.add_argument("--mock-codex",  action="store_true", help="Mock Codex only")
    p.add_argument("--mock-gemini", action="store_true", help="Mock Gemini only")
    return p.parse_args()


def apply_mock_overrides(config: dict, args) -> dict:
    """Override mock flags in config from CLI args."""
    if args.mock or args.mock_claude:
        config["agents"]["claude"]["mock"] = True
    if args.mock or args.mock_codex:
        config["agents"]["codex"]["mock"] = True
    if args.mock or args.mock_gemini:
        config["agents"]["gemini"]["mock"] = True
    return config


def main():
    args = parse_args()

    task_path = Path(args.task)
    if not task_path.exists():
        print(f"ERROR: Task file not found: {task_path}")
        sys.exit(1)

    config_path = Path(args.config)
    if not config_path.exists():
        print(f"ERROR: Config file not found: {config_path}")
        sys.exit(1)

    # Apply mock overrides BEFORE importing orchestrator so they take effect
    import yaml
    with open(config_path, encoding="utf-8") as f:
        config = yaml.safe_load(f)

    config = apply_mock_overrides(config, args)

    # Write patched config to a temp location
    import tempfile, os
    tmp = tempfile.NamedTemporaryFile(
        mode="w", suffix=".yaml", delete=False, encoding="utf-8"
    )
    yaml.dump(config, tmp)
    tmp.close()

    try:
        from orchestrator import run_pipeline
        run_dir = run_pipeline(str(task_path), config_path=tmp.name)
        print(f"\nRun artifacts: {run_dir}")
    finally:
        os.unlink(tmp.name)


if __name__ == "__main__":
    main()
