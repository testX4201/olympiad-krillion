# Worker report: `centers`

## Result

Expanded `triangle-center` with named entries harvested from Clark Kimberling's Encyclopedia of Triangle Centers (ETC).

- New files: `data/bank/answers/triangle-center/centers-01-x1-13446.json` through `centers-04-x43628-73295.json`
- Harvest script and audit: `data/bank/raw/centers/harvest_centers.py`, `centers_audit.json`, `centers_summary.json`
- ETC headings parsed: **73,362**
- Candidate named centers kept before internal duplicate removal: **3,500**
- Entries written: **3,447**
- Checker result after merging with the existing 53 answers: **3,412 added; 3,465 total**
- Tier totals after merge: plankton 4, too_clever 5, schooler 19, rare 111, deep_cut 3,241, krillion 85
- Written tier totals before merge: schooler 22, rare 113, deep_cut 3,230, krillion 82

Validation:

```text
python3 scripts/check_bank.py triangle-center --all
exit 0
answers before bank: 53   added by bank: 3412   total: 3465
no warnings section
```

Thus there are no malformed entries, no missing sources, no overlong details, and no entry lacking a <=32-character typeable form. The checker still reports 35 conceptual duplicates of existing answers (expected and useful for alias absorption) and 22 aliases owned by earlier answers. Those alias collisions are largely genuine overlaps with the pre-existing bank—for example Fermat/Torricelli versus first isogonic center, X(143), Jerabek, and van Lamoen—or ordinal forms owned by earlier entries. They do not prevent validation.

## Filtering policy

The harvest keeps real coined, eponymous, ordinal, star-named, and compact parameterised ETC names. Examples include Exeter-type classical names, ordinal Napoleon/isogonal families, named points such as the Fiftieth Polish Olympiad Point, star names (`Point Beid 17`), and explicit parameter families such as Gibert or Moses points.

It drops headings that are primarily construction recipes rather than names. Audit drop counts include:

- 54,165 headings containing an `X(n)` construction reference
- 12,379 opaque formula/notation headings
- 1,464 other construction recipes
- 996 `(name pending)` placeholders
- 301 descriptive center names over the assignment's 40-character borderline cutoff
- 186 circle-pole or circle-line intersection constructions
- 118 centers of similitude
- smaller groups of coordinate/projection/perspector constructions, repeated generic labels, Euler-coordinate formulas, arithmetic parameter expressions, generated circle configurations, imaginary foci, and X-number tuple cubic constructions

Two genuine names hidden in X-reference headings were preserved explicitly: Schoute Center X(187) and Congruent Parallelilians Point X(192).

## Significant design decision: minus signs and parameters

The game normaliser deletes punctuation, including `-` and `/`. Consequently raw ETC spellings such as `GIBERT(1,-1,1)` and `GIBERT(1,1,-1)` would normalize identically. To keep distinct centers distinct, canonical parameterised names render signs and numeric fractions in words, for example `Gibert(1,negative 1,1) Point` and `Moses-Euler Point (k = 2 over 3)`. Hidden compact aliases use an m-prefix notation such as `Gibert(1,m1,1)` where needed. This is an intentional machine-visibility adaptation, not an invented extra center name.

Algebraic parameters involving binary addition/subtraction were excluded as formulaic rather than compact names. Shinagawa-Euler coordinate-formula headings were likewise excluded.

## Details and aliases

Details begin `X(n). `, are at most 144 characters in the written files, and are extracted from the first concise explanatory ETC sentence when available (usually a named curve/line/incircle relation). When the ETC entry consists only of long incidence lists or algebraic transformations, the detail falls back to the factual statement that ETC lists the triangle center under the harvested name. This fallback affects 2,095 written entries; it is deliberately conservative rather than risking a false paraphrase.

Aliases include X(n)/Xn only for n <= 200, true parenthetical alternate names for the few genuine alternate-name headings, ordinal numeral/word variants, natural omission of final Point/Center, reordered short forms for center-of descriptions, and compact parameter forms.

## Source-data caveats

- Duplicate raw heading ids found: X(54980) within Part 28, X(66288) within Part 34, and X(78001) across the abnormal tiny Parts 40/41. The first occurrence was kept and duplicates are recorded in the audit.
- ETC ids are not continuous. Excluding the abnormal high placeholder X(78001), continuous substantive data appears to run through X(73364); X(54357) and X(67713) are absent within that range.
- Parts 38–42 are tiny/abnormal pages and did not contribute substantive ordinary entries.
- ETC itself contains misspellings and inconsistent typography (for example Miramoto/Miyamoto-like spellings and malformed punctuation in a few headings). Canonical names generally preserve the source spelling rather than silently correcting it.

## Existing-bank observations not changed by this worker

The pre-existing 53 answers include broad or nonstandard entries that absorb some more precise ETC answers or aliases: `Fermat Point` for first isogonic center X(13), `Isodynamic Point` for both X(15)/X(16), `Hofstadter Points` absorbing Hofstadter Zero/One concepts, the em-dash form `X(110) — Focus of the Kiepert Parabola`, and vague entries such as `Jerabek Center`, `Neuberg Center`, `Ursa Major/Minor Points`, and `Hatzipolakis Reflection Point` with `X(hat)` in its detail. These files were outside this worker's edit scope, so they were not repaired.

## Not completed

The Gibert cubic catalogue and the secondary expansions of `triangle-cubic`, `triangle-conic`, and `triangle-line-circle` were not started. The ETC filtering, normalization-collision design, and validation consumed the available worker time. Those prompts remain at their prior sizes.
