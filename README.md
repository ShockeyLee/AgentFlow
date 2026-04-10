# AgentFlow

A multi-agent pipeline that coordinates **Claude Code**, **Codex**, and **Gemini CLI** to autonomously design, implement, review, and analyze software tasks.

```
[Claude]  Design spec
    ↓
[Codex]   Implement code
    ↓
[Gemini]  Review ── REJECTED ──→ [Codex] Fix ──→ Review again (up to 5×)
    │ APPROVED
    ↓
[Gemini]  Report results
    ↓
[Claude]  Final analysis
```

Each agent has a defined role:
| Agent | Role |
|-------|------|
| **Claude Code** | Top-level architecture design + final quality analysis |
| **Codex** | Code implementation and iterative fixing |
| **Gemini CLI** | Code review against acceptance criteria + experiment reporting |

---

## Prerequisites

You need all three CLI tools installed and authenticated before running AgentFlow.

### 1. Claude Code

Install:
```bash
npm install -g @anthropic-ai/claude-code
```

Authenticate (runs an interactive browser login):
```bash
claude
```

Verify:
```bash
echo "Say hi." | claude --print
```

### 2. Codex CLI

Install (requires Node.js 22+):
```bash
npm install -g @openai/codex
```

Authenticate — set your OpenAI API key:
```bash
# Option A: environment variable (temporary)
export OPENAI_API_KEY=sk-...

# Option B: add to your shell profile (~/.bashrc or ~/.zshrc)
echo 'export OPENAI_API_KEY=sk-...' >> ~/.bashrc

# Option C: Windows PowerShell
$env:OPENAI_API_KEY = "sk-..."
```

Verify:
```bash
echo "Say hi." | codex exec --skip-git-repo-check -
```

### 3. Gemini CLI

Install:
```bash
npm install -g @google/gemini-cli
```

Authenticate (interactive browser login):
```bash
gemini
```

Verify:
```bash
echo "Say hi." | gemini
```

---

## Installation

```bash
git clone https://github.com/<your-username>/AgentFlow.git
cd AgentFlow

# Install Python dependencies (only PyYAML needed)
pip install pyyaml

# Copy and edit the config
cp config.example.yaml config.yaml
```

`config.yaml` contains the shell commands used to call each CLI. The defaults should work if you followed the installation steps above — edit only if your CLI commands differ.

**Important:** `config.yaml` is not gitignored by default (it contains no secrets — API keys live in environment variables or CLI session files, not here). If you add secrets directly to this file, add `config.yaml` to `.gitignore`.

---

## Quick Start

### Dry run (no real CLI calls)

Test the full pipeline with mock agents before committing to real API calls:

```bash
python run.py tasks/sokoban.yaml --mock
```

Output will be in `shared/<run_id>/output/index.html` — a working Sokoban game produced by the mock Codex agent.

### Real run

```bash
python run.py tasks/sokoban.yaml
```

### Mix real and mock agents

Useful for testing one agent at a time:

```bash
# Real Claude + Real Gemini, mock Codex
python run.py tasks/sokoban.yaml --mock-codex

# Real Codex only
python run.py tasks/sokoban.yaml --mock-claude --mock-gemini
```

---

## Built-in Tasks

| Task file | Description |
|-----------|-------------|
| `tasks/sokoban.yaml` | Browser-based Sokoban puzzle game |
| `tasks/snake.yaml` | Browser-based Snake game |
| `tasks/hello_world.yaml` | Minimal test task (good for pipeline verification) |

---

## Adding Your Own Task

Create a YAML file in `tasks/`:

```yaml
name: "My Task"

description: |
  Plain-language description of what to build.
  Be specific — Claude uses this to write the design spec.

requirements:
  - "Requirement 1 (Claude sees this during design)"
  - "Requirement 2"

acceptance_criteria:
  - "What Gemini checks to approve the result"
  - "Each criterion is tested independently"

output:
  main_file: "index.html"
  description: "How to use/run the output"
```

Then run:

```bash
python run.py tasks/my_task.yaml
```

---

## Output Structure

Each run creates a timestamped directory under `shared/`:

```
shared/<run_id>/
├── spec.md               # Claude's design document
├── code_v0.txt           # Codex initial implementation
├── code_v1.txt           # Codex fix (if Gemini rejected)
├── review_1.md           # Gemini review (APPROVED/REJECTED + details)
├── gemini_report.md      # Gemini final experiment report
├── final_analysis.md     # Claude final analysis
├── state.json            # Pipeline state (step, iteration, timings)
└── output/
    └── index.html        # ← The deliverable (open in browser)
```

Logs are in `logs/run_<run_id>.log`.

---

## CLI Reference

```
python run.py <task.yaml> [options]

Options:
  --mock            Mock ALL agents (no CLI calls, instant dry run)
  --mock-claude     Mock Claude only
  --mock-codex      Mock Codex only
  --mock-gemini     Mock Gemini only
  --config <file>   Use an alternative config file (default: config.yaml)
```

---

## Configuration Reference (`config.yaml`)

```yaml
agents:
  claude:
    command: "claude --print < {prompt_file}"
    timeout: 300       # seconds before the CLI call is killed
    mock: false        # set true to always use mock (overrides --mock flag)

  codex:
    command: "codex exec --skip-git-repo-check -o {output_file} - < {prompt_file}"
    timeout: 300

  gemini:
    command: "gemini < {prompt_file}"
    timeout: 300

pipeline:
  max_review_iterations: 5   # max Gemini→Codex fix cycles
```

**Placeholders in `command`:**
- `{prompt_file}` — path to temp file with the prompt (always substituted)
- `{output_file}` — path where the agent writes its response (optional; used by Codex)

---

## Project Structure

```
AgentFlow/
├── run.py                  # Entry point
├── config.yaml             # Your local CLI config (not committed if it has secrets)
├── config.example.yaml     # Template — commit this, not config.yaml
├── orchestrator.py         # Pipeline engine
├── agents/
│   ├── base.py             # BaseAgent: subprocess execution + mock support
│   ├── claude_agent.py     # design() + analyze()
│   ├── codex_agent.py      # implement() + fix()
│   └── gemini_agent.py     # review() + report()
├── pipeline/
│   ├── state.py            # JSON state persistence per run
│   └── steps.py            # Per-step logic + file extraction
├── tasks/                  # Task YAML definitions
├── shared/                 # Runtime artifacts (gitignored per-run dirs)
└── logs/                   # Run logs (gitignored)
```

---

## Troubleshooting

**`stdin is not a terminal` (Codex)**
→ Use the `codex exec` subcommand, not the bare `codex` command. The config already handles this.

**Agent outputs nothing / errors out**
→ Test the CLI directly: `echo "Hello" | claude --print`
→ Set `mock: true` in `config.yaml` for that agent to bypass it temporarily.

**`=== FILE: ... ===` blocks not found in Codex output**
→ Codex responded in a different format; raw output is saved to `output/output.txt`.
→ Adjust the `implement` prompt in `agents/codex_agent.py` to match your Codex version's output style.

**Gemini always returns REJECTED**
→ The acceptance criteria in your task YAML may be too strict or ambiguous. Try simplifying them, or add `mock: true` to Gemini and inspect the code manually.

**Want to retry a failed run**
→ Each run gets a fresh `run_id` directory. Just run again.

---

## License

MIT
