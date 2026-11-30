# Culture worker report

Stopped on the lead's 22:20 wrap-up instruction. I did not run `scripts/build_dataset.py` and did not edit `scripts/`, `src/`, or `public/`. Generation scripts and downloaded source snapshots are under `data/bank/raw/culture/`; answer overlays are under the assigned `data/bank/answers/<prompt-id>/culture-*.json` paths.

## Final checker-visible totals

| prompt | baseline | added | final | files |
|---|---:|---:|---:|---|
| `olympiad-contest` | 80 | 286 | 366 | 5 |
| `camp-games` | 103 | 312 | 415 | 5 |
| `olympiad-book-author` | 57 | 254 | 311 | 4 |
| `proof-technique` | 53 | 166 | 219 | 1 |
| `geo-config-lemma` | 58 | 179 | 237 | 1 |
| `geo-transformation` | 29 | 9 | 38 | 1 |
| `special-quadrilateral` | 30 | 7 | 37 | 1 |
| `geo-bash-method` | 19 | 14 | 33 | 1 |
| `cauchy-fe` | 38 | 6 | 44 | 1 |
| **total** | **467** | **1233** | **1700** | **20** |

Tier distributions after merge:

- `olympiad-contest`: plankton 7, too_clever 11, schooler 59, rare 77, deep_cut 200, krillion 12.
- `camp-games`: plankton 9, too_clever 8, schooler 68, rare 125, deep_cut 193, krillion 12.
- `olympiad-book-author`: plankton 5, too_clever 8, schooler 52, rare 105, deep_cut 137, krillion 4.
- `proof-technique`: plankton 6, too_clever 8, schooler 62, rare 67, deep_cut 72, krillion 4.
- `geo-config-lemma`: plankton 7, too_clever 14, schooler 56, rare 45, deep_cut 109, krillion 6.
- `geo-transformation`: plankton 5, too_clever 3, schooler 9, rare 10, deep_cut 9, krillion 2.
- `special-quadrilateral`: plankton 6, too_clever 4, schooler 6, rare 10, deep_cut 8, krillion 3.
- `geo-bash-method`: plankton 2, too_clever 2, schooler 13, rare 7, deep_cut 7, krillion 2.
- `cauchy-fe`: plankton 3, too_clever 3, schooler 10, rare 12, deep_cut 12, krillion 4.

The krillion-count notes remaining in `geo-transformation` and `geo-bash-method` were already caused mainly by baseline labeling and the naturally tiny denominators; I did not change baseline entries.

## What was added

### `olympiad-contest` — 286 added, final 366

Files:

- `culture-international.json` (51)
- `culture-national.json` (88)
- `culture-programs.json` (33)
- `culture-us-regional.json` (105)
- `culture-wiki-extra.json` (9)

Sources/harvests included Wikipedia's competition lists and categories, Wikipedia's IMO selection-process page, the US regional-contest list, Wikidata class `Q1572106`, the IMO-official country table, and targeted web searches for national contest names. Several official or federation names were checked individually (for example Rwanda/RMC/EAMO, Costa Rica/OLCOMA, and Chile/ONM). AoPS contest collections were not usable from the shell because Cloudflare returned 403/CAPTCHA; `r.jina.ai` received the same challenge. BoardGameGeek was irrelevant here but also blocked API access.

Caveats: coverage is broad rather than a certified one-per-IMO-country audit. Some very small/defunct/private or commercial contests were included and should be spot-checked if the game wants only olympiad culture rather than every mathematics competition. Entries especially worth audit are `Kapek Kenya Mathematical Olympiad`, `Olimpiada Matematike Kosovë-Shqipëri`, `Moi National Mathematics Contest`, and obscure US regional events.

### `camp-games` — 312 added, final 415

Files:

- `culture-abstract.json` (79)
- `culture-board.json` (70)
- `culture-cards.json` (79)
- `culture-party.json` (57)
- `culture-puzzles.json` (27)

Sources included Wikipedia lists of board games, abstract strategy games, chess variants, mancala games, card games, trick-taking and shedding games, and party games. `Poetry for Neanderthals` was independently confirmed as a real Exploding Kittens game by search results.

Caveat: all entries are real named games, but I did not collect direct camp-specific citations for each one. Inclusion is based on math-camp/board-game culture, portability, popularity, and suitability for camp play. Very obscure combinatorial games are intentionally deep cuts.

### `olympiad-book-author` — 254 added, final 311

Files:

- `culture-awesomemath-books.json` (59)
- `culture-books.json` (69 file entries; 68 merged as new)
- `culture-handouts.json` (63)
- `culture-authors.json` (64)

Sources included the live AwesomeMath/XYZ shop catalog (saved HTML), Yufei Zhao's olympiad page, Evan Chen's olympiad-articles page, the Awesome-Math-Olympiad and Olympiad-Math-Booklist repositories staged under raw, Mathematical Excalibur, Mathematical Reflections, and standard bibliographies. I cross-checked titles where possible but did not manually verify every author attribution on every catalog product.

Notable content includes the XYZ/AwesomeMath numbered series and compilation volumes, classic Soviet/Russian problem books, inequalities/number-theory/combinatorics/geometry texts, Putnam compilations, Zhao/Chen handouts, and olympiad authors/expositors.

Important baseline oddity: several person names are aliases of existing book entries, so adding the person as a separate canonical entity is impossible without editing the baseline or alias ownership. Examples include Arthur Engel under `Problem-Solving Strategies`, Paul Zeitz under `The Art and Craft of Problem Solving`, George Pólya under `How to Solve It`, Răzvan Gelca under `Putnam and Beyond`, and Pham Kim Hung under `Secrets in Inequalities`. Typing those names is already accepted, but the displayed entity is the book. Similar absorptions happened for `Problems in Plane and Solid Geometry` under `Vasile Prasolov` and `A<B` under `Kiran Kedlaya`.

One file-level duplicate was expected: `Topics in Functional Equations` merged into the catalog's third-edition entry. No warnings remain in the final checker output.

### `proof-technique` — 166 added, final 219

File: `culture-techniques.json` (178 entries before merge). Covers olympiad strategies across combinatorics, number theory, algebra/inequalities, functional equations, geometry, games, and analytic/probabilistic methods. Includes the user's expected culture canon such as SFFT, buffalo way, pqr/uvw/EV, SOS-Schur, Cauchy reverse technique, mixing variables, Hensel lifting, Zsigmondy, root flipping (merged into Vieta jumping), cyclotomic valuations, sign-reversing involutions, LGV, compression, coupling, transfer matrices, mass points, phantom points, projective degree arguments, and computational bashes.

Eleven candidates merged into baseline concepts (for example tangent-line method into `Tangent Line Trick`, mixing variables into `Smoothing`, SOS into `Sum of Squares`, root flipping into `Vieta Jumping`). Those spellings are retained as aliases where available. I corrected two initial quality issues before stopping: `Sem invariant` became `Semi-invariant` (then merged/collided), and the overly specific/incorrectly named `Rost's coupling argument` became the general `Coupling argument`.

Caveat: some high-end entries (container/regularity-adjacent methods, entropy compression, Chevalley-Warning, density increment) are university-flavored, but the baseline itself already included similarly advanced methods. I tiered them deep_cut/krillion rather than schooler.

### `geo-config-lemma` — 179 added, final 237

File: `culture-configurations.json` (184 entries before merge). Covers classical triangle/circle configurations, complete-quadrilateral geometry, arbelos and circle-chain configurations, triangle circles/ellipses/conics, projective tools, orthologic/pedal/polar structures, quadrilateral theorems, and computational geometry tools.

This includes the playtest misses explicitly flagged in the handoff: `Casey's theorem`, `Cross ratio`, `Miquel configuration`, `Pivot theorem`, `Reim's theorem`, and `Sondat's theorem`.

Five candidates merged into baseline concepts: insimilicenter/exsimilicenter, orthoptic/director circle, harmonic division/bundle, complete quadrangle/complete quadrilateral, and isoptic cubic/method. The `Complete quadrangle` merge is conceptually imperfect because a quadrangle is dual to, not identical with, a complete quadrilateral; acceptance is better, but display detail may be imprecise.

I reduced many initially krillion labels to deep_cut after the checker correctly noted overuse; final krillion count is 6 of 237.

### Small selective prompts

Files are each named `culture-selective.json`.

- `geo-transformation`: 11 candidates, 9 new, final 38. Additions include identity/direct/opposite isometries, parallel/oblique projection, sphere inversion, rotoreflection, and screw displacement. `Dilation` merged into `Homothety`; `Central projection` merged into `Perspectivity`.
- `special-quadrilateral`: 8 candidates, 7 new, final 37. Additions include oblong, crossed rectangle/square/trapezoid, equidiagonal/orthodiagonal/bicentric trapezoids. `Dart` merged into baseline `Concave Quadrilateral`; that baseline alias is too broad because not every concave quadrilateral is a dart, though typing "dart" is now accepted.
- `geo-bash-method`: 15 candidates, 14 new, final 33. This directly addresses the DeepSeek rejections in the handoff by adding sine rule, cosine rule, Ceva, Menelaus, power of a point, area/shoelace/determinant/circle-equation/slope/distance/dot-product/trilinear/barycentric computational methods. `Stewart bash` merged into baseline `Length Bash`.
- `cauchy-fe`: 8 candidates, 6 new, final 44. Genuine additions include polynomial growth, finite limits at ±infinity, Borel graph, co-countable continuity, and absolute continuity. `Concave` merged into `Convex` (reasonable up to negation but not literally identical), and `Locally integrable` merged into `Riemann integrable on an interval` (conceptually not identical; acceptance is improved but display detail is imprecise).

## Validation performed

Ran `python3 scripts/check_bank.py <prompt-id> --all` for every assigned prompt in the final pass. Final outputs had **no invalid entries and no typability warnings** for the assigned prompts. The only remaining checker notes were duplicate absorptions/alias ownership discussed above and baseline-driven krillion-count notes in `geo-transformation` and `geo-bash-method`.

A mistaken temporary copy under `data/data/` was created by a path bug in two build scripts and then removed; final answer files are in the correct `data/bank/answers/` locations.

## Not finished / limitations

1. No final dataset build was run, per worker instructions.
2. AoPS harvesting remains blocked by Cloudflare, so AoPS contest/book references were used only where independently visible in search results or copies.
3. I did not audit every one of the 1,233 merged additions line-by-line after the final merge; all passed schema/typability validation, but the obscure contest and catalog-product entries deserve spot-checking.
4. Camp-game inclusion is cultural inference rather than direct evidence of use at a specific camp.
5. The small theory sets received only selective additions, as requested; they were not forced to arbitrary numerical targets.
6. Tier ordering is approximate. A dedicated labels worker should still review borderline schooler/rare/deep_cut placements, especially in the large new contest/game/book banks.
