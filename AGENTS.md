# Krillion: Math Olympiad — project notes

**In-progress work and the user's instructions: read `HANDOFF.md` and `data/bank/USER_NOTES.md` first.**
Subagents: `swe-worker` only (pinned to SWE-2.1 Max, free); at most 4 at a time (3 expanding answers + 1 on tier labels).
Answer bank: content lives in `data/bank/` (see `data/bank/WORKER_BRIEF.md`); `python3 scripts/check_bank.py` validates it, `python3 scripts/build_dataset.py` merges it. `./play try <prompt-id> "<answer>"` runs the real matcher from the shell.

## Site
- `node`/`npm` are not on PATH on this machine. Node: `~/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node`;
  npm: `~/Library/pnpm/store/v11/links/@/npm/11.6.2/*/node_modules/npm/bin/npm-cli.js` (run it with that node, with node's
  folder on PATH).
- Typecheck `node node_modules/typescript/bin/tsc --noEmit`, tests `node node_modules/vitest/vitest.mjs run`,
  build `node node_modules/vite/bin/vite.js build`, dev server `node node_modules/vite/bin/vite.js --host 127.0.0.1 --port 4185`.
- Dataset: `python3 scripts/build_dataset.py` writes `public/data/*.json`.
- `?u=<units>` (0..7000) puts the climb at a given height for testing; 140 units = 1 MOHS.

## The climb backdrop
- The backdrop is a pre-rendered video, not live 3D: `src/components/ClimbScene.tsx`, pure logic in `src/engine/climb.ts`.
- It reads only `public/climb/climb.json` (frames, fps, sources, stills, grid). Video frame k shows progress k/(frames-1).
  The video has motion blur; at rest the sharp still for that stop (`public/climb/stills/uNNNN.jpg`, one per 50 units) is
  faded in over it. Without playable video the stills alone are used.
- The old three.js scene and its textures are in `_archive/threejs-scene/` (not imported anywhere).

## Rendering (`render/`)
- Nothing renders on this Mac. Blender 4.5 LTS runs on Kaggle (2x T4) through `render/kj.py`; the Kaggle CLI lives in
  `render/.venv`, account `testx01`, token in `~/.kaggle/access_token`. System `python3` has numpy and Pillow; the venv does not.
- Scene code: `render/olympus/` (`world.py` is pure numpy: terrain, route, camera path; `bl_*.py` need Blender).
- Before pushing a job: `python3 tools/dryrun.py` runs the builders against fake Blender modules and checks camera clearance;
  `python3 tools/preview.py <u ...>` ray-marches rough composition previews to `/tmp/olympus_preview.jpg`.
- Stills / look tests: `kj.py run NAME --stations 0,0.5,1 --res 1280x720 --extra optix.json`.
- Whole climb: `python3 climb.py run` (queue of jobs, two at a time, resumable; state in `climb_state.json`), then
  `kj.py asm climb --sources olympus-video-0,... --extra asm_final.json` (CPU job: checks every frame, encodes), then
  `python3 tools/site_assets.py --video out/climb/climb --stills out/sa/stills out/sb/stills --grid 50`.
- Measured on 2x T4, 1280x720, 64 samples: about 12 s a frame. What made the difference (job p1): give every one-off mesh
  a second user (otherwise Cycles rebuilds its BVH every frame, 10 s), no light bounces inside volumes, no procedural
  textures in volume shaders, volume step rate 4. EEVEE is not an option there: no GPU display stack, it falls back to
  software rendering.
- Kaggle allows two GPU sessions at once and `kaggle kernels push` exits 0 even when it refuses a third.

## Answering the user (applies to every agent and subagent)

- When the user sends a message, the first thing you produce is a written reply to it, before any tool call, even if you
  are in the middle of a step. If you do not have the answer yet, say so in one line, then go and get it.
- Only text you write as a message reaches the user. Your reasoning is not shown to them. Never leave an answer, a
  question, or a status update only in your reasoning.
- A question that needs a decision from the user goes in a message (or the question tool); then wait for the answer.
- Do not go silent during long work: write a short line before each batch of commands saying what you are about to do.
- Never sit idle waiting on a shell command, render or job; keep doing other useful work.
- Subagents: the same holds for what you send the parent agent. Put every result, question and problem in your written
  report. The parent passes on to the user anything a subagent asks or flags, and includes this rule in every task it
  gives a subagent.
