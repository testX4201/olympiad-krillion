# Worker report: `theorems` batch

Prompts covered: **geo-theorem, alg-theorem, combo-theorem, nt-theorem, named-inequality**.

## Files written

Answer files (all validated with `python3 scripts/check_bank.py <prompt-id>`, all exit 0, no INVALID entries):

- `data/bank/answers/geo-theorem/theorems-wikipedia.json` (221) + `theorems-mathworld.json` (129)
- `data/bank/answers/alg-theorem/theorems-wikipedia.json` (500) + `theorems-mathworld.json` (158)
- `data/bank/answers/combo-theorem/theorems-wikipedia.json` (169) + `theorems-mathworld.json` (65)
- `data/bank/answers/nt-theorem/theorems-wikipedia.json` (196) + `theorems-mathworld.json` (86)
- `data/bank/answers/named-inequality/theorems-wikipedia.json` (142) + `theorems-mathworld.json` (48)

Raw harvest + scripts (re-runnable) in `data/bank/raw/theorems/`: category harvesters
(`harvest_categories.py`, `harvest_subjects.py`), extract fetcher (`fetch_extracts.py`), MathWorld
fetcher (`fetch_mathworld.py`, `fetch_mw_shard.sh`), parsers (`parse_lists.py`, `parse_mathworld.py`),
builders (`build_candidates.py`, `make_bank.py`, `make_mw_bank.py`), curation tables
(`curation.py`, `mw_curation.py`), ~3,000 cached Wikipedia extracts, ~1,300 MathWorld pages,
plus `review-*.txt` listings used for the manual review passes.

## Counts after merge (base bank + my files)

| prompt | before | added | total | tiers (plankton/too_clever/schooler/rare/deep_cut/krillion) |
|---|---|---|---|---|
| geo-theorem | 110 | 350 | **460** | 7 / 10 / 32 / 59 / 340 / 12 |
| alg-theorem | 73 | 658 | **731** | 5 / 10 / 23 / 49 / 640 / 4 |
| combo-theorem | 78 | 234 | **312** | 3 / 8 / 28 / 58 / 210 / 5 |
| nt-theorem | 81 | 282 | **363** | 6 / 7 / 25 / 56 / 266 / 3 |
| named-inequality | 43 | 190 | **233** | 4 / 5 / 14 / 25 / 177 / 8 |

Most harvested answers are `deep_cut` by design (encyclopedic material). schooler/rare promotions were
hand-placed per the rubric (how many olympiad-trained people would type it); krillion picks are the most
obscure-but-real entries (Qvist's theorem, Purser's theorem, praying eyes theorem, Tupper's self-referential
formula, Hobby–Rice, Li Shanlan identity, Vantieghem's theorem, BRS-inequality…).

## Sources

1. **Wikipedia** (API, raw JSON cached): theorem categories (Theorems in geometry/plane geometry/triangles/
   circles/polygons/projective/convex/discrete/algebraic/differential geometry, algebra, group/ring/field/
   linear algebra, combinatorics, graph theory, number theory…), Lemmas categories, Inequalities categories,
   ~280 subject categories (title-filtered to theorem-ish names), and the pages "List of theorems"
   (1,303 entries, subject-classified by section), "List of lemmas", "List of inequalities". Details are
   compressed from the articles' own intro extracts (`prop=extracts`), plus ~90 hand-written details for
   the visible tiers. Every entry's `source` is its Wikipedia article URL.
2. **MathWorld** (sitemap.xml — 18,003 entries, filtered to 1,571 theorem/lemma/formula/identity/inequality
   slugs; 1,304 pages fetched and cached). Classification from each page's `DC.Subject` meta path; details
   compressed from the entry text after the H1. Every entry's `source` is its MathWorld URL. This wave is
   what carries the triangle-geometry long tail (Bevan, Purser, Weill, Tweedie, Marion, Heptagon theorem,
   praying eyes, Steiner's porism, Hart, Gallucci, Hoehn, Kürschák, Mannheim, Léon Anne, Poncelet's coaxal…).

## Editorial decisions (documented rules)

- **One subject per result**, best-fit: algebraic number theory (class field theory, elliptic curves,
  reciprocity laws) → nt-theorem; algebraic/complex geometry → alg-theorem; geometry of numbers → nt-theorem;
  discrete/incidence geometry of a combinatorial flavor (Szemerédi–Trotter, Boolean Pythagorean triples) →
  combo-theorem. Algebraic topology / homotopy theory / category-theory machinery / functional analysis /
  measure theory were **excluded** as not answering any of the five prompts.
- **Inequalities**: analysis/probability/matrix inequalities → named-inequality only; geometric inequalities
  were left as they are in the base bank (already duplicated there); a handful of combinatorial ones
  (Ahlswede–Daykin, XYZ, Lubell–Yamamoto–Meshalkin) went to combo per existing precedent (Loomis–Whitney).
- **Excluded**: open conjectures (Collatz, Goldbach, abc, union-closed sets, Hadwiger…), disproven ones
  (Mertens, Keller, Borsuk, Hirsch, Euler's sum of powers), computational *problems* (TSP, graph isomorphism…),
  *algorithms* (Dijkstra, Buchberger, Berlekamp…), objects/definitions (curves, surfaces, rings, "Identity"),
  proof/book/person pages, physics items (Boyle's law, Bell's theorem, CHSH, Leggett–Garg).
- **Conjectures-turned-theorems included** per the brief: Kepler (Hales), Calabi (Yau), Willmore
  (Marques–Neves), Dodecahedral (Hales–McLaughlin), Serre's modularity, Milnor (Voevodsky), Dinitz,
  Heawood, Goldbach's weak conjecture (Helfgott), Oppenheim (Margulis), Catalan's — usually under their
  conjecture name since that is what people type.
- Primality tests and irreducibility criteria are included as theorem-backed named tests (precedent:
  Pépin's test already in base bank).

## What I did NOT finish / known gaps

1. **Geometry is at 460, short of the 500–1,500 target** (the other four prompts are in or near the
   "several hundred" range). The remaining gap is real-world scarcity, not lack of effort: Wikipedia's
   geometry-theorem universe is mostly exhausted (Euclidean/projective/convex/discrete + triangle geometry
   long tail via MathWorld). Getting to 500+ needs one more wave, and the material exists: (a) more
   MathWorld geometry entries skipped for thin auto-extracted details (~34 'no detail' skips, pages already
   cached in `data/bank/raw/theorems/mw-pages/`); (b) olympiad-culture lemmas not on Wikipedia
   (Spiral similarity lemma, mixture-of-9-point-circle facts…) which need published-handout sourcing;
   (c) wasan/sangaku named results. `review-geo-theorem.txt` and `mw-skips.txt` list everything skipped.
2. **Details for deep cuts are compressed Wikipedia/MathWorld sentences**, machine-trimmed to 160 chars.
   They are true but sometimes terse or end mid-thought; the ~90 visible-tier entries got hand-written
   details. A detail-polish pass over deep cuts would improve game feel but is not correctness-critical.
3. **Review depth**: every entry passed a title-level manual scan per subject plus extract-based
   verification, but I did not line-by-line proofread all ~1,700 details. Residual risk: a few object-ish
   pages may survive in deep_cut, and a few duplicate the same theorem under variant transliterations
   across the two waves (e.g. Aleksandrov/Alexandrov) — the merge drops clashes it can detect, but not all.
4. `named-inequality` could grow further from analysis (Gagliardo–Nirenberg etc. are in; more exist in
   Category:Inequalities subcategories I did not fully mine).
5. Krillion counts: geo 12/460 ≈ 2.6%, ineq 8/233 ≈ 3.4% — within checker tolerance but at the high end
   of the rubric; the labels worker may want to demote a few.
6. Left in `data/bank/raw/theorems/` for the next pass: `skips.txt`, `mw-skips.txt` (reason for every
   skipped candidate), `review-*.txt` (per-prompt listings), all raw downloads.
