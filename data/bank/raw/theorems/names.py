#!/usr/bin/env python3
"""Canonical-name and detail helpers shared by the builders."""
import html
import re

# lowercase particles inside multi-word names (de Bruijn, van der Waerden, von Neumann...)
PARTICLES = {"de", "der", "den", "van", "von", "del", "della", "di", "du", "des", "la", "le", "da", "ter", "ten", "al"}
# small words not capitalized mid-title
SMALL = {"a", "an", "and", "as", "at", "but", "by", "for", "in", "of", "on", "or", "the", "to", "with", "per"}
# suffix words of theorem-like names: capitalized in canonicals (the bank's style)
KIND_WORDS = {"theorem", "lemma", "porism", "formula", "formulae", "identity", "identities", "inequality",
              "inequalities", "law", "laws", "conjecture", "criterion", "criteria", "test", "corollary",
              "principle", "problem", "method", "rule", "transform", "theorems"}

ACRONYMS = {"CPCTC", "BEST", "AM", "GM", "HM", "QM", "LTE", "CRT", "FTA", "FLT", "PNT", "EGZ", "EKR", "KST",
            "LGV", "RSK", "WZ", "LLL", "VC", "MVT", "AT", "AF", "BG", "ABC", "PIE"}


def decode(t):
    return html.unescape(t).replace("–", "-").replace("—", "-").replace("−", "-").strip()


def strip_parens(t):
    """Remove trailing disambiguation parenthesis: 'X theorem (geometry)' -> 'X theorem'."""
    return re.sub(r"\s*\([^()]*\)\s*$", "", t).strip()


def cap_word(w, first):
    if not w:
        return w
    if w.upper() in ACRONYMS and w.isupper():
        return w
    low = w.lower()
    if not first and low in SMALL | PARTICLES:
        return low
    # keep internal capitals (McNugget) - capitalize first letter only
    return w[0].upper() + w[1:]


def title_case(name):
    """Title-case a theorem name the way the bank does: 'Carnot's theorem on distances' ->
    "Carnot's Theorem on Distances". Handles hyphenated parts word by word."""
    words = name.split(" ")
    out = []
    n = len(words)
    for i, w in enumerate(words):
        first = i == 0 or i == n - 1
        if not w:
            continue
        # hyphenated: treat each piece
        pieces = w.split("-")
        pc = []
        for j, p in enumerate(pieces):
            pc.append(cap_word(p, first or j > 0 or p.lower() in KIND_WORDS))
        w2 = "-".join(pc)
        low = w2.lower()
        if low in KIND_WORDS:
            w2 = w2[0].upper() + w2[1:]
        out.append(w2)
    s = " ".join(out)
    # fix possessive capitals: "Ceva'S" can not happen; but "'s" lowercased already fine
    return s


def canonicalize(title):
    """Wikipedia page title -> canonical answer name."""
    t = decode(title)
    t = strip_parens(t)
    t = re.sub(r"\s+", " ", t)
    return title_case(t)


if __name__ == "__main__":
    tests = [
        "Carnot's theorem (inradius, circumradius)",
        "Kővári–Sós–Turán theorem",
        "de Bruijn–Erdős theorem (incidence geometry)",
        "Angle bisector theorem",
        "15 and 290 theorems",
        "van der Waerden's theorem",
        "Beck's theorem (geometry)",
    ]
    for t in tests:
        print(t, "->", canonicalize(t))
