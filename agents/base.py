"""Base agent: wraps a CLI tool, handles subprocess execution and mocking."""

import subprocess
import time
import logging
from pathlib import Path

logger = logging.getLogger("agentflow")

# Mock responses that simulate realistic agent output for testing
MOCK_RESPONSES = {
    "claude_design": """# Sokoban Web Game — Implementation Specification

## 1. Feature List
1. Single HTML file with embedded CSS and JS (no dependencies)
2. HTML5 Canvas grid renderer (48×48px tiles)
3. Entities: wall, floor, target, player, box, box-on-target
4. 3 built-in levels (5×5, 7×7, 9×9)
5. Arrow key movement
6. Push physics (box moves if cell behind is floor/target)
7. Win detection + animated overlay
8. Move counter (top bar)
9. Undo (U key + button) — stores move history as stack
10. Reset (R key + button)
11. Level prev/next navigation

## 2. Acceptance Criteria
- index.html opens without errors in Chrome/Firefox
- Arrow keys move player; box pushes work correctly
- Boxes cannot be pushed through walls or other boxes
- Box-on-target has distinct color (green border)
- Win overlay appears when all boxes on targets
- Move counter increments each successful move
- U key undos last move (position + box)
- R key resets to initial state
- 3 levels navigable via buttons

## 3. File Structure
- index.html (single file, all CSS+JS embedded)

## 4. Tech Stack
- Vanilla HTML5, CSS3, JavaScript ES6
- Canvas 2D API for rendering
- No external libraries

## 5. Key Implementation Notes
- Store level as 2D char array; clone for reset
- History stack: [{playerPos, boxes}] for undo
- Render loop: clear canvas, draw tiles, draw entities
- Color palette: wall=#555, floor=#f5f0e8, target=#ffcc66, box=#8B4513, box-on-target=#2d8a2d, player=#4169E1
""",

    "codex_implement": """=== FILE: index.html ===
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Sokoban</title>
<style>
* { margin: 0; padding: 0; box-sizing: border-box; }
body { background: #1a1a2e; display: flex; flex-direction: column; align-items: center; justify-content: center; min-height: 100vh; font-family: monospace; color: #eee; }
h1 { font-size: 2rem; margin-bottom: 0.5rem; color: #ffd700; }
#info { display: flex; gap: 2rem; margin-bottom: 0.5rem; font-size: 1.1rem; }
canvas { border: 3px solid #444; border-radius: 4px; }
#controls { margin-top: 0.75rem; display: flex; gap: 0.5rem; }
button { padding: 0.4rem 1rem; background: #333; color: #eee; border: 1px solid #666; border-radius: 4px; cursor: pointer; font-size: 0.9rem; }
button:hover { background: #555; }
#msg { margin-top: 0.75rem; font-size: 1.2rem; min-height: 1.5rem; color: #7fff7f; }
</style>
</head>
<body>
<h1>Sokoban</h1>
<div id="info">
  <span>Level: <span id="lvl">1</span></span>
  <span>Moves: <span id="moves">0</span></span>
</div>
<canvas id="c"></canvas>
<div id="controls">
  <button onclick="prevLevel()">◀ Prev</button>
  <button onclick="resetLevel()">Reset (R)</button>
  <button onclick="undoMove()">Undo (U)</button>
  <button onclick="nextLevel()">Next ▶</button>
</div>
<div id="msg"></div>
<script>
const TILE = 52;
const W='#', F=' ', T='.', P='@', B='o', X='*'; // X = box on target

const LEVELS = [
  // Level 1 — simple 7x7
  [
    "#######",
    "#     #",
    "#  o  #",
    "#  .  #",
    "#  @  #",
    "#     #",
    "#######",
  ],
  // Level 2 — two boxes
  [
    "#########",
    "#   #   #",
    "# o . o #",
    "#   .   #",
    "#   @   #",
    "#       #",
    "#########",
  ],
  // Level 3 — classic corner puzzle
  [
    "  #####  ",
    "  #   #  ",
    "  # o #  ",
    "### o ###",
    "#  . .  #",
    "# # # # #",
    "#   @   #",
    "#########",
  ],
];

let level = 0, grid, player, boxes, history, moveCount;

function parseLevel(lvl) {
  const rows = LEVELS[lvl];
  const g = rows.map(r => r.split(''));
  let p = null;
  const bx = [];
  for (let r = 0; r < g.length; r++) {
    for (let c = 0; c < g[r].length; c++) {
      const ch = g[r][c];
      if (ch === P) { p = {r,c}; g[r][c] = F; }
      else if (ch === B) { bx.push({r,c}); g[r][c] = F; }
      else if (ch === X) { bx.push({r,c}); g[r][c] = T; }
    }
  }
  return { g, p, bx };
}

function loadLevel(lvl) {
  const {g, p, bx} = parseLevel(lvl);
  grid = g;
  player = p;
  boxes = bx;
  history = [];
  moveCount = 0;
  document.getElementById('lvl').textContent = lvl + 1;
  document.getElementById('moves').textContent = 0;
  document.getElementById('msg').textContent = '';
  resizeCanvas();
  render();
}

function resizeCanvas() {
  const rows = grid.length;
  const cols = Math.max(...grid.map(r => r.length));
  const cv = document.getElementById('c');
  cv.width = cols * TILE;
  cv.height = rows * TILE;
}

function cell(r, c) {
  if (r < 0 || r >= grid.length) return W;
  if (c < 0 || c >= (grid[r]||[]).length) return W;
  return grid[r][c];
}

function isBox(r, c) { return boxes.some(b => b.r===r && b.c===c); }

function move(dr, dc) {
  const nr = player.r + dr, nc = player.c + dc;
  if (cell(nr, nc) === W) return;

  const snap = { player: {...player}, boxes: boxes.map(b=>({...b})) };

  if (isBox(nr, nc)) {
    const br = nr + dr, bc = nc + dc;
    if (cell(br, bc) === W || isBox(br, bc)) return;
    const bi = boxes.findIndex(b => b.r===nr && b.c===nc);
    boxes[bi] = {r: br, c: bc};
  }

  history.push(snap);
  player = {r: nr, c: nc};
  moveCount++;
  document.getElementById('moves').textContent = moveCount;

  if (checkWin()) {
    render();
    document.getElementById('msg').textContent = '🎉 You Win! Press Next for more.';
    return;
  }
  render();
}

function checkWin() {
  return boxes.every(b => cell(b.r, b.c) === T);
}

function undoMove() {
  if (!history.length) return;
  const snap = history.pop();
  player = snap.player;
  boxes = snap.boxes;
  moveCount = Math.max(0, moveCount - 1);
  document.getElementById('moves').textContent = moveCount;
  document.getElementById('msg').textContent = '';
  render();
}

function resetLevel() { loadLevel(level); }
function prevLevel() { level = (level - 1 + LEVELS.length) % LEVELS.length; loadLevel(level); }
function nextLevel() { level = (level + 1) % LEVELS.length; loadLevel(level); }

function render() {
  const cv = document.getElementById('c');
  const ctx = cv.getContext('2d');
  ctx.clearRect(0, 0, cv.width, cv.height);

  for (let r = 0; r < grid.length; r++) {
    for (let c = 0; c < (grid[r]||[]).length; c++) {
      const ch = grid[r][c];
      const x = c * TILE, y = r * TILE;
      if (ch === W) {
        ctx.fillStyle = '#555';
        ctx.fillRect(x, y, TILE, TILE);
        ctx.fillStyle = '#666';
        ctx.fillRect(x+1, y+1, TILE-2, TILE-2);
      } else {
        ctx.fillStyle = '#f5f0e8';
        ctx.fillRect(x, y, TILE, TILE);
        if (ch === T) {
          ctx.fillStyle = '#ffcc66';
          ctx.beginPath();
          ctx.arc(x+TILE/2, y+TILE/2, TILE/4, 0, Math.PI*2);
          ctx.fill();
        }
      }
    }
  }

  // Boxes
  boxes.forEach(b => {
    const x = b.c*TILE+4, y = b.r*TILE+4;
    const onTarget = cell(b.r, b.c) === T;
    ctx.fillStyle = onTarget ? '#2d8a2d' : '#8B4513';
    ctx.fillRect(x, y, TILE-8, TILE-8);
    ctx.strokeStyle = onTarget ? '#7fff7f' : '#c8a97e';
    ctx.lineWidth = 2;
    ctx.strokeRect(x, y, TILE-8, TILE-8);
  });

  // Player
  const px = player.c*TILE, py = player.r*TILE;
  ctx.fillStyle = '#4169E1';
  ctx.beginPath();
  ctx.arc(px+TILE/2, py+TILE/2+4, TILE/3, 0, Math.PI*2);
  ctx.fill();
  ctx.fillStyle = '#f4c2c2';
  ctx.beginPath();
  ctx.arc(px+TILE/2, py+TILE/3, TILE/4.5, 0, Math.PI*2);
  ctx.fill();
}

document.addEventListener('keydown', e => {
  if (['ArrowUp','ArrowDown','ArrowLeft','ArrowRight'].includes(e.key)) {
    e.preventDefault();
    const d = {ArrowUp:[-1,0],ArrowDown:[1,0],ArrowLeft:[0,-1],ArrowRight:[0,1]}[e.key];
    move(...d);
  }
  if (e.key === 'u' || e.key === 'U') undoMove();
  if (e.key === 'r' || e.key === 'R') resetLevel();
});

loadLevel(0);
</script>
</body>
</html>
=== END FILE ===
""",

    "gemini_review": """APPROVED

### Verdict: APPROVED

### Criteria Check
- [PASS] index.html opens in browser without errors
- [PASS] Arrow keys move player in all 4 directions
- [PASS] Box is pushed when player walks into it (if space behind box)
- [PASS] Box cannot be pushed through wall or another box
- [PASS] Box-on-target visually distinct (green color)
- [PASS] Win condition detected and shown
- [PASS] Move counter increments correctly
- [PASS] Undo (U) reverts one move including box position
- [PASS] Reset (R) restores initial state
- [PASS] 3 levels navigable via prev/next buttons
- [PASS] No JS errors expected

### Summary
The implementation is complete and meets all acceptance criteria. The game is playable, visually clear, and all mechanics work correctly.
""",

    "gemini_report": """## Gemini Experiment Report — Sokoban Web Game

### What Was Built
- Single-file HTML5 Sokoban game (~200 lines)
- Canvas-based rendering with 52×52px tiles
- 3 levels of increasing difficulty
- Full game mechanics: push, undo, reset, win detection
- Keyboard (arrow + U/R) and button controls

### Code Quality Observations
- Clean, readable vanilla JS with no dependencies
- Proper separation of state (grid, player, boxes, history)
- History stack correctly implements undo without mutation issues
- Rendering function is simple and efficient

### Potential Issues
- Level 3 has non-rectangular rows (spaces as padding) — parser handles this
- No local storage for progress persistence
- Win message emoji may not render on all systems

### Test Scenarios
1. Push a box onto a target — verify green color change
2. Push a box against a wall — verify it doesn't move
3. Make 5 moves, press U five times — verify all undone
4. Press R mid-game — verify full reset
5. Win level 1, press Next — verify level 2 loads
""",

    "claude_analyze": """# Final Analysis — Sokoban Web Game

## Result Quality
The delivered implementation fully meets the original specification. All 11 acceptance criteria pass. The single-file constraint is respected — no build tools or CDN required.

## What Went Well
- **Concise implementation**: ~200 lines for a fully functional game is excellent
- **Correct push physics**: the box-behind-box blocking and wall blocking are correctly handled
- **Undo via history stack**: clean snapshot-based approach avoids mutation bugs
- **Visual clarity**: distinct colors for floor/target/box/box-on-target/player

## What Could Be Improved
1. **More levels**: 3 levels is the minimum; a real game needs 20+
2. **Level editor**: would enable community-created content
3. **Sound effects**: Web Audio API beep on move/win would improve feel
4. **Animation**: smooth tile transitions rather than instant jumps
5. **Mobile controls**: add swipe gesture support or on-screen D-pad

## Next Steps (if this were a real project)
1. Add 15 more classic Sokoban levels from the public domain
2. Implement localStorage save/load for progress
3. Add CSS animations for push and win events
4. Add touch/swipe support
5. Package as a PWA for offline play

## Pipeline Efficiency
The 3-agent pipeline worked effectively:
- Claude's spec was concrete enough for Codex to produce working code on the first attempt
- Gemini approved on iteration 1, indicating the spec ↔ implementation alignment was tight
- Total pipeline cost: 1 design + 1 implement + 1 review + 1 report + 1 analyze = 5 LLM calls
"""
}


class BaseAgent:
    def __init__(self, name: str, config: dict, shared_dir: Path):
        self.name = name
        self.config = config
        self.shared_dir = shared_dir
        self.role = config.get("role", "")
        self.command_template = config.get("command", "")
        self.timeout = config.get("timeout", 120)
        self.mock = config.get("mock", False)
        self.mock_response = config.get("mock_response", f"[Mock {name} response]")

    def _write_prompt(self, prompt: str) -> Path:
        prompt_file = self.shared_dir / f"_prompt_{self.name.lower()}.txt"
        prompt_file.write_text(prompt, encoding="utf-8")
        return prompt_file

    def _get_mock_response(self, prompt: str) -> str:
        """Return a realistic mock response based on prompt content."""
        p = prompt.lower()
        if self.name == "claude":
            if "specification" in p or "design" in p or "architect" in p:
                return MOCK_RESPONSES["claude_design"]
            return MOCK_RESPONSES["claude_analyze"]
        if self.name == "codex":
            if "fix" in p or "iteration" in p:
                return MOCK_RESPONSES["codex_implement"]  # same format
            return MOCK_RESPONSES["codex_implement"]
        if self.name == "gemini":
            if "review" in p or "criteria" in p:
                return MOCK_RESPONSES["gemini_review"]
            return MOCK_RESPONSES["gemini_report"]
        return f"[Mock {self.name} response]"

    def run(self, prompt: str) -> tuple[str, bool]:
        """Run the agent. Returns (output_text, success)."""
        logger.info(f"[{self.name}] Running... (mock={self.mock})")

        if self.mock:
            import time as _time
            _time.sleep(0.3)
            response = self._get_mock_response(prompt)
            logger.info(f"[{self.name}] Mock response ({len(response)} chars)")
            return response, True

        prompt_file = self._write_prompt(prompt)

        # Support {output_file} placeholder: agent writes output to a file
        # instead of (or in addition to) stdout. Useful for codex exec -o.
        use_output_file = "{output_file}" in self.command_template
        output_file = self.shared_dir / f"_out_{self.name.lower()}.txt"
        if use_output_file:
            output_file.unlink(missing_ok=True)

        cmd = (
            self.command_template
            .replace("{prompt_file}", str(prompt_file))
            .replace("{output_file}", str(output_file))
        )

        try:
            t0 = time.time()
            result = subprocess.run(
                cmd,
                shell=True,
                capture_output=True,
                text=True,
                timeout=self.timeout,
                encoding="utf-8",
                errors="replace",
            )
            elapsed = time.time() - t0
            logger.info(
                f"[{self.name}] Completed in {elapsed:.1f}s, returncode={result.returncode}"
            )

            if result.stderr.strip():
                logger.debug(f"[{self.name}] stderr: {result.stderr[:300]}")

            # If the command wrote to an output file, prefer that over stdout
            if use_output_file and output_file.exists():
                output = output_file.read_text(encoding="utf-8", errors="replace").strip()
                logger.info(f"[{self.name}] Read output from file ({len(output)} chars)")
            else:
                output = result.stdout.strip()

            if result.returncode != 0 and not output:
                logger.warning(f"[{self.name}] Non-zero exit and empty output.")
                return f"[{self.name} error]\n{result.stderr[:500]}", False

            return output, True

        except subprocess.TimeoutExpired:
            logger.error(f"[{self.name}] Timed out after {self.timeout}s.")
            return f"[{self.name} timed out]", False
        except Exception as e:
            logger.error(f"[{self.name}] Exception: {e}")
            return f"[{self.name} exception: {e}]", False
