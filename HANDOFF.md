# Handoff (written 2026-11-30 20:57 for a fresh session)

The user (Grace) is moving to a new tab because the previous session stopped showing her my replies reliably.
Everything is local; you take over from here. Read this file, then `data/bank/USER_NOTES.md` (her words, verbatim)
and `AGENTS.md`.

## How she wants to be worked with (she has had to repeat all of these)

1. **When she sends a message, write the reply first**, before any command, in a line or two. A rough, honest answer
   in under a minute beats a complete one later. Do not make things up; say what you have not checked.
2. **Think briefly before replying.** Long reasoning before the first words is what she experienced as silence.
3. **Keep steps short** (seconds, or run things in the background): you only see her next message when a step ends.
4. **While working, give a progress report about every 5 minutes** (check `date` as you go). No timer exists for this.
5. **Never idle** waiting on a shell command, render or job.
6. **Subagents:** `swe-worker` only (pinned to SWE-2.1 Max, free until 2026-12-09; verified after the restart: a
   test worker reported "You are powered by SWE-2.1 Max"). Never `subagent_general`. She approved **4 at a time:
   3 expanding answers + 1 on tier labels**. Paste the reporting rule into every worker task.
7. Do not paste secrets; Kaggle token lives in `~/.kaggle/access_token`.

## Running right now (do not restart; take over)

| What | Started | How it runs | Where its output goes |
|---|---|---|---|
| Render queue `render/climb.py run` under `caffeinate` | 20:07 | detached process | `render/climb_state.json`; status: `cd render && python3 climb.py status` |
| Kaggle `olympus-video-0` (frames 0-384), `olympus-video-1` (385-769) | pushed 18:21, began ~19:40 | on Kaggle | queue pulls them when done, then pushes video-2, video-3, stills-a, stills-b by itself |
| Dev server (vite) | 20:07 | detached | http://127.0.0.1:4185 |
| 4 `swe-worker` subagents | 20:40 | **background subagents of the OLD tab** | files under `data/bank/` (below) |

About the four workers: they belong to the old session. **You cannot read their final replies from a new session**
and I do not know whether closing the old tab stops them (she has been asked to leave it open). Judge them by their
files: answers in `data/bank/answers/<prompt-id>/<batch>-*.json`, tier fixes in `data/bank/tiers/<prompt-id>.json`,
their own notes in `data/bank/reports/<batch>.md`, downloads in `data/bank/raw/<batch>/`. Batches:

- `centers`: `triangle-center` from the Encyclopedia of Triangle Centers (named centers only; several thousand
  expected), then `triangle-cubic`, `triangle-conic`, `triangle-line-circle`. At 20:47 it had downloaded 108 MB of
  ETC pages; no answers written by 20:56.
- `theorems`: `geo-theorem`, `alg-theorem`, `combo-theorem`, `nt-theorem`, `named-inequality` from Wikipedia
  categories/lists and MathWorld. No answers by 20:56.
- `culture`: `olympiad-contest`, `camp-games`, `olympiad-book-author`, `proof-technique`, `geo-config-lemma`, and the
  small theory prompts. Not the slang/meme prompts (fixed to her guide). No answers by 20:56.
- `labels`: tier review of the 20 hand-curated prompts → `data/bank/tiers/*.json`. None by 20:56.

If, well after 21:30, a batch has written nothing and its `raw/` folder has stopped changing, treat that worker as
dead and relaunch it (the task texts are summarised in "Worker tasks" below; the brief is `data/bank/WORKER_BRIEF.md`).

Finished: 6 DeepSeek players (`dsh headless`, launched by `data/bank/playtests/run_player.sh`), 726 attempts, logs in
`data/bank/playtests/<name>.jsonl` and `.log`.

## Built this session (all working; typecheck clean, 71/71 tests at 20:47, tsc clean again at 20:56)

- **Dataset: 36 prompts, 3,593 answers** (was 29 / 3,386). `scripts/extra_theory.py`'s 7 prompts are now wired in.
  Mean ~100 answers per prompt, median ~55; open-ended ones have 20-110, which is what she is unhappy about.
- **Answer-bank overlay** `scripts/bank.py`, merged by `scripts/build_dataset.py` inside `add_prompt`:
  `data/bank/answers/<id>/*.json` (new answers; duplicates of existing names are skipped and their new spellings
  kept as aliases), `data/bank/tiers/<id>.json` (`{canonical: tier}`), `data/bank/prompts/<id>.json` (new prompts).
  The build writes `data/bank/.base.json` (pre-overlay answers) and `data/bank/reports/_merge.json` (what merged).
- **`python3 scripts/check_bank.py [prompt-id] [--all] [--list]`**: read-only validation of bank files.
- **`./play list` / `./play try <prompt-id> "<answer>" --as <name>`**: the real matcher on the command line; logs to
  `data/bank/playtests/<name>.jsonl`. (`scripts/play.ts`, run through vite-node.)
- **Matcher** (`src/engine/matcher.ts`): candidates cached per prompt; a person now matches on any middle name +
  surname ("Timothy Gowers"); an entry ending " MO" also matches "… Mathematical Olympiad / Math Olympiad /
  Mathematics Olympiad / Olympiad".
- Test `dataset.test.ts` now expects at least 36 prompts with unique ids.
- Rule files: `~/.config/devin/AGENTS.md` (new, global), workspace and project `AGENTS.md`, the `swe-worker`
  profile, `data/bank/WORKER_BRIEF.md`.

## What the DeepSeek players showed (at 628 attempts: 574 accepted, 91%)

They mostly type well-known answers, so 91% flatters the bank; her own experience was worse. Useful rejections:

- `triangle-cubic`: Fermat cubic, Fourth/Fifth Brocard cubic, K011, K012 (and K11, K12: accept the short index).
- `geo-config-lemma`: Casey's theorem, cross ratio, Miquel configuration, pivot theorem, Reim's theorem, Sondat.
- `geo-bash-method`: answers like Ceva, Menelaus, Stewart, sine rule, cosine rule, power of a point were rejected.
  Decide whether the prompt should take them (probably yes for trig/length bashing tools) or reword the prompt.
- `camp-games`: Assassin, Capture the flag, Diplomacy, Nerts, Ninja, Ultimate frisbee.
- `cauchy-fe`: "bounded", "bounded below on a set of positive measure", "nonnegative on the positive reals".
- `proof-technique`: angle chasing, invariants and monovariants, Simon's favorite factoring trick.
- `triangle-conic`: Fuhrmann circle, Taylor circle. `alg-theorem`: Newton's inequality. `named-inequality`:
  Gerretsen. `olympiad-book-author`: OTIS.
- `imo-perfect-scorer`: "Luke Robitaille" and "Jaewon Kim" rejected. Not checked whether they really scored 42/42;
  check against the IMO data before changing anything.
- Still rejected after the matcher fix: "balkan math olympiad" (the entry is probably not spelled "… MO"; look).

Re-tally any time with the snippet in "Useful commands".

## Next steps, in order

1. **When worker files appear:** `python3 scripts/check_bank.py` (all prompts), then `python3 scripts/build_dataset.py`,
   then typecheck + tests (commands in `AGENTS.md`). The build has one assertion that will matter: text answers
   with no form of at most 32 characters only warn, but duplicate keys and missing tiers fail.
   **Audit for invented names**: sample ~30 answers per batch and check them against their `source`. This is the main
   risk with generated content. Also check ETC-derived "names" are things a person would type, not formulas.
   Performance: `fuzzyText` runs Damerau-Levenshtein against every candidate on each submit; with thousands of
   centers confirm a submit still feels instant (length filter is already there).
2. **Second labels pass** over the new batches once they land (one `swe-worker`), and have a worker judge every
   rejected DeepSeek answer (valid → add to the bank; invalid → ignore). Report the before/after acceptance rate.
3. **Grading animation** (she asked twice; see below). Half-wired.
4. **100+ prompts** (36 now). Accessible wording; general maths allowed ("Write down a prime", "Write down a
   squarefree number": these need a computed match mode in `matcher.ts` with tiers by rule); olympiad-specific ones
   like "Name a triangle cubic"; major sister olympiads **by name only** (IOI, IPhO, IChO, IOL, IOAA…). New prompts
   can be added as `data/bank/prompts/<id>.json` or in `scripts/curated_prompts.py`.
5. **Render:** when all six jobs are done: assemble, encode, install (commands in `AGENTS.md`), browser QA. The site
   currently plays a blurry 360p placeholder of the same climb.
6. **Final report to her:** GPU hours used (3.93 of 30 at last count, before these jobs), Kaggle notebooks created,
   open issues.

## Grading animation: what she wants and where it stands

Her words: *"instead of having an instant animation (rn it is instant mark and grading), do a dynamic animation like
krillion"*, *"there should be a zoom as you ascend up the mountain or some actual traceable camera path."*

Today, `finishRound` in `src/components/DivePlay.tsx` sets `phase = 'reveal'` in the same instant the climb starts to
move, so the result card covers the movement.

Done so far (compiles, no behaviour change yet):
- `ClimbScene` has a new prop `onMoving(moving)`, called when the picture starts/stops travelling.
- `App.tsx` keeps `climbMoving` and passes `climbMoving` and `shownUnits` (the height the picture shows) to `DivePlay`.
- `DivePlay`'s `Props` declares both; they are not used yet.

To build:
- Add a phase between guessing and reveal, e.g. `'ascending'`: on an accepted answer (or a pass) hide the prompt
  card, show only a small tier stamp (label, +points) and a live height counter driven by `shownUnits`, and let the
  mountain fill the screen while the video plays up to the new height. Switch to `'reveal'` when `climbMoving` goes
  true and then false again, with a minimum on-screen time (~900 ms) and a hard cap (`TRAVEL.maxSeconds` in
  `src/engine/climb.ts` is 4.2 s, plus margin) so it can never hang; pressing Enter skips it.
- Zoom: while `.climb-scene.in-motion`, ease a slight scale-up on the video (e.g. 1.00 → 1.06) and back on settle;
  dim the HUD chrome a little during travel. Longer travel for rarer answers already follows from the points.
- A pass or timeout scores 0: no travel, so show the "Fakesolve" stamp briefly and go to the card.
- Stills-only fallback (no playable video) and `prefers-reduced-motion`: skip the travel, short cross-fade, then card.
- Then check in the browser at http://127.0.0.1:4185 that the camera visibly travels before the card appears.

## Worker tasks (if one has to be relaunched)

Every task said: project folder; batch name; first read `data/bank/WORKER_BRIEF.md` and `data/bank/USER_NOTES.md`;
the assignment; where it may write (only its own files under `data/bank/`); validate with `check_bank.py`; do not
edit `scripts/`, `src/`, `public/`; and the reporting rule ("only text you write in your final reply reaches the
main agent and the user…"). Facts given to them: ETC part 1 is
`https://faculty.evansville.edu/ck6/encyclopedia/ETC.html`, parts 2..42 `ETCPart<N>.html`, headings look like
`<h3 id="X1">X(1)&nbsp;=&nbsp;INCENTER</h3>`, many headings are formulas to be dropped, `X(n)` aliases only for
n <= 200; Gibert's cubics at `http://bernard-gibert.fr/ctc.html` (http only); the Wikipedia API works with a
User-Agent header; MathWorld loads with curl.

## Useful commands

```sh
cd /Users/grace/Documents/Devin/olympiad-krillion
# what the workers have written
find data/bank/answers data/bank/tiers -name '*.json' | xargs -I{} sh -c 'printf "%6s %s\n" "$(python3 -c "import json,sys;print(len(json.load(open(sys.argv[1]))))" {})" {}'
ls -la data/bank/reports data/bank/raw/*/ | tail -40
python3 scripts/check_bank.py            # validate everything written so far
# DeepSeek tally
python3 - <<'PY'
import json,glob,collections
acc=collections.Counter(); tot=collections.Counter(); rej=collections.defaultdict(set)
for f in glob.glob('data/bank/playtests/*.jsonl'):
    for l in open(f):
        r=json.loads(l); tot[r['prompt']]+=1
        if r['status']=='accepted': acc[r['prompt']]+=1
        else: rej[r['prompt']].add(r['input'])
for p in sorted(tot,key=lambda p:acc[p]/tot[p]): print('%-24s %3d/%3d  %s'%(p,acc[p],tot[p],'; '.join(sorted(rej[p]))[:160]))
print(sum(acc.values()),'/',sum(tot.values()))
PY
# another DeepSeek player (detached)
(nohup data/bank/playtests/run_player.sh <name> "<who the player is>" "<prompt ids>" >/dev/null 2>&1 </dev/null & disown)
# render
cd render && python3 climb.py status
```

## Other files from this session

- `~/Documents/Devin/BUG-midturn-messages-hidden.md`: write-up of the display problem. She said not to worry about
  it; a fresh-tab test did not reproduce it and the cause is unknown.

## Update 21:09 (from the old tab)

- **The `labels` worker is dead.** It ended at about 21:08 with an empty final report, and wrote nothing: no files in
  `data/bank/tiers/`, no `data/bank/reports/labels.md`. Relaunch it from the new session (task summary under
  "Worker tasks": review the tier of every answer in the 20 hand-curated prompts against the rubric in
  `data/bank/WORKER_BRIEF.md`, write only changes to `data/bank/tiers/<prompt-id>.json`, report to
  `data/bank/reports/labels.md`). Consider splitting it in two (theory prompts / culture prompts) so each has less
  to hold at once, and tell it to write each prompt's tier file as soon as that prompt is reviewed.
- The other three workers were still running at 21:09 and have started writing answer files; run
  `python3 scripts/check_bank.py` for current counts.

## Update 21:20 (from the old tab): everything stopped, state committed and pushed

The user stopped the workers and the other session so the project can be handed off to a cloud session.
Repo: https://github.com/testX4201/olympiad-krillion (private, branch `main`).

State at this commit (typecheck clean, 75/75 tests):
- **Bank files written by the workers before they were stopped, NOT yet audited and NOT yet merged into
  `public/data/`** (run `python3 scripts/build_dataset.py` after auditing):
  - `triangle-center`: +3,699 from the Encyclopedia of Triangle Centers (53 → 3,752), four files `centers-*.json`.
    The file names suggest it went up to X(73295). Check that the kept names are things a person would type, that
    the tiers are sensible (most should be `deep_cut`), and that fuzzy matching is still fast with this many.
  - `olympiad-contest`: +286 (80 → 366). `camp-games`: +312 (103 → 415).
  - Theorem prompts: harvest scripts exist in `data/bank/raw/theorems/` but **no answers were written**.
  - Tier labels: nothing written (that worker died). Still to do, for old and new answers.
- The workers were stopped mid-task, so they left no reports in `data/bank/reports/`; cubics, conics, lines/circles,
  books, techniques, lemmas were not reached.
- The other session added a computed number match mode (`src/engine/numbers.ts`, changes in `matcher.ts`,
  `types.ts`), presumably for prompts like "Write down a prime", and was working on the grading animation. Read the
  code to see how far each got; I have not reviewed it.
- Not in the repo (large or local): `render/out/`, `render/.venv/`, `data/bank/raw/` downloads, `node_modules/`,
  `_archive/`. A cloud session must re-download raw sources with the harvest scripts if it needs them.

On a cloud machine:
- Node is not at the Mac paths in `AGENTS.md`; use the VM's own node/npm (`npm ci`, then `npx tsc --noEmit`,
  `npx vitest run`, `npx vite build`). `./play` hard-codes the Mac node path; run
  `npx vite-node scripts/play.ts ...` instead.
- **Render:** the queue (`render/climb.py run`) is still running on the user's Mac and pushes the remaining Kaggle
  jobs itself. A cloud session can only check or collect them if it has the Kaggle token (secret); the Kaggle CLI
  would need installing (`pip install kaggle six`). Do not start a second queue: two queues would push duplicate jobs.
- **DeepSeek players:** `dsh` exists only on the Mac. With a DeepSeek API key as a secret, call the API directly
  (OpenAI-compatible, `https://api.deepseek.com`) from a small script that loops over `scripts/play.ts`.
- The `swe-worker` profile lives in the user's Mac config, not in the repo; whether SWE-2.1 Max is available and free
  for subagents in a cloud session is unknown. Ask the user before spawning workers there.

## Update 21:20 (from the old tab): everything stopped, state committed and pushed

The user stopped the workers and the other session so the project can be handed off to a cloud session.
Repo: https://github.com/testX4201/olympiad-krillion (private, branch `main`).

State at this commit (typecheck clean, 75/75 tests):
- **Bank files written by the workers before they were stopped, NOT yet audited and NOT yet merged into
  `public/data/`** (run `python3 scripts/build_dataset.py` after auditing):
  - `triangle-center`: +3,699 from the Encyclopedia of Triangle Centers (53 -> 3,752), four files `centers-*.json`.
    The file names suggest it went up to X(73295). Check that the kept names are things a person would type, that
    the tiers are sensible (most should be `deep_cut`), and that fuzzy matching is still fast with this many.
  - `olympiad-contest`: +286 (80 -> 366). `camp-games`: +312 (103 -> 415).
  - Theorem prompts: harvest scripts exist in `data/bank/raw/theorems/` but **no answers were written**.
  - Tier labels: nothing written (that worker died). Still to do, for old and new answers.
- The workers were stopped mid-task, so they left no reports in `data/bank/reports/`; cubics, conics, lines/circles,
  books, techniques, lemmas were not reached.
- The other session added a computed number match mode (`src/engine/numbers.ts`, changes in `matcher.ts`,
  `types.ts`), presumably for prompts like "Write down a prime", and was working on the grading animation. Read the
  code to see how far each got; I have not reviewed it.
- Not in the repo (large or local): `render/out/`, `render/.venv/`, `data/bank/raw/` downloads, `node_modules/`,
  `_archive/`. A cloud session must re-download raw sources with the harvest scripts if it needs them.

On a cloud machine:
- Node is not at the Mac paths in `AGENTS.md`; use the VM's own node/npm (`npm ci`, then `npx tsc --noEmit`,
  `npx vitest run`, `npx vite build`). `./play` hard-codes the Mac node path; run
  `npx vite-node scripts/play.ts ...` instead.
- **Render:** the queue (`render/climb.py run`) is still running on the user's Mac and pushes the remaining Kaggle
  jobs itself. A cloud session can only check or collect them if it has the Kaggle token (secret); the Kaggle CLI
  would need installing (`pip install kaggle six`). Do not start a second queue: two queues would push duplicate jobs.
- **DeepSeek players:** `dsh` exists only on the Mac. With a DeepSeek API key as a secret, call the API directly
  (OpenAI-compatible, `https://api.deepseek.com`) from a small script that loops over `scripts/play.ts`.
- The `swe-worker` profile lives in the user's Mac config, not in the repo; whether SWE-2.1 Max is available and free
  for subagents in a cloud session is unknown. Ask the user before spawning workers there.

## Update 21:43 (from the second tab): corrections to the notes above

The second tab only inspected the project; it changed nothing except this section.

1. **"Everything stopped" (21:20 update) was not true at 21:36.** `harvest_subjects.py` (pid 42365, started 21:21) was
   still writing `data/bank/raw/theorems/subject_membership.json`, and worker scripts (`curation.py`,
   `harvest_centers.py`, `parse_mathworld.py`) were edited between 21:31 and 21:33. The old tab's workers may still be
   alive. Before relaunching a worker or changing anything under `data/bank/`, check whether files there are still
   changing (`find data/bank -type f -mmin -3`). Never have two writers on the same batch.
2. **21 paths are uncommitted since commit `3ac0a5e`** (which equals `origin/main`): new answer files in
   `data/bank/answers/` for `alg-theorem`, `combo-theorem`, `geo-theorem`, `named-inequality`, `nt-theorem` and
   `olympiad-book-author`, plus re-harvested triangle-center files under new names (`centers-01-x1-13446.json` to
   `centers-04-x43570-73295.json`; the four committed ones are deleted). None of it is audited or merged into
   `public/data/`. So the line "Theorem prompts: no answers were written" above is no longer true.
3. `python3 scripts/check_bank.py` ran to the end on those files at 21:34: duplicates of existing names, 31 aliases
   dropped because another answer owns them, 13 warnings for names with no form of at most 32 characters (all
   triangle centers).
4. **Render at 21:34:** `olympus-video-0` done (13.5 s/frame), `video-1` and `video-2` running, `video-3` and both
   stills jobs pending. The queue (pid 27005, under `caffeinate`) and the dev server on port 4185 (pid 27050) are alive.
5. `data/bank/tiers/` is empty; `data/bank/reports/` holds one file from 20:24 and no worker reports.
6. Typecheck and tests have not been run since the 21:19 commit (a run in the second tab was interrupted).
7. `rg` is not on PATH in the agent shell; use `grep` and `find`.
8. **Cloud handoff failed with "No git remote found"** because the tab was opened on `~/Documents/Devin`, which is not
   a git repository. Hand off only from a tab opened on the `olympiad-krillion` folder, and commit and push the
   uncommitted work first (ask the user before pushing).

## Update 22:22 (local session, after the cloud handoff)

- **All four local workers are finished or dead; none is running.** Final output is on `main`.
  Reports: `data/bank/reports/centers.md`, `culture.md`, `theorems.md`. The labels worker died with nothing written.
- **Mac render queue stopped at 22:18** so the cloud session can run it. `render/climb_state.json` was current at
  that moment: v0, v1 done; v2, v3 running on Kaggle; sa, sb pending. Only one queue may run at a time.
- **Bank totals after merge (unaudited, not built into `public/data`):** triangle-center 3,465; alg-theorem 731;
  geo-theorem 460; camp-games 415; olympiad-contest 366; nt-theorem 363; combo-theorem 312; olympiad-book-author 311;
  geo-config-lemma 237; named-inequality 233; proof-technique 219; cauchy-fe 44; geo-transformation 38;
  special-quadrilateral 37; geo-bash-method 33.
- **Lead's spot check, things to fix in the audit:**
  - triangle-center: 1,940 of 3,447 entries are parameter families (`Gibert(negative 24,7,32) Point`), real ETC names
    but not something a player types; the krillion tier is mostly `NNNth Tran Viet Hung-Lozada Center`.
  - theorems: every entry has a Wikipedia or MathWorld URL, none looked invented, but topics are misfiled and
    university-level: geo-theorem contains Krein-Milman, Principal Orbit Type, Kepler Conjecture; combo-theorem
    contains Josephus Problem and Leftover Hash Lemma. 85-95% of each file is tier `deep_cut`.
  - Not started by any worker: triangle-cubic, triangle-conic, triangle-line-circle.
- `scripts/check_bank.py` prints `data/bank/NOTICE.md` when that file exists (gitignored): the only way to reach a
  worker that is mid-run, since a running subagent cannot be messaged.
