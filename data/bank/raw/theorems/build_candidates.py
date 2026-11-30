#!/usr/bin/env python3
"""Aggregate harvested titles into a candidate table with subject evidence.

Writes candidates.json:
  {title: {"cats": [category names], "tags": [tags], "sections": [list sections], "subject": best guess}}

Classification is refined in classify.py; this just merges evidence.
"""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent

TITLEISH = re.compile(
    r"\b(theorems?|lemmata?|lemmas?|porisms?|formulas?|formulae|identit(?:y|ies)|"
    r"inequalit(?:y|ies)|laws?|conjectures?|criteri(?:on|a)|tests?|corollar(?:y|ies)|"
    r"reciprocity|principle|problem|algorithm)\b", re.I)
BADTITLE = re.compile(r"^(list of|outline of|catalogue|category:|glossary)", re.I)

# list-of-theorems section -> subject (None = out of scope for these five prompts)
SECTION_SUBJECT = {
    "Combinatorics": "combo",
    "Order, lattices, ordered algebraic structures": "combo",
    "General algebraic systems": "alg",
    "Number theory": "nt",
    "Field theory and polynomials": "alg",
    "Commutative algebra": "alg",
    "Algebraic geometry": "alg",
    "Linear and multilinear algebra; matrix theory": "alg",
    "Associative rings and algebras": "alg",
    "Nonassociative rings and algebras": "alg",
    "Category theory and homological algebra": "alg",
    "K-theory": "alg",
    "Group theory and generalizations": "alg",
    "Geometry": "geo",
    "Convex and discrete geometry": "geo",
    "Differential geometry": "geo",
}

# theorem-category -> subject
def cat_subject(cat, tag):
    c = cat.lower()
    tag = (tag or "").replace("subj", "")
    if "inequalit" in c:
        return "ineq"
    if tag == "geo":
        if "algebraic geometry" in c or "complex geometry" in c:
            return "alg"   # algebraic/complex geometry reads as algebra to an olympiad player
        return "geo"
    if tag == "alggeo":
        return "alg"
    if tag == "diffgeo":
        return "geo"
    if tag in ("alg", "combo", "nt"):
        return tag
    # subject categories harvested with tag Xsubj carry their subject in the tag
    if tag in ("geo", "alg", "combo", "nt", "ineq"):
        return tag
    return None


def main():
    cand = {}
    cat_tags = {}   # category -> tag, from whichever membership file

    def add(title, cat=None, tag=None, section=None, kind=None):
        if not title or BADTITLE.match(title):
            return
        title = title.strip()
        e = cand.setdefault(title, {"cats": [], "tags": set(), "sections": [], "titleish": False})
        if cat and cat not in e["cats"]:
            e["cats"].append(cat)
        if cat and tag:
            cat_tags[cat] = tag
        if tag:
            e["tags"].add(tag)
        if section and section not in e["sections"]:
            e["sections"].append(section)

    # 1. theorem categories
    catm = json.load(open(HERE / "cat_membership.json"))
    for cat, x in catm.items():
        for t in x["pages"]:
            add(t, cat=cat, tag=x["tag"])

    # 2. subject categories: only theorem-ish titles
    if (HERE / "subject_membership.json").exists():
        subm = json.load(open(HERE / "subject_membership.json"))
        for cat, x in subm.items():
            for t in x["pages"]:
                if TITLEISH.search(t):
                    add(t, cat=cat, tag=x["tag"] + "subj")

    # 3. list pages
    lp = json.load(open(HERE / "list_pages_parsed.json"))
    for page, secs in lp.items():
        for sec, titles in secs.items():
            for t in titles:
                add(t, section=page + "::" + sec)

    # subject guess per candidate
    out = {}
    for t, e in sorted(cand.items()):
        votes = {}
        for cat in e["cats"]:
            tag = cat_tags.get(cat, "")
            s = cat_subject(cat, tag)
            if s:
                votes[s] = votes.get(s, 0) + 2   # category evidence weighs double
        for sec in e["sections"]:
            secname = sec.split("::", 1)[1]
            # lemmas list sections are like 'Algebra', 'Number theory' etc.
            s = SECTION_SUBJECT.get(secname)
            if s is None:
                low = secname.lower()
                if "number theory" in low:
                    s = "nt"
                elif "combinatorics" in low or "graph" in low or "order" in low:
                    s = "combo"
                elif "geometr" in low:
                    s = "geo"
                elif "algebra" in low or "group" in low or "linear" in low or "polynomial" in low or "field" in low:
                    s = "alg"
            if s:
                votes[s] = votes.get(s, 0) + 1
        e2 = dict(e)
        e2["tags"] = sorted(e["tags"])
        e2["votes"] = votes
        e2["subject"] = max(votes, key=votes.get) if votes else None
        e2["titleish"] = bool(TITLEISH.search(t))
        out[t] = e2

    json.dump(out, open(HERE / "candidates.json", "w"), indent=1)
    n = len(out)
    bysub = {}
    for e in out.values():
        bysub[e["subject"]] = bysub.get(e["subject"], 0) + 1
    print("candidates:", n)
    print("by subject:", bysub)
    print("with no subject:", sum(1 for e in out.values() if not e["subject"]))


if __name__ == "__main__":
    main()
