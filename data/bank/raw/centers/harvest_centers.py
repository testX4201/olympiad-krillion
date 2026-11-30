#!/usr/bin/env python3
"""Harvest named triangle centers from the downloaded Encyclopedia of Triangle Centers.

Run from the project root or from this directory.  Writes data/bank/answers/triangle-center/centers-*.json
and an audit file next to this script.  The raw ETC HTML files must already be in this directory.
"""
import html
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUTDIR = ROOT / "data" / "bank" / "answers" / "triangle-center"
CENTER_RE = re.compile(r'<h3 id="X(\d+)"[^>]*>(.*?)</h3>', re.I | re.S)

MINOR = {"of", "and", "the", "in", "on", "to", "at", "for", "wrt"}
PARTICLES = {"de", "van", "von", "der", "ten", "ter", "la", "le"}
ACRONYMS = {"abc", "hs", "etc", "pu", "qa", "i", "ii", "iii", "iv", "v", "vi"}
MIXED = {
    "mccay": "McCay", "macbeath": "MacBeath", "yff": "Yff", "dao": "Dao",
    "kjp": "Kjp", "grebe": "Grebe", "gergonne": "Gergonne",
}
ORD_WORD = {
    1: "First", 2: "Second", 3: "Third", 4: "Fourth", 5: "Fifth", 6: "Sixth", 7: "Seventh",
    8: "Eighth", 9: "Ninth", 10: "Tenth", 11: "Eleventh", 12: "Twelfth", 13: "Thirteenth",
    14: "Fourteenth", 15: "Fifteenth", 16: "Sixteenth", 17: "Seventeenth", 18: "Eighteenth",
    19: "Nineteenth", 20: "Twentieth",
}


def strip_tags(x):
    x = re.sub(r"<br\s*/?>", "\n", x, flags=re.I)
    x = re.sub(r"</p\s*>", "\n", x, flags=re.I)
    x = re.sub(r"<[^>]+>", " ", x)
    x = html.unescape(x).replace("\xa0", " ")
    return re.sub(r"\s+", " ", x).strip()


def heading_name(raw):
    t = strip_tags(raw)
    if "=" in t:
        t = t.split("=", 1)[1].strip()
    else:
        t = re.sub(r"^X\(\d+\s*(?:\)\s*)?\s*", "", t).strip()
    t = re.sub(r"\s+", " ", t).strip()
    # A few ETC headings have an unmatched final parenthesis.
    if t.endswith(")") and t.count("(") < t.count(")"):
        t = t[:-1].rstrip()
    return t


def parse_centers():
    centers = {}
    files = sorted(HERE.glob("ETC*.html"), key=lambda p: (p.name != "ETC.html", p.name))
    for fn in files:
        s = fn.read_text(encoding="utf-8", errors="replace")
        ms = list(CENTER_RE.finditer(s))
        for i, m in enumerate(ms):
            n = int(m.group(1))
            end = ms[i + 1].start() if i + 1 < len(ms) else len(s)
            name = heading_name(m.group(2))
            if n in centers:
                # The two copies of ETC.html's first block in some mirrors are identical; keep the first.
                continue
            centers[n] = {
                "n": n, "name": name, "section": s[m.end():end], "file": fn.name,
                "url": "https://faculty.evansville.edu/ck6/encyclopedia/" + fn.name,
            }
    return [centers[n] for n in sorted(centers)]


def xref_name(name):
    return bool(re.search(r"\bX\s*[\(\[]\s*\d+", name, re.I))


def math_visible_text(s):
    """Make signs and fractions visible to the game's alphanumeric normaliser.

    The matcher erases '-' and '/', so Gibert(1,-1,1) and Gibert(1,1,1) would otherwise collide.
    Inside mathematical parameter lists, write negative signs and fractions in words.  This is a
    faithful English rendering of the ETC label, and compact m-notation aliases are also supplied.
    """
    s = re.sub(r"(?<=\d)\s*/\s*(?=\d)", " over ", s)
    s = re.sub(r"\s*\*\s*", " ", s)
    # Unary minus at the start of a parenthesised/comma-separated quantity or after '='.
    s = re.sub(r"(?<=[(,=])\s*-\s*(?=\d)", " negative ", s)
    s = re.sub(r"(?<=[(,=])\s*-\s*(?=[EFS]\b)", " negative ", s)
    # Binary arithmetic in the small number of algebraic Gibert parameters.
    s = re.sub(r"(?<=[\d\)])\s*-\s*(?=\d)", " minus ", s)
    s = re.sub(r"(?<=[\d\)])\s*\+\s*(?=\d)", " plus ", s)
    return re.sub(r"\s+", " ", s).strip()


def cap_token(w, first=False):
    lw = w.lower()
    m = re.fullmatch(r"(\d+)(st|nd|rd|th)", lw)
    if m:
        num = int(m.group(1))
        suf = "th" if 10 <= num % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(num % 10, "th")
        return str(num) + suf
    if lw in ACRONYMS:
        return lw.upper()
    if lw in MIXED:
        return MIXED[lw]
    if lw == "sqrt":
        return "sqrt"
    if not first and lw in PARTICLES | MINOR:
        return lw
    if lw.startswith("mc") and len(lw) > 2:
        return "Mc" + lw[2:].capitalize()
    # Capitalise each hyphenated part while keeping the hyphen.
    if "-" in w:
        return "-".join(cap_token(part, first) if part else part for part in w.split("-"))
    return w[:1].upper() + w[1:].lower() if w else w


def title_case(name):
    s = math_visible_text(name)
    s = re.sub(r"\s*,\s*", ",", s)
    s = re.sub(r"\(\s+", "(", s)
    s = re.sub(r"\s+\)", ")", s)
    words = s.split(" ")
    out = []
    wi = 0
    for token in words:
        # Capitalise alphabetic pieces inside a token but leave digits and punctuation alone.
        def repl(m):
            nonlocal wi
            piece = m.group(0)
            first = wi == 0
            wi += 1
            return cap_token(piece, first)
        out.append(re.sub(r"[A-Za-zÀ-ÖØ-öø-ÿ]+(?:['’][A-Za-zÀ-ÖØ-öø-ÿ]+)?", repl, token))
    s = " ".join(out)
    # Mathematical sign words are lower-case inside parentheses.
    s = re.sub(r"\bNegative (?=\d|[EFS]\b)", "negative ", s)
    s = re.sub(r"\bMinus (?=\d)", "minus ", s)
    s = re.sub(r"\bPlus (?=\d)", "plus ", s)
    s = re.sub(r"\bOver (?=\d)", "over ", s)
    # Spacing conventions for named parameterised families.
    s = re.sub(r"\b(Gibert|Moses) \(", r"\1(", s)
    s = re.sub(r"\b(Gibert|Moses)\(", r"\1(", s)
    s = re.sub(r"\b(Point (?:Celaeno|Castor|Polaris|Capella|Pollux|Procyon|Propus))\(", r"\1(", s)
    if s.startswith("O-("):
        s = "o-(" + s[3:]
    # The tokeniser sees 1st as digits plus letters; normalise the ordinal suffix explicitly.
    def ord_repl(m):
        num = int(m.group(1))
        suf = "th" if 10 <= num % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(num % 10, "th")
        return str(num) + suf
    s = re.sub(r"\b(\d+)(?:St|Nd|Rd|Th)\b", ord_repl, s)
    # Mathematical convention keeps these particles lower-case even at the start of a name.
    s = re.sub(r"^(De|Van) (?=Longchamps|Lamoen\b)", lambda m: m.group(1).lower() + " ", s)
    return s


DESCRIPTIVE_START = re.compile(
    r"^(CENTER|CENTROID|CIRCUMCENTER|ORTHOCENTER|INCENTER|NINE-POINT CENTER|SYMMEDIAN POINT|"
    r"GERGONNE POINT|NAGEL POINT|MITTENPUNKT|FOCUS|VERTEX|1ST VERTEX|2ND VERTEX)\s+OF\s+", re.I)

RECIPE_PATTERNS = [
    r"\bOF THESE\b", r"\bWRT\b", r"\bORTHOLOGIC\b", r"\bORTHOLOGY\b", r"\bPARALOGIC\b",
    r"\bPARALLELOGIC\b", r"\bCYCLOLOGIC\b", r"\bEULEROLOGIC\b", r"\bPOLELOGIC\b", r"\bELLIPSOLOGIC\b",
    r"\bHOMOTHETOR\b", r"\bEQUICENTER\b", r"\bENDO-HOMOTHETIC\b", r"^HOMOTHETIC CENTER\b",
    r"\bPERSPECTOR OF\b", r"^CENTER OF (?:INVERSE )?SIMILITUDE\b", r"\bCEVAPOINT\b",
    r"^CROSSPOINT OF\b", r"^CROSSSUM OF\b", r"^CROSSDIFFERENCE OF\b", r"^CROSSHEXAGON\b",
    r"\bCONJUGATE OF\b", r"^(?:COMPLEMENT|ANTICOMPLEMENT|REFLECTION|ANTIPODE|MIDPOINT|INVERSE|ORTHOGONAL PROJECTION|PROJECTION|INTERCEPT|TOUCHPOINT)\s+(?:OF|IN)\b",
    r"\bINVERSE-IN-", r"\bINTERSECTION\b", r"\bINTERCEPT\b", r"^TRILINEAR\s+(?:POLE|PRODUCT|MULTIPLIER)\b",
    r"^BARYCENTRIC\s+(?:PRODUCT|MULTIPLIER)\b", r"^VERTEX\s+(?:PRODUCT|SQUARE)\b", r"^BICENTRIC\b",
    r"^TRIPOLE\b", r"^TRIPOLAR\b", r"^POLE OF\b", r"^PIVOT OF\b", r"^EIGENCENTER OF\b",
    r"^(?:SUM|DIFFERENCE) OF\b", r"^RADICAL\s+(?:CENTER|TRACE)\b", r"^SINGULAR FOCUS OF THE CUBIC\b",
    r"\bHARMONIC TRACE\b", r"^CENTER OF BISECTING CIRCLE\b", r"^CENTER OF OSCULATING CIRCLE\b",
    r"^CENTER OF LOCUS\b", r"^POINT AT INFINITY OF\b", r"\b[DE]?[IX]?NS?IMILICENTER\b", r"\bEXSIMILICENTER\b",
    r"^(?:ALTIMEDIAL|ANTI-ALTIMEDIAL|ADJUNCT ANTI-ALTIMEDIAL)\b", r"\bCOLLINEATION IMAGE\b",
]
RECIPE_RE = re.compile("|".join("(?:%s)" % p for p in RECIPE_PATTERNS), re.I)

OPAQUE_RE = re.compile(
    r"(?:^\d+/\d+\*?OG$|^BGF\(|^ATFF\(|^KS\(|^[GT]TX\(|^H\(\d+\)\s+ON\b|©|^P\(|"
    r"^POINT WITH EULER COORDINATES|^CENTER OF GPC\(|\bPU\(|\bCIR\(|\bCOM[\[\(]|\bCTR\d+|\bHEX\d+|"
    r"[∩ΨΛΩΓ{}:;]|^A,B,C\b)", re.I)

# The only useful true names hiding in otherwise X-numbered construction headings.
HIDDEN_X_NAMES = {
    187: ("Schoute Center", ["Schoute Point"]),
    192: ("Congruent Parallelilians Point", []),
}


def classify(c):
    n, name = c["n"], c["name"]
    u = re.sub(r"\s+", " ", name).strip().upper()
    if n in HIDDEN_X_NAMES:
        return True, "parenthetical eponymous name"
    if "PENDING" in u:
        return False, "name pending"
    if xref_name(name):
        return False, "contains an X(n) construction reference"
    if OPAQUE_RE.search(u):
        return False, "opaque formula or notation"
    if re.match(r"^(?:COEFFICIENT POINT|TETRAHEDRAL PROJECTION|PERSPECTOR\s*\()", u):
        return False, "coordinate, projection, or perspector construction"
    if re.match(r"^HOMOTHEITIC CENTER\b", u) or re.search(r"\bTRIANGLE [TU]\(", u):
        return False, "construction recipe"
    if re.match(r"^(?:SIMPEDAL POINT OF|GAMMA-CENTER OF SIMILITUDE\b)", u):
        return False, "generated triangle-relative construction"
    if "LOUD POINT OF THE" in u:
        return False, "X-number tuple construction on a cubic"
    if "-POLE OF " in u or "((" in u or re.search(r"^CENTER OF ELLIPSE \[", u):
        return False, "circle-pole or circle-line intersection construction"
    if u.startswith("SHINAGAWA-EULER POINT"):
        return False, "Euler-coordinate formula rather than a stable typeable name"
    if re.search(r"(?<=\d)\s*[-+]\s*(?=\d)", u):
        return False, "arithmetic parameter expression rather than a compact name"
    if re.match(r"^(?:EXTERNAL|INTERNAL) SEVEN CIRCLES POINT OF\b", u):
        return False, "generated circle-configuration construction"
    if re.match(r"^\d+(?:ST|ND|RD|TH) IMAGINARY FOCUS\b", u):
        return False, "imaginary focus, not an ordinary real triangle center"
    if "SIMILICENTER" in u:
        return False, "center-of-similitude construction"
    # Very short center-of-a-named-object descriptions are admitted by the assignment; long ones are not.
    if DESCRIPTIVE_START.match(u):
        if len(u) <= 40 and not re.search(r"\b(THESE|TRILINEAR SQUARE|BICEVIAN|GPC|HEX\d+)\b", u):
            return True, "short descriptive center name"
        return False, "descriptive name over 40 characters"
    if RECIPE_RE.search(u):
        return False, "construction recipe"
    if u == "ODD POINT":
        return False, "generic repeated class label, not a distinct center name"
    if re.search(r"\bWHERE\b", u):
        return False, "parameter definition rather than a stable name"
    if re.match(r"^\(?[PKU]\d*[\)+©]", u):
        return False, "bare symbolic label"
    return True, "coined, eponymous, ordinal, star, or parameterised ETC name"


def split_name_aliases(n, name):
    """Return (main uppercase name, parenthetical alternative names) for the few true alternate-name headings."""
    alts = []
    main = name
    if n in (6, 13, 364, 371):
        m = re.search(r"\s*\(([^()]*)\)\s*$", name)
        if m:
            main = name[:m.start()].strip()
            alts = [x.strip() for x in m.group(1).split(",") if x.strip()]
    if n in HIDDEN_X_NAMES:
        main, extra = HIDDEN_X_NAMES[n][0], HIDDEN_X_NAMES[n][1]
        return main.upper(), extra
    return main, [title_case(x) for x in alts]


def compact_spaces_inside_parens(s):
    out, depth = [], 0
    for ch in s:
        if ch == "(":
            depth += 1
        elif ch == ")" and depth:
            depth -= 1
        if ch == " " and depth:
            continue
        out.append(ch)
    return "".join(out)


def compact_math_alias(canon):
    s = re.sub(r"\s+(Point|Center|Perspector|Midpoint|Antipode)$", "", canon, flags=re.I)
    s = re.sub(r"negative\s+", "m", s, flags=re.I)
    s = re.sub(r"\s+over\s+", "/", s, flags=re.I)
    s = s.replace("sqrt(3)", "sqrt3").replace("sqrt(2)", "sqrt2")
    s = compact_spaces_inside_parens(s)
    s = re.sub(r"\s+\(", "(", s)
    return s


def ordinal_alias(canon):
    m = re.match(r"^(\d+)(st|nd|rd|th)\s+(.+)", canon)
    if not m:
        return None
    num = int(m.group(1))
    if num in ORD_WORD:
        return ORD_WORD[num] + " " + m.group(3)
    return None


GENERIC_ALIAS_WORDS = {
    "point", "center", "centre", "even", "odd", "centroid", "circumcenter", "orthocenter",
    "incenter", "perspector", "vertex", "focus", "congruent", "equal", "tetrahedral", "coefficient",
}


def descriptive_short_aliases(canon):
    """Natural re-orderings of 'centre-type of the named triangle/circle' labels."""
    out = []
    m = re.match(r"^Center of (?:the )?(.+?) (Circle|Circumcircle|Conic|Ellipse|Hyperbola)$", canon, re.I)
    if m:
        out.append(m.group(1) + " center")
        out.append(m.group(1) + " " + m.group(2).lower())
    m = re.match(r"^(Centroid|Circumcenter|Orthocenter|Incenter|Nine-Point Center|Symmedian Point|Gergonne Point|Nagel Point|Fermat Point|Feuerbach Point|Parry Point|Steiner Point|de Longchamps Point) of (?:the )?(.+? Triangle)$", canon, re.I)
    if m:
        kind, obj = m.group(1), m.group(2)
        out.append(obj + " " + kind)
        out.append(re.sub(r"\s+Triangle$", "", obj, flags=re.I) + " " + kind)
    m = re.match(r"^(Inner|Outer) Vertex of (.+? Triangle)$", canon, re.I)
    if m:
        out.append(re.sub(r"\s+Triangle$", "", m.group(2), flags=re.I) + " " + m.group(1) + " vertex")
    m = re.match(r"^(?:1st |2nd )?Vertex of (?:the )?(.+)$", canon, re.I)
    if m and len(canon) > 32:
        out.append(m.group(1) + " vertex")
    m = re.match(r"^(\d+(?:st|nd|rd|th)) (Real |Imaginary )?Focus of (?:the )?(.+)$", canon, re.I)
    if m:
        out.append((m.group(1) + " " + m.group(3) + " focus").replace("  ", " "))
    m = re.match(r"^(\d+(?:st|nd|rd|th)) Vertex of (?:the )?(.+)$", canon, re.I)
    if m:
        out.append(m.group(1) + " " + m.group(2) + " vertex")
    m = re.match(r"^(Inner|Outer) Vertex of (\d+(?:st|nd|rd|th)) Brocard Equilateral Triangle$", canon, re.I)
    if m:
        out.append(m.group(2) + " Brocard " + m.group(1).lower() + " vertex")
    m = re.match(r"^(\d+(?:st|nd|rd|th)) Hatzipolakis-Suppa Point on the Nine-Point Circle$", canon, re.I)
    if m:
        out.append(m.group(1) + " Hatzipolakis-Suppa NPC")
    m = re.match(r"^\(([^()]*)\) Brocard-Euler Point of Type (\d)$", canon, re.I)
    if m:
        prm = re.sub(r"negative\s+", "m", m.group(1), flags=re.I).replace(" ", "")
        out.append("Brocard-Euler(" + prm + ") type " + m.group(2))
    return [x for x in out if len(x) <= 32 and x.split()[0].lower() not in GENERIC_ALIAS_WORDS]


def compressed_alias(canon):
    """A surname-preserving shorthand used only when no ordinary form is short enough."""
    words = canon.split()
    if not words or canon.startswith("("):
        return None
    i = 0
    prefix = []
    if re.fullmatch(r"\d+(st|nd|rd|th)", words[0]):
        prefix.append(words[0])
        i = 1
    # Find the first non-generic, preferably eponymous/hyphenated token.
    while i < len(words) and words[i].strip("(),.").lower() in GENERIC_ALIAS_WORDS | {"of", "the", "and"}:
        i += 1
    if i >= len(words):
        return None
    key = words[i].strip("(),.")
    if key.lower() in {"de", "van", "tran", "garcía"} and i + 1 < len(words):
        key += " " + words[i + 1].strip("(),.")
    if key.lower() in GENERIC_ALIAS_WORDS or len(key) < 3:
        return None
    ans = " ".join(prefix + [key])
    # If there is room, keep the head noun as well; otherwise the context of the prompt supplies it.
    head = re.search(r"\b(Point|Center|Perspector|Midpoint|Antipode)\b", canon)
    if head and len(ans + " " + head.group(1)) <= 32:
        ans += " " + head.group(1)
    return ans if len(ans) >= 4 and ans.lower() != canon.lower() else None


def make_aliases(n, canon, supplied):
    aliases = []
    def add(x):
        if not x:
            return
        x = re.sub(r"\s+", " ", x).strip(" ,;.")
        if x and x.lower() != canon.lower() and x not in aliases:
            aliases.append(x)
    if n <= 200:
        add("X(%d)" % n)
        add("X%d" % n)
    for x in supplied:
        add(x)
    add(ordinal_alias(canon))
    if canon.startswith("Point "):
        rest = canon[6:]
        add(rest + " Point")
        add(rest)
    # In this prompt players may omit a trailing Point/Center.  Keep the alias only if it is
    # still a distinctive multiword, numerical, or hyphenated form—not a bare surname/category word.
    for suffix in ("Point", "Center"):
        stripped = re.sub(r"\s+" + suffix + r"$", "", canon, flags=re.I)
        if stripped != canon and (len(stripped.split()) > 1 or re.search(r"[\d()\-]", stripped)):
            add(stripped)
    if re.search(r"negative| over |sqrt|\(", canon, re.I):
        add(compact_math_alias(canon))
    for x in descriptive_short_aliases(canon):
        add(x)
    if len(canon) > 32 and canon.endswith(" Point"):
        add(canon[:-6] + " pt")
    m = re.match(r"^(\d+(?:st|nd|rd|th)) Hatzipolakis-Moses Trisector Triangles Perspector$", canon)
    if m:
        add(m.group(1) + " Hatzipolakis-Moses trisector")
    if canon == "Hung-Lozada-Hatzipolakis-Moses-Euler Point":
        add("Hung-Lozada-Hatzipolakis pt")
    if canon == "Hatzipolakis-Montesdeoca-Euler-Pedal Point":
        add("Hatzipolakis-Montesdeoca pt")
    m = re.match(r"^(\d+(?:st|nd|rd|th)) Hatzipolakis-García Capitán-Moses-Euler Point$", canon)
    if m:
        add(m.group(1) + " Hatzipolakis-García-Moses pt")
    # Only use compressed eponymous shorthand when every ordinary form is too long.
    if min(len(x) for x in [canon] + aliases) > 32:
        add(compressed_alias(canon))
    return aliases


def clean_para(p):
    p = re.sub(r"<br\s*/?>", " ", p, flags=re.I)
    p = re.sub(r"<[^>]+>", " ", p)
    p = html.unescape(p).replace("\xa0", " ")
    return re.sub(r"\s+", " ", p).strip()


def sentence_split(t):
    return [x.strip() for x in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9(])", t) if x.strip()]


def strip_attribution(s):
    s = re.sub(r"\s*\((?:Randy|Peter|Antreas|Angel|Tran|César|Cesar|Clark|Hyacinthos|euclid|See)[^)]*\)\.?\s*$", "", s, flags=re.I)
    return s.strip()


def detail_from_section(c, canon):
    n = c["n"]
    sec = c["section"]
    paras = [clean_para(x) for x in re.findall(r"<p[^>]*>(.*?)</p>", sec, re.I | re.S)]
    paras = [p for p in paras if p and not re.match(r"^(See\b|If you have\b|Contributed\b|Correction\b)", p, re.I)]
    xn = "X(%d)" % n
    # First look for concise explanatory sentences.
    for p in paras[:7]:
        for sent in sentence_split(p)[:5]:
            sent = strip_attribution(sent)
            if xn not in sent and not sent.endswith("concur in " + xn + "."):
                continue
            body = ""
            if re.match(re.escape(xn) + r"\s+lies on\s+", sent, re.I):
                obj = re.sub(re.escape(xn) + r"\s+lies on\s+", "", sent, flags=re.I).rstrip(".")
                obj = re.split(r"\s+and\s+(?:these|this)\s+lines?\b|\s+and\s+these\s+lines?\b", obj, flags=re.I)[0]
                obj = obj.strip(" ,;:")
                if obj and not re.match(r"^(?:these|this)\s+lines?\b", obj, re.I) and not re.match(r"^[\d{},\s]+$", obj):
                    body = "Lies on " + obj + "."
            elif re.match(re.escape(xn) + r"\s+is\s+", sent, re.I):
                rest = re.sub(re.escape(xn) + r"\s+is\s+", "", sent, flags=re.I).strip()
                if len(rest) <= 126 and not rest.startswith(("=", "the point of concurrence of the interior angle bisectors")):
                    body = rest[0].upper() + rest[1:]
                    if not body.endswith("."):
                        body += "."
            elif sent.endswith("concur in " + xn + ".") and len(sent) <= 128:
                body = sent[: -len("concur in " + xn + ".")].strip()
                if body:
                    body = "Concurrence point of " + body + "."
            if body:
                body = re.sub(r"\s+", " ", body).strip()
                if 12 <= len(body) <= 148 and not re.search(r"^Lies on (?:these|this) lines?", body, re.I):
                    detail = "X(%d). %s" % (n, body)
                    if len(detail) <= 160:
                        return detail
    # A frequent useful formulation in coordinate-only entries.
    alltext = clean_para(sec)
    m = re.search(re.escape(xn) + r"\s+lies on the (circumcircle|line at infinity|nine-point circle|Euler line|Brocard inellipse|Feuerbach hyperbola|HS Circle)\b", alltext, re.I)
    if m:
        return "X(%d). Lies on the %s." % (n, m.group(1))
    # Safe fallback: the name itself is the ETC heading for this center.
    short = canon if len(canon) <= 110 else canon[:107].rstrip() + "..."
    return "X(%d). ETC lists this triangle center as \"%s\"." % (n, short)


def ordinal_number(canon):
    m = re.match(r"^(\d+)(?:st|nd|rd|th)\b", canon)
    return int(m.group(1)) if m else 0


def tier_for(n, canon):
    # Encyclopaedia-only very high ordinal families are the natural special-prize tail.
    onum = ordinal_number(canon)
    if onum >= 90 and re.search(r"(Hatzipolakis-Moses-Euler|Tran Viet Hung-Lozada)", canon, re.I):
        return "krillion"
    if n >= 73000 or n in {4550, 40140, 72471, 72483, 73295}:
        return "krillion"
    if n <= 25:
        return "schooler"
    if n <= 700:
        return "rare"
    return "deep_cut"


def build():
    centers = parse_centers()
    kept, audit = [], []
    for c in centers:
        ok, reason = classify(c)
        if not ok:
            audit.append({"n": c["n"], "heading": c["name"], "kept": False, "reason": reason})
            continue
        main, supplied = split_name_aliases(c["n"], c["name"])
        canon = title_case(main)
        # Canonical spacing and punctuation cleanup.
        canon = re.sub(r"\s+", " ", canon).strip(" ,;")
        aliases = make_aliases(c["n"], canon, supplied)
        detail = detail_from_section(c, canon)
        kept.append({
            "n": c["n"], "canonical": canon, "tier": tier_for(c["n"], canon), "detail": detail,
            "aliases": aliases, "source": c["url"], "category": reason,
        })
        audit.append({"n": c["n"], "heading": c["name"], "kept": True, "reason": reason, "canonical": canon})

    # Remove exact duplicate canonicals before writing: repeated labels such as the Kepler I typo are not distinct answers.
    seen, unique = set(), []
    for e in kept:
        key = re.sub(r"[^a-z0-9]+", " ", e["canonical"].lower()).strip()
        if key in seen:
            for a in audit:
                if a.get("n") == e["n"]:
                    a["kept"] = False
                    a["reason"] = "duplicate canonical label after harvest normalisation"
            continue
        seen.add(key)
        unique.append(e)

    OUTDIR.mkdir(parents=True, exist_ok=True)
    for old in OUTDIR.glob("centers-*.json"):
        old.unlink()
    chunks = [unique[i:i + 1000] for i in range(0, len(unique), 1000)]
    for k, chunk in enumerate(chunks, 1):
        lo, hi = chunk[0]["n"], chunk[-1]["n"]
        out = []
        for e in chunk:
            q = {"canonical": e["canonical"], "tier": e["tier"], "detail": e["detail"], "aliases": e["aliases"], "source": e["source"]}
            out.append(q)
        fn = OUTDIR / ("centers-%02d-x%d-%d.json" % (k, lo, hi))
        fn.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (HERE / "centers_audit.json").write_text(json.dumps(audit, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    summary = {
        "parsed_centers": len(centers), "kept_before_duplicate_removal": len(kept), "written": len(unique),
        "dropped": len(centers) - len(unique), "files": len(chunks),
        "tiers": {t: sum(1 for e in unique if e["tier"] == t) for t in ["plankton", "too_clever", "schooler", "rare", "deep_cut", "krillion"]},
    }
    (HERE / "centers_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    build()
