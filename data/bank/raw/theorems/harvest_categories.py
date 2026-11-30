#!/usr/bin/env python3
"""Recursively harvest Wikipedia category members for theorem categories.

Saves raw API JSON to wiki-cat/ and writes a flat membership map to cat_membership.json:
  {category: {"pages": {title: pageid}, "subcats": [titles]}}

Usage: python3 harvest_categories.py
"""
import json
import subprocess
import time
import urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "wiki-cat"
OUT.mkdir(exist_ok=True)

UA = "KrillionBankBuilder/0.1 (local research)"
API = "https://en.wikipedia.org/w/api.php"


def curl_get(url):
    """urllib's SSL is broken on this machine; curl works."""
    out = subprocess.run(["curl", "-sL", "-A", UA, url], capture_output=True, timeout=60)
    return out.stdout.decode("utf-8", "replace")

# seed categories: (category, max recursion depth, tag)
SEEDS = [
    # geometry
    ("Category:Theorems in geometry", 3, "geo"),
    ("Category:Theorems in plane geometry", 2, "geo"),
    ("Category:Theorems about triangles", 2, "geo"),
    ("Category:Theorems about circles", 2, "geo"),
    ("Category:Theorems about polygons", 2, "geo"),
    ("Category:Theorems in projective geometry", 2, "geo"),
    ("Category:Theorems in convex geometry", 2, "geo"),
    ("Category:Theorems in discrete geometry", 2, "geo"),
    ("Category:Theorems in algebraic geometry", 1, "alggeo"),
    ("Category:Theorems in differential geometry", 1, "diffgeo"),
    # algebra
    ("Category:Theorems in algebra", 2, "alg"),
    ("Category:Theorems about polynomials", 1, "alg"),
    ("Category:Theorems in group theory", 1, "alg"),
    ("Category:Theorems in linear algebra", 1, "alg"),
    ("Category:Theorems in ring theory", 1, "alg"),
    ("Category:Theorems in field theory", 1, "alg"),
    ("Category:Theorems in commutative algebra", 1, "alg"),
    ("Category:Theorems in representation theory", 1, "alg"),
    # combinatorics
    ("Category:Theorems in combinatorics", 2, "combo"),
    ("Category:Theorems in graph theory", 1, "combo"),
    ("Category:Theorems in order theory", 1, "combo"),
    ("Category:Theorems in extremal graph theory", 1, "combo"),
    # number theory
    ("Category:Theorems in number theory", 2, "nt"),
    ("Category:Theorems in analytic number theory", 1, "nt"),
    ("Category:Theorems in algebraic number theory", 1, "nt"),
    ("Category:Theorems in additive number theory", 1, "nt"),
    ("Category:Theorems in Diophantine approximation", 1, "nt"),
    # inequalities
    ("Category:Inequalities", 1, "ineq"),
    ("Category:Triangle inequalities", 1, "ineq"),
    # lemmas (cross-subject, classify later)
    ("Category:Lemmas", 1, "lemma"),
]


def api_get(params):
    q = dict(params, format="json", formatversion="2")
    url = API + "?" + urllib.parse.urlencode(q)
    for attempt in range(6):
        text = curl_get(url)
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            wait = 5 * (attempt + 1)
            print("   (retry in %ds: %s)" % (wait, url[:90]))
            time.sleep(wait)
    raise RuntimeError("could not fetch " + url)


def fetch_category(cat):
    """All members of one category (pages + subcats), following cmcontinue."""
    pages, subcats = {}, []
    cont = {}
    while True:
        data = api_get({
            "action": "query", "list": "categorymembers",
            "cmtitle": cat, "cmlimit": "500", **cont,
        })
        for m in data.get("query", {}).get("categorymembers", []):
            if m["ns"] == 0:
                pages[m["title"]] = m["pageid"]
            elif m["ns"] == 14:
                subcats.append(m["title"])
        if "continue" in data:
            cont = {"cmcontinue": data["continue"]["cmcontinue"]}
            time.sleep(0.3)
        else:
            break
    return pages, subcats


def main():
    membership = {}
    if (HERE / "cat_membership.json").exists():
        membership = json.load(open(HERE / "cat_membership.json"))
        print("loaded %d cached categories" % len(membership))
    done = set()

    def rec(cat, depth, tag):
        if cat in done or depth < 0:
            return
        done.add(cat)
        if cat in membership:
            print("%-55s (cached)" % cat)
            if depth > 0:
                for sc in membership[cat]["subcats"]:
                    low = sc.lower()
                    if "theorem" not in low and "lemma" not in low and "inequalit" not in low:
                        continue
                    rec(sc, depth - 1, tag)
            return
        try:
            pages, subcats = fetch_category(cat)
        except Exception as e:
            print("FAIL", cat, e)
            return
        membership[cat] = {"pages": pages, "subcats": subcats, "tag": tag, "depth": depth}
        print("%-55s %4d pages %3d subcats" % (cat, len(pages), len(subcats)))
        json.dump(membership, open(HERE / "cat_membership.json", "w"), indent=1)
        time.sleep(1.2)
        if depth > 0:
            for sc in subcats:
                # skip container categories that are not about theorems
                low = sc.lower()
                if "theorem" not in low and "lemma" not in low and "inequalit" not in low:
                    continue
                rec(sc, depth - 1, tag)

    for cat, depth, tag in SEEDS:
        rec(cat, depth, tag)

    json.dump(membership, open(HERE / "cat_membership.json", "w"), indent=1)
    total = len({t for m in membership.values() for t in m["pages"]})
    print("\ntotal unique pages:", total)


if __name__ == "__main__":
    main()
