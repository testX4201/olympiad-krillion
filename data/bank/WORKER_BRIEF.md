# Brief for answer-bank workers

You are working on **Krillion: Math Olympiad**, a browser game in `/Users/grace/Documents/Devin/olympiad-krillion`.
The player gets an open-ended prompt ("Name a triangle center") and 25 seconds to type one answer. Any valid answer is
accepted; the rarer the answer, the more points. The game is only fun if a knowledgeable player's answer is accepted.

**Read `data/bank/USER_NOTES.md` first.** It is everything the user has said, verbatim. Her complaint that this work
answers: *"i tried naming some i know and it wasnt even accepted"*. Her target: several hundred to more than a thousand
accepted answers for open-ended prompts, several thousand for triangle centers. Prompts whose answer set is a fixed
real-world list (people, problems, host cities) stay the size they are.

## Where things are

- Current bank, built: `public/data/prompts.json` (list of prompts; each has `id`, `title`, `scopeNote`, `matchMode`,
  `stripSuffixes`, `answers[]` with `canonical`, `aliases`, `tier`, `detail`).
- Hand-written source of the original answers: `scripts/curated_prompts.py`, `scripts/extra_theory.py`. **Do not edit
  these, `scripts/build_dataset.py`, anything under `src/`, or `public/`.** Other workers are running at the same time.
- You write only inside the folders named in your task, under `data/bank/`.

## What you write

### New answers: `data/bank/answers/<prompt-id>/<your-batch-name>.json`

A JSON array. One object per answer:

```json
{"canonical": "Exeter Point", "tier": "rare", "detail": "X(22). Perspector of the circumcevian triangle of the centroid and the tangential triangle.",
 "aliases": ["X(22)", "X22"], "source": "ETC"}
```

- `canonical`: the name as a careful writer would print it. Title Case for named results.
- `detail`: one plain sentence saying what it is (shown to the player on reveal). At most 160 characters. It must be
  true. If you cannot say what the thing is, you do not know it well enough to add it.
- `aliases`: other spellings and names a player might type in 25 seconds: without the possessive, alternative
  transliterations, common abbreviations, the other name for the same result. Not needed for case, accents,
  punctuation, or a trailing word that is in the prompt's `stripSuffixes` (the matcher handles those, and accepts one
  or two typos). Every answer needs one form of at most 32 characters.
- `tier`: see the rubric below.
- `source`: where it comes from (a URL or a short name). Not shown in the game; it is how the answer gets audited.

### Tier corrections: `data/bank/tiers/<prompt-id>.json`

A JSON object mapping an existing answer's `canonical` (exactly as in `public/data/prompts.json`) to its corrected
tier: `{"Casey's Theorem": "schooler"}`. Only list answers whose tier you are changing.

### Your notes: `data/bank/reports/<your-batch-name>.md`

Sources you used, how many answers per prompt, anything you were unsure of and left out, anything you found wrong in
the existing bank.

## Rules for answers

1. **Real and checkable.** Every answer must be something that exists under that name in a source you can point to
   (Wikipedia, MathWorld, the Encyclopedia of Triangle Centers, an AoPS wiki page, a published handout, an official
   contest site). Never make up a name, and never add a name because it sounds plausible. A smaller true bank beats a
   bigger one with inventions in it. When you harvest from a list, keep the list's URL in `source`.
2. **It must answer the prompt.** A theorem prompt takes theorems, lemmas, laws, formulas and named identities, not
   definitions or objects. Read the prompt's `title` and `scopeNote`.
3. **One answer per thing.** Two names for the same result are one entry with an alias. Before adding, check the name
   and its aliases against what is already in the prompt (`python3 scripts/check_bank.py <prompt-id>` reports clashes).
4. **Breadth is wanted here, including advanced material.** The user asked for *prompts* that are accessible, not for a
   small answer set: a player who types a correct graduate-level theorem must still be accepted. Put such answers in
   the high tiers.
5. **Slang and meme prompts** (`oly-slang-degen`, `oly-memes-lore`) are fixed to the user's own guide. Do not add to
   them.
6. Use the shell for downloads (`curl -sL`, or Python `urllib`); other web tools may be unavailable to you. Save raw
   downloads under `data/bank/raw/<your-batch-name>/` so the harvest can be re-run and audited.

## Tier rubric

Tiers measure **how many olympiad-literate players would type this answer**, not how hard the mathematics is. Picture
1,000 people who have done olympiad training, each typing the first valid answer they think of.

| tier | label in game | points | who types it |
|---|---|---|---|
| `plankton` | Trivial | 10 | The first thing most people say. At most about 8 per prompt. |
| `too_clever` | Too Clever | 15 | The "obscure" answer everyone reaches for to look clever, so it is common: Ptolemy, Vieta jumping, LTE, Nagel point. About 5 to 15 per prompt. |
| `schooler` | Standard | 30 | In the standard handouts and books; a typical trained contestant knows it. |
| `rare` | Slick | 60 | Known to strong contestants or to people who specialise in that subject. |
| `deep_cut` | Shortlist #8 | 85 | Needs real digging: research-level, encyclopedia-only, or historical curiosities. |
| `krillion` | Special Prize | 100 | The most obscure answers that are still real and satisfying to see accepted. About 1 to 3 in every 100 answers, at least 3 per prompt. |

Ordering must make sense within a prompt: if A is more widely known than B, A must not score more than B. For large
harvested sets most answers will be `deep_cut`; that is expected.

## Check your work

`python3 scripts/check_bank.py <prompt-id>` validates your files for that prompt (format, tiers, clashes with existing
answers and with each other, missing short forms, empty details) and prints the tier counts. Fix everything it flags.
Do not run `scripts/build_dataset.py` yourself; the main agent rebuilds once all workers are done.

Finish with a short report: files written, answers per prompt, tier counts, and what you left out and why.

## Reporting

Only text you write in your reply reaches the main agent and the user; your reasoning does not. Put every result,
question and problem in your written report. If a follow-up message arrives, the first thing you write is the answer to
it, before any tool call.
