#!/usr/bin/env python3
"""Compress a Wikipedia intro extract into a one-sentence detail (<=160 chars).

The output is a draft: every detail still gets a review pass in review.py.
"""
import re

MAX = 160

FIELD_PREFIX = re.compile(
    r"^In (mathematics|math|geometry|algebra|number theory|combinatorics|graph theory|"
    r"the field of \w[\w ]*|Euclidean geometry|plane geometry|projective geometry|"
    r"convex geometry|discrete geometry|differential geometry|algebraic geometry|"
    r"elementary mathematics|analysis|real analysis|complex analysis|linear algebra|"
    r"group theory|ring theory|field theory|topology|probability theory|statistics|"
    r"additive combinatorics|extremal combinatorics|incidence geometry|order theory|"
    r"mathematical analysis|analytic number theory|algebraic number theory|"
    r"metric geometry|Riemannian geometry|hyperbolic geometry|convex analysis|"
    r"inversive geometry|spherical geometry|solid geometry|enumerative combinatorics|"
    r"matrix theory|representation theory|commutative algebra|homological algebra|"
    r"set theory|lattice theory|the theory of [\w ]+|Euclidean plane geometry|"
    r"affine geometry|finite geometry|arithmetical algebraic geometry|"
    r"algorithmic number theory|computational number theory|Diophantine approximation|"
    r"additive number theory|algebraic combinatorics|extremal graph theory|"
    r"Ramsey theory|design theory|coding theory|information theory|measure theory|"
    r"functional analysis|harmonic analysis|matrix analysis|numerical analysis|"
    r"elementary number theory|geometry of numbers|tropical geometry|integral geometry)"
    r"(,?( and|,)? [\w' ]{0,40})?,\s+", re.I)

NAMED_AFTER = re.compile(r",\s*(?:sometimes\s+)?(?:so\s+)?named after [^,.]{2,60},")
IS_A_THM = re.compile(
    r"^(?:the\s+)?[A-Z0-9][^,.]{0,80}?"

    r"(?:\s+theorem|\s+lemma|\s+inequality|\s+inequalities|\s+formula|\s+identity|\s+law|\s+porism|"
    r"\s+conjecture|\s+criterion|\s+test|\s+corollary|\s+principle|\s+rule|\s+problem)?"
    r"\s+(?:of\s+[\w ]{2,30}?)?"
    r"is an?\s+(?:\w[\w-]*\s+){0,4}?(?:theorem|lemma|result|inequality|formula|identity|corollary|proposition|statement|criterion|test|law|conjecture|porism|principle|rule|problem|relation|congruence|equation|recurrence|method|theorem and|characterization)\b"
    r"(?:\s+(?:that|which|in|of|for|about|on|concerning|relating|stating|used|attributed)\b)?", re.I)


def clean_spaces(s):
    return re.sub(r"\s+", " ", s).strip()


def drop_theorem_name(sent, title_core):
    """Remove the naming preamble when the result stays grammatical; otherwise keep it.
    'X's theorem (also called ...) states that S' -> 'S' when the head is clearly a naming head."""
    m = re.search(r"\b(?:states|says|implies|asserts|shows|proves|holds|predicts) that\b\s*", sent, re.I)
    if m and m.start() < 110:
        head = sent[:m.start()]
        # the head must look like 'X theorem/lemma/... (is) a ...' naming preamble, not content
        if re.search(r"(theorem|lemma|inequality|formula|identity|law|porism|corollary|result|criterion|test|principle|rule)", head, re.I):
            rest = sent[m.end():]
            if len(rest) > 24:
                return rest
    return sent


def first_sentence(text):
    """First sentence, but not naive about decimals/abbreviations."""
    m = re.search(r"(?<=[a-z0-9\)])\.\s+(?=[A-Z1-9(])", text)
    if m:
        return text[:m.start() + 1]
    return text


def compress_detail(title, extract):
    if not extract:
        return ""
    # take first sentence (or two if the first is tiny)
    s1 = first_sentence(extract)
    s = s1
    if len(s1) < 60 and len(extract) > len(s1) + 30:
        rest = extract[len(s1):].strip()
        s = clean_spaces(s1 + " " + first_sentence(rest))
    s = clean_spaces(s)
    # strip field prefix
    s = FIELD_PREFIX.sub("", s)
    s = NAMED_AFTER.sub(",", s)
    # drop "X theorem is a theorem in geometry which states that" naming preamble
    s = drop_theorem_name(s, title)
    # drop trailing period
    s = s.strip()
    if s.endswith("."):
        s = s[:-1]
    # cut trailing weak clauses if too long
    if len(s) > MAX:
        for cut in (" which ", " where ", "; ", ", and ", ", so ", ", hence ", ", thus ", ". "):
            i = s.find(cut, 60)
            if 0 < i < MAX - 5:
                s = s[:i]
                break
    if len(s) > MAX:
        # hard cut at last space before limit minus ellipsis
        i = s.rfind(" ", 60, MAX - 1)
        s = s[:i] if i > 0 else s[:MAX - 1]
        s = s.rstrip(" ,;:-") + "…"
    # never end on a dangling stopword
    stop = (" the", " of", " to", " in", " and", " or", " a", " an", " is", " are", " that",
            " which", " by", " for", " on", " with", " according", " if", " then", " when",
            " as", " at", " be", " been", " being", " it", " its", " their", " this", " these")
    changed = True
    while changed:
        changed = False
        for w in stop:
            if s.lower().endswith(w) or s.lower().endswith(w + "…"):
                s = s[: -len(w)].rstrip(" ,;:-")
                changed = True
    if len(s) > MAX:
        i = s.rfind(" ", 60, MAX - 1)
        s = (s[:i] if i > 0 else s[:MAX - 1]).rstrip(" ,;:-")
    # capitalize first letter
    if s and s[0].islower() and not s[0] == "x":
        s = s[0].upper() + s[1:]
    return s


if __name__ == "__main__":
    samples = [
        ("Isoperimetric theorem",
         "In mathematics, the isoperimetric inequality is a geometric inequality involving the square of the circumference of a closed curve in the plane and the area of a plane region it encloses, as well as its various generalizations."),
        ("Zsigmondy's theorem",
         "In number theory, Zsigmondy's theorem, named after Karl Zsigmondy, states that if a > b > 0 are coprime positive integers, then for any integer n ≥ 1, there is a prime number p (called a primitive prime divisor) that divides a^n − b^n and does not divide a^k − b^k for any positive integer k < n, with a few exceptions."),
        ("Pascal's theorem",
         "In projective geometry, Pascal's theorem (also known as the hexagrammum mysticum theorem) states that if six arbitrary points are chosen on a conic (which may be an ellipse, parabola or hyperbola in an appropriate affine plane) and joined by line segments in any order to form a hexagon, then the three pairs of opposite sides of the hexagon (extended if necessary) meet in three points which lie on a straight line, called the Pascal line of the hexagon."),
    ]
    for t, e in samples:
        print(t, "->", compress_detail(t, e))
        print()
