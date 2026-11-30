#!/usr/bin/env python3
"""Round 2: harvest subject categories (not theorem categories). Title-filtering happens
later; here we just collect full membership. Also recurses the correct inequalities category.

Writes subject_membership.json: {category: {"pages": {title: pageid}, "subcats": [...], "tag": tag}}
"""
import json
import time
from pathlib import Path

from harvest_categories import fetch_category

HERE = Path(__file__).resolve().parent

SEEDS = [
    # inequalities: the real category, recursive
    ("Category:Inequalities (mathematics)", 2, "ineq"),
    # geometry subject categories
    ("Category:Euclidean plane geometry", 1, "geo"),
    ("Category:Triangle geometry", 1, "geo"),
    ("Category:Circle geometry", 1, "geo"),
    ("Category:Projective geometry", 1, "geo"),
    ("Category:Convex geometry", 1, "geo"),
    ("Category:Discrete geometry", 1, "geo"),
    ("Category:Polyhedra", 1, "geo"),
    ("Category:Polygons", 1, "geo"),
    ("Category:Quadrilaterals", 1, "geo"),
    ("Category:Conic sections", 1, "geo"),
    ("Category:Hyperbolic geometry", 1, "geo"),
    ("Category:Spherical geometry", 1, "geo"),
    ("Category:Euclidean solid geometry", 1, "geo"),
    ("Category:Inversive geometry", 1, "geo"),
    ("Category:Geometric constructions", 1, "geo"),
    ("Category:Classical geometry", 1, "geo"),
    ("Category:Trigonometry", 1, "geo"),
    # number theory subjects
    ("Category:Number theory", 1, "nt"),
    ("Category:Elementary number theory", 1, "nt"),
    ("Category:Additive number theory", 1, "nt"),
    ("Category:Analytic number theory", 1, "nt"),
    ("Category:Algebraic number theory", 1, "nt"),
    ("Category:Diophantine approximation", 1, "nt"),
    ("Category:Primality tests", 1, "nt"),
    ("Category:Integer sequences", 0, "ntskip"),
    # combinatorics subjects
    ("Category:Graph theory", 1, "combo"),
    ("Category:Extremal graph theory", 1, "combo"),
    ("Category:Ramsey theory", 1, "combo"),
    ("Category:Order theory", 1, "combo"),
    ("Category:Combinatorics", 1, "combo"),
    ("Category:Enumerative combinatorics", 1, "combo"),
    ("Category:Algebraic combinatorics", 1, "combo"),
    ("Category:Combinatorial game theory", 1, "combo"),
    ("Category:Design theory", 1, "combo"),
    ("Category:Matroid theory", 1, "combo"),
    # algebra subjects
    ("Category:Algebra", 1, "alg"),
    ("Category:Abstract algebra", 1, "alg"),
    ("Category:Group theory", 1, "alg"),
    ("Category:Linear algebra", 1, "alg"),
    ("Category:Polynomials", 1, "alg"),
    ("Category:Field theory", 1, "alg"),
    ("Category:Ring theory", 1, "alg"),
    ("Category:Commutative algebra", 1, "alg"),
    ("Category:Representation theory", 1, "alg"),
    ("Category:Galois theory", 1, "alg"),
    ("Category:Invariant theory", 1, "alg"),
    ("Category:Homological algebra", 1, "alg"),
    ("Category:Universal algebra", 1, "alg"),
    ("Category:Matrix theory", 1, "alg"),
]


def main():
    membership = {}
    cachef = HERE / "subject_membership.json"
    if cachef.exists():
        membership = json.load(open(cachef))
        print("loaded %d cached" % len(membership))
    done = set()

    def rec(cat, depth, tag):
        if cat in done or depth < 0:
            return
        done.add(cat)
        if cat in membership:
            print("%-50s (cached)" % cat)
        else:
            try:
                pages, subcats = fetch_category(cat)
            except Exception as e:
                print("FAIL", cat, e)
                return
            membership[cat] = {"pages": pages, "subcats": subcats, "tag": tag}
            print("%-50s %4d pages %3d subcats" % (cat, len(pages), len(subcats)))
            json.dump(membership, open(cachef, "w"), indent=1)
            time.sleep(1.5)
        if depth > 0:
            for sc in membership[cat]["subcats"]:
                rec(sc, depth - 1, tag)

    for cat, depth, tag in SEEDS:
        rec(cat, depth, tag)

    total = len({t for m in membership.values() for t in m["pages"]})
    print("\ntotal unique pages:", total)


if __name__ == "__main__":
    main()
