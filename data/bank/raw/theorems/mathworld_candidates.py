#!/usr/bin/env python3
"""Extract theorem-ish entries from the MathWorld sitemap, split CamelCase,
and cross-reference against the Wikipedia candidate pool.

Writes mathworld_entries.json: {slug: {"name": spaced name, "kind": suffix kind}}
"""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent

KINDS = ("Theorem", "Theorems", "Lemma", "Inequality", "Inequalities", "Formula", "Formulas",
         "Identity", "Identities", "Porism", "Law", "Laws", "Criterion", "Criteria", "Test",
         "Corollary", "Principle", "Rule", "Reciprocity", "Congruence", "Theoremof")
# kinds that make a valid answer (no conjecture/problem/paradox/algorithm/method/axiom)
KIND_RE = re.compile(r"(" + "|".join(KINDS) + r")$")
BAD_RE = re.compile(r"(Conjecture|Problem|Problems|Paradox|Algorithm|Method|Axiom|Postulate|"
                    r"Puzzle|Game|Constant|Function|Curve|Surface|Map|Transform|Matrix|"
                    r"Polynomial|Number|Sequence|Series|Triangle|Group|Graph|Equation)$")

CAMEL1 = re.compile(r"(.)([A-Z][a-z]+)")
CAMEL2 = re.compile(r"([a-z0-9])([A-Z])")


def camel_split(slug):
    s = CAMEL1.sub(r"\1 \2", slug)
    s = CAMEL2.sub(r"\1 \2", s)
    return s


def main():
    xml = open(HERE / "mathworld_sitemap.xml").read()
    urls = sorted(set(re.findall(r"<loc>https://mathworld\.wolfram\.com/([^<]+)\.html</loc>", xml)))
    out = {}
    for u in urls:
        if u.startswith(("topics/",)) or "/" in u:
            continue
        m = KIND_RE.search(u)
        if not m:
            continue
        kind = m.group(1)
        stem = u[: -len(kind)]
        if not stem:
            continue
        if BAD_RE.search(stem):
            # e.g. "XConjectureTheorem" is rare; mostly noise - skip
            pass
        out[u] = {"name": camel_split(u), "kind": kind}
    json.dump(out, open(HERE / "mathworld_entries.json", "w"), indent=1)
    print("mathworld theorem-ish entries:", len(out))
    kinds = {}
    for v in out.values():
        kinds[v["kind"]] = kinds.get(v["kind"], 0) + 1
    print(sorted(kinds.items(), key=lambda kv: -kv[1]))


if __name__ == "__main__":
    main()
