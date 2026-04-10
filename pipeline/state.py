"""Pipeline state — persisted to disk as JSON so runs can be inspected/resumed."""

import json
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Optional


@dataclass
class PipelineState:
    task_name: str
    run_id: str
    started_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)

    # Current step: design | implement | review | fix | report | analyze | done | failed
    step: str = "design"
    review_iteration: int = 0
    approved: bool = False
    failed: bool = False
    failure_reason: str = ""

    # Artifact file paths (relative to run_dir)
    artifacts: dict = field(default_factory=dict)

    # Per-step timing
    step_durations: dict = field(default_factory=dict)

    def touch(self):
        self.updated_at = time.time()

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "PipelineState":
        return cls(**d)


class StateManager:
    def __init__(self, run_dir: Path):
        self.run_dir = run_dir
        self.state_file = run_dir / "state.json"

    def save(self, state: PipelineState):
        state.touch()
        self.state_file.write_text(
            json.dumps(state.to_dict(), indent=2), encoding="utf-8"
        )

    def load(self) -> Optional[PipelineState]:
        if not self.state_file.exists():
            return None
        data = json.loads(self.state_file.read_text(encoding="utf-8"))
        return PipelineState.from_dict(data)

    def write_artifact(self, name: str, content: str, state: PipelineState) -> Path:
        """Write artifact to run_dir and record path in state."""
        path = self.run_dir / name
        path.write_text(content, encoding="utf-8")
        state.artifacts[name] = str(path)
        self.save(state)
        return path

    def read_artifact(self, name: str) -> str:
        path = self.run_dir / name
        if path.exists():
            return path.read_text(encoding="utf-8")
        return ""
