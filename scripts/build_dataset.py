#!/usr/bin/env python3
"""Build the Krillion: Math Olympiad dataset.

Reads cached upstream data (IMO mirror + project-numina/olympiads) and
curated content, then writes public/data/{prompts,problem_lookup,meta}.json.
Run: python3 scripts/build_dataset.py
"""
import json, re, sys, unicodedata, difflib
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / ".cache"
OUT = ROOT / "public" / "data"
sys.path.insert(0, str(ROOT / "scripts"))
from curated_prompts import CURATED_PROMPTS
from extra_theory import THEORY_PROMPTS
import bank

TIERS = ["plankton", "too_clever", "schooler", "rare", "deep_cut", "krillion"]

def fold(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))

def norm(s):
    """Normalization shared with the game matcher."""
    s = fold(s).lower()
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()

def norm_text_math(s):
    """Normalization for comparing problem statements."""
    s = fold(s).lower()
    s = re.sub(r"\\[a-z]+", " ", s)  # latex commands
    s = re.sub(r"[^a-z0-9]+", "", s)
    return s

def load(p):
    return json.load(open(p))

# ---------------------------------------------------------------- load upstream
timeline = load(CACHE / "imo" / "timeline.json")
ind = load(CACHE / "imo" / "individual_results_by_year.json")
ctry = load(CACHE / "imo" / "country_results_by_year.json")
ystat = load(CACHE / "imo" / "year_statistics.json")

def load_jsonl(p):
    rows = []
    for line in open(p):
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows

# IMOSL 2006-2023 deduped
sl = {}
for y in range(2006, 2024):
    f = CACHE / "numina" / "IMO_SL" / f"en-IMO{y}SL.jsonl"
    for r in load_jsonl(f):
        key = (int(r["year"]), r["problem_label"])
        if key not in sl and r["problem"].strip():
            sl[key] = r
print(f"IMOSL deduped problems: {len(sl)}")

# IMO statements: compendium 1959-2004 + notes 2005-2025.
# NOTE: compendium rows are LONGLIST entries for most years; the rows that became
# actual IMO problems carry an inline ${}^{\mathrm{IMO}N}$ marker. Years without
# any markers (1959-1966, 1969) are the plain 6-problem sets keyed by label.
def imo_marker(problem):
    m = re.search(r"IMO\s*\}?\s*(\d)", problem[:250])
    return int(m.group(1)) if m else None

comp_rows = load_jsonl(CACHE / "numina" / "IMO" / "en-compendium.jsonl")
comp_by_year = {}
for r in comp_rows:
    comp_by_year.setdefault(int(r["year"]), []).append(r)
imo_rows = {}
n_marked = n_plain = 0
for y, rs in sorted(comp_by_year.items()):
    marked = [(r, imo_marker(r["problem"])) for r in rs]
    any_marked = [x for x in marked if x[1]]
    if any_marked:
        for r, mk in any_marked:
            key = (y, mk)
            if key not in imo_rows:
                r = dict(r); r["_marked"] = True
                imo_rows[key] = r
                n_marked += 1
    elif len(rs) <= 8:  # plain years: label == problem number
        for r in rs:
            key = (y, int(r["problem_label"]))
            if key not in imo_rows and r["problem"].strip():
                imo_rows[key] = r
                n_plain += 1
print(f"compendium: {n_marked} marked + {n_plain} plain IMO problems keyed")
for y in range(2005, 2026):
    f = CACHE / "numina" / "IMO" / f"en-IMO-{y}-notes.jsonl"
    if not f.exists():
        print(f"WARN missing {f}")
        continue
    for r in load_jsonl(f):
        key = (int(r["year"]), int(r["problem_label"]))
        if key not in imo_rows and r["problem"].strip():
            imo_rows[key] = r
print(f"IMO problems loaded: {len(imo_rows)}")

# USAMO: compendium 1972-2003 + notes 1996-2025 (dedupe, prefer compendium)
usamo_rows = {}
for r in load_jsonl(CACHE / "numina" / "USAMO" / "en-USAMO-1972-2003.jsonl"):
    key = (int(r["year"]), int(r["problem_label"]))
    if key not in usamo_rows and r["problem"].strip():
        usamo_rows[key] = r
for y in range(1996, 2026):
    f = CACHE / "numina" / "USAMO" / f"en-USAMO-{y}-notes.jsonl"
    if not f.exists():
        continue
    for r in load_jsonl(f):
        key = (int(r["year"]), int(r["problem_label"]))
        if key not in usamo_rows and r["problem"].strip():
            usamo_rows[key] = r
print(f"USAMO problems loaded: {len(usamo_rows)}")

# ---------------------------------------------------------------- helpers
def clean_statement(s):
    s = s.strip()
    s = re.sub(r"\s+", " ", s)
    # strip leading enumeration like "1. " or "G1. "
    s = re.sub(r"^\d+\.\s*", "", s)
    return s.strip()

PROPOSER_NAMES = {
    "netherlands": "NED", "japan": "JPN", "russia": "RUS", "belarus": "BLR",
    "ukraine": "UKR", "romania": "ROU", "bulgaria": "BUL", "poland": "POL",
    "france": "FRA", "germany": "GER", "greece": "GRE", "australia": "AUS",
    "canada": "CAN", "usa": "USA", "united states": "USA", "iran": "IRI",
    "korea": "KOR", "south korea": "KOR", "india": "IND", "vietnam": "VIE",
    "thailand": "THA", "taiwan": "TWN", "serbia": "SRB", "croatia": "CRO",
    "hungary": "HUN", "israel": "ISR", "italy": "ITA", "spain": "ESP",
    "turkey": "TUR", "brazil": "BRA", "mexico": "MEX", "colombia": "COL",
    "hong kong": "HKG", "singapore": "SGP", "belgium": "BEL", "austria": "AUT",
    "sweden": "SWE", "finland": "FIN", "norway": "NOR", "denmark": "DEN",
    "luxembourg": "LUX", "ireland": "IRL", "portugal": "POR", "armenia": "ARM",
    "georgia": "GEO", "estonia": "EST", "latvia": "LAT", "lithuania": "LTU",
    "czech republic": "CZE", "slovakia": "SVK", "slovenia": "SLO", "albania": "ALB",
    "south africa": "SAF", "new zealand": "NZL",
}

def proposer_of(row, year):
    """Extract 3-letter proposer country code if available."""
    sm = (row.get("metadata") or {}).get("solution_match", "") or ""
    m = re.search(r"proposed by[^(]*\(([A-Z]{3})\)", sm)
    if m:
        return m.group(1)
    m = re.search(r"proposed by[^,(]*,\s*([A-Z]{3})\b", sm)
    if m:
        return m.group(1)
    m = re.search(r"proposed by\s+([A-Za-z][A-Za-z ]+?)\s*$", sm.strip().split("\n")[0])
    if m:
        nm = m.group(1).strip().lower()
        if nm in PROPOSER_NAMES:
            return PROPOSER_NAMES[nm]
    m = re.search(r"\(([A-Z]{2,4})(?:\s|\))", row.get("problem", "")[:40])
    if m:
        return m.group(1)
    return None

def strip_prefix_junk(stmt):
    """Iteratively strip enumeration/proposer/section junk tokens from the start."""
    junk = [
        r"^\s*\d+\.\s*",                      # enumeration "13. "
        r"^\s*[A-Z]\d?\s+(?=\()",            # section label before proposer "C1 ("
        r"^\s*\([A-Z]{2,4}\s*\d*\)\s*",     # "(NET 1) "
        r"^\s*\([A-Z]{2,4}\)\s*",             # "(POL) "
        r"^\s*\$\s*",                          # stray "$ "
    ]
    for _ in range(6):
        before = stmt
        for pat in junk:
            stmt = re.sub(pat, "", stmt)
        if stmt == before:
            break
    stmt = re.sub(r"^\s*[\)\]]+\s*\$?\s*", "", stmt)
    stmt = re.sub(r"^\s*\$\s+", "", stmt)
    return stmt.strip()

def strip_marker(stmt):
    # remove ${}^{\mathrm{IMO}N}$ style inline markers (first 80 chars)
    head = stmt[:120]
    m = re.search(r"\$?\s*\{?\s*\}?\s*\^?\s*\{?\s*\\(?:mathrm|text|mathbf)\s*\{?\s*\}?\s*IMO\s*\}?\s*\d?\s*\}?\s*\}?", head)
    if m:
        stmt = stmt[:m.start()] + " " + stmt[m.end():]
        stmt = re.sub(r"^\s*\$\s*", "", stmt)
    stmt = re.sub(r"\\mathrm\{\s*~?\s*([A-Za-z])\s*\}\s*\$?", r"\1", stmt)
    return re.sub(r"\s+", " ", stmt).strip()

def strip_proposer(stmt):
    stmt = re.sub(r"^\(?[A-Z]{2,4}(?:\s+\d+)?\)?\s*", "", stmt).strip()
    stmt = re.sub(r"^\([A-Z]{2,4}\s*\d*\)\s*", "", stmt).strip()
    return stmt

# perfect solve counts per IMO problem
def perfect_solves(year, num):
    ys = ystat.get(str(year))
    if not ys:
        return None
    row = ys["problems"].get("Num( P# = 7 )")
    if not row:
        return None
    v = row.get(f"p{num}")
    return int(v) if v not in (None, "") else None

# individual results aggregated by participant
people = {}
for ys_, recs in ind.items():
    y = int(ys_)
    for r in recs:
        pid = r["participant_id"]
        if pid is None or r["name"] == "?":
            continue  # anonymous/unknown upstream records
        p = people.setdefault(pid, dict(name=r["name"], country=r["country"], cc=r["country_code"],
                                        years=[], g=0, s=0, b=0, hm=0, sp=0, perfect=[], ranks=[]))
        aw = r.get("award") or []
        p["years"].append(y)
        if "gold" in aw: p["g"] += 1
        if "silver" in aw: p["s"] += 1
        if "bronze" in aw: p["b"] += 1
        if "hm" in aw: p["hm"] += 1
        if "special" in aw: p["sp"] += 1
        if r.get("rank"):
            p["ranks"].append((y, r["rank"]))
        if y >= 1981:
            scores = [r.get(f"p{i}") or 0 for i in range(1, 7)]
            if r.get("total") == 42 and all(s_ == 7 for s_ in scores):
                p["perfect"].append(y)
for p in people.values():
    p["years"].sort()

def person_aliases(name):
    """Natural aliases: diacritic-folded, parenthetical-stripped, first+last."""
    out = set()
    base = name.strip()
    out.add(fold(base))
    noparen = re.sub(r"\([^)]*\)", "", base).strip()
    noparen = re.sub(r"\s+", " ", noparen)
    if noparen != base:
        out.add(noparen); out.add(fold(noparen))
    # if parenthetical is a nickname e.g. Zhuo Qun (Alex) Song -> Alex Song
    m = re.search(r"\(([^)]*)\)", base)
    if m:
        nick = m.group(1)
        rest = re.sub(r"\([^)]*\)", "", base).strip().split()
        if rest:
            out.add(nick + " " + rest[-1])
    toks = noparen.split()
    if len(toks) >= 2:
        out.add(toks[0] + " " + toks[-1])
        out.add(fold(toks[0] + " " + toks[-1]))
    # William Timothy (Tim) Gowers -> Tim Gowers
    if m and len(toks) >= 2:
        out.add(m.group(1) + " " + toks[-1])
    return sorted(a for a in out if norm(a) != norm(base) and len(a) > 2)

def medal_summary(p):
    parts = []
    if p["g"]: parts.append(f"{p['g']}G")
    if p["s"]: parts.append(f"{p['s']}S")
    if p["b"]: parts.append(f"{p['b']}B")
    if p["hm"]: parts.append(f"{p['hm']}HM")
    if p["sp"]: parts.append(f"{p['sp']}SP")
    yr = f"{p['years'][0]}\u2013{p['years'][-1]}" if len(p["years"]) > 1 else str(p["years"][0])
    s = f"{p['cc']} \u00b7 {' '.join(parts)} ({yr})"
    if p["perfect"]:
        s += f" \u00b7 42/42 in {', '.join(map(str, p['perfect']))}"
    return s

# ================================================================ build prompts
PROMPTS = []

def answer_keynorm(e):
    keys = {norm(e["canonical"])}
    for a in e.get("aliases", []):
        keys.add(norm(a))
    return keys

def disambiguate(answers):
    """Two distinct people can share a name; append (CC year) to canonical."""
    groups = {}
    for a in answers:
        groups.setdefault(a["canonical"], []).append(a)
    for canon, grp in groups.items():
        if len(grp) < 2:
            continue
        for a in grp:
            m = re.match(r"([A-Z]{2,4}) \u00b7", a.get("detail", "")) or re.match(r"([A-Z]{2,4}) ", a.get("detail", ""))
            cc = m.group(1) if m else ""
            ym = re.search(r"\((\d{4})", a.get("detail", ""))
            yy = ym.group(1) if ym else ""
            tag = " ".join(x for x in (cc, yy) if x)
            a["canonical"] = f"{canon} ({tag})" if tag else canon + " (II)"
    return answers

def finalize_prompt(p):
    """Assign ids, strip redundant aliases, dedupe check."""
    if p["matchMode"] == "person":
        p["answers"] = disambiguate(p["answers"])
    seen = {}
    answers = []
    for i, e in enumerate(p["answers"]):
        canon = e["canonical"]
        aliases = []
        for a in e.get("aliases", []):
            if norm(a) != norm(canon) and a not in aliases:
                aliases.append(a)
        keys = {norm(canon)} | {norm(a) for a in aliases}
        overlap = [k for k in keys if k in seen]
        if overlap:
            # drop colliding aliases; if canonical collides -> fatal
            if norm(canon) in seen:
                raise AssertionError(f"{p['id']}: canonical duplicate {canon!r} with answer #{seen[norm(canon)]}")
            aliases = [a for a in aliases if norm(a) not in seen]
            keys = {norm(canon)} | {norm(a) for a in aliases}
        for k in keys:
            seen[k] = i
        ans = dict(id=f"{p['id']}-a{i+1}", canonical=canon, tier=e["tier"])
        if aliases:
            ans["aliases"] = aliases
        if e.get("detail"):
            ans["detail"] = e["detail"]
        if e.get("statement"):
            ans["statement"] = e["statement"]
        if e.get("aopsQuery"):
            ans["aopsQuery"] = e["aopsQuery"]
        answers.append(ans)
    p["answers"] = answers
    return p

BANK_BASE = {}     # every prompt's answers before the data/bank overlay (check_bank.py compares against this)
BANK_LOG = {}

def add_prompt(p):
    BANK_BASE[p["id"]] = {"title": p["title"], "matchMode": p["matchMode"], "stripSuffixes": p.get("stripSuffixes", []),
                          "answers": [{"canonical": a["canonical"], "aliases": list(a.get("aliases", [])), "tier": a["tier"]}
                                      for a in p["answers"]]}
    st = bank.merge(p["id"], p["answers"])
    changed, unknown, bad = bank.apply_tiers(p["id"], p["answers"])
    if st["added"] or st["duplicates"] or st["invalid"] or changed or unknown or bad:
        BANK_LOG[p["id"]] = dict(st, tiers_changed=changed, tiers_unknown=unknown, tiers_bad=bad)
    PROMPTS.append(finalize_prompt(p))

# ---------------------------------------------------------------- curated
for cp in CURATED_PROMPTS + THEORY_PROMPTS:
    add_prompt(dict(cp, answers=[dict(a) for a in cp["answers"]]))
for cp in bank.new_prompts():
    add_prompt(cp)

# ---------------------------------------------------------------- imo-host-year
COUNTRY_ALIASES = {
    "United States of America": ["USA", "US", "United States", "America"],
    "Union of Soviet Socialist Republics": ["USSR", "Soviet Union", "CCCP", "Soviet"],
    "People's Republic of China": ["China", "PRC", "PR China"],
    "Russian Federation": ["Russia", "RUS"],
    "Republic of Korea": ["South Korea", "Korea", "ROK"],
    "Democratic People's Republic of Korea": ["North Korea", "DPRK"],
    "German Democratic Republic": ["East Germany", "GDR"],
    "Islamic Republic of Iran": ["Iran", "IRI"],
    "Türkiye": ["Turkey", "Turkiye"],
    "Commonwealth of Independent States": ["CIS"],
    "United States": ["USA", "US", "United States of America", "America"],
    "United Kingdom": ["UK", "Great Britain", "Britain", "England", "GB"],
    "Soviet Union": ["USSR", "Russia Soviet", "CCCP"],
    "Russia": ["Russian Federation", "RUS"],
    "China": ["PRC", "People's Republic of China"],
    "East Germany": ["GDR", "German Democratic Republic"],
    "West Germany": ["FRG", "Federal Republic of Germany"],
    "Germany": ["GER", "FRG Germany"],
    "South Korea": ["Korea", "Republic of Korea", "ROK"],
    "North Korea": ["DPRK", "Democratic People's Republic of Korea"],
    "Czech Republic": ["Czechia"],
    "Hong Kong": ["HK", "Hong Kong China"],
    "Netherlands": ["Holland"],
    "Republic of Korea": ["Korea", "South Korea", "ROK"],
    "Czechoslovakia": ["CZS"],
    "Yugoslavia": ["YUG"],
    "United Arab Emirates": ["UAE"],
    "Vietnam": ["Viet Nam"],
    "North Macedonia": ["Macedonia", "FYROM"],
    "Turkey": ["Turkiye", "Türkiye"],
}
# tier assignment by year per spec
def host_tier(year):
    if year in (2025, 2024, 2023, 1959, 2001): return "plankton"
    if year in (2020, 2021, 1988, 2019, 2016, 2022): return "too_clever"
    if year in (1987, 1979): return "krillion"
    if 2011 <= year <= 2018 or year in (1990, 2003, 1981, 2009): return "schooler"
    if 1991 <= year <= 2010: return "rare"
    return "deep_cut"

HOST_NOTES = {
    1987: "first IMO in Latin America & the Caribbean",
    1979: "first IMO held in Western Europe",
}
hosts = []
editions = [t for t in timeline if t["year"] <= 2025 and t["num_countries"]]
print(f"Completed IMOs (with data): {len(editions)}")
for t in sorted(editions, key=lambda x: -x["year"]):
    y, country, city = t["year"], t["country"], t["city"]
    aliases = []
    for cf in [country] + list(COUNTRY_ALIASES.get(country, [])):
        aliases.append(f"{y} {cf}")
        aliases.append(f"{cf} {y}")
    aliases += list(COUNTRY_ALIASES.get(country, []))
    det = f"IMO {y} (Edition {t['edition']}) \u00b7 {city} \u00b7 {t['num_countries']} countries, {t['contestants_all']} contestants"
    if y in HOST_NOTES:
        det += f" \u00b7 {HOST_NOTES[y]}"
    canon = f"{country} {y}"
    ans = dict(canonical=canon, tier=host_tier(y), detail=det, aliases=aliases)
    hosts.append(ans)
add_prompt(dict(
    id="imo-host-year", pack="imo_lore", dailySlot="imo_history", featuredClassic=True,
    title="Name an IMO host country and year",
    scopeNote="Completed IMOs (1959\u20132025). Format: e.g. 'Romania 1959' or '2024 UK'.",
    placeholder="e.g. Romania 1959", matchMode="host_year",
    sourceLabel="IMO Official Mirror (1959\u20132025)", answers=hosts))

# ---------------------------------------------------------------- gold medalists
LEGENDS = {  # canonical DB name -> tier, aliases
    "Terence Tao": "plankton", "Grigorij Perelman": "plankton", "Maryam Mirzakhani": "plankton",
    "Peter Scholze": "plankton", "William Timothy (Tim) Gowers": "plankton",
    "Richard Ewen Borcherds": "plankton", "Ng\u00f4 B\u00e0o Ch\u00e2u": "plankton",
    "Artur \u00c1vila Cordeiro de Melo": "plankton", "Stanislav Smirnov": "plankton",
    "Vladimir Drinfeld": "plankton", "Jean Christophe Yoccoz": "plankton",
    "Vincent Lafforgue": "plankton", "L\u00e1szl\u00f3 Lov\u00e1sz": "plankton", "B\u00e9la Bollob\u00e1s": "plankton",
    "Zhuo Qun (Alex) Song": "too_clever", "Reid Barton": "too_clever", "Christian Reiher": "too_clever",
    "Lisa Sauermann": "too_clever", "Luke Robitaille": "too_clever", "Teodor von Burg": "too_clever",
    "Ciprian Manolescu": "too_clever", "Iurie Boreico": "too_clever", "Gabriel Carroll": "too_clever",
    "Alex Chui": "too_clever", "Haojia Shi": "too_clever", "Derek Liu": "too_clever",
    "Allen Liu": "too_clever", "Tiankai Liu": "too_clever", "Vladimir Barzov": "too_clever",
    "Oleg Gol'berg": "too_clever", "Noam Elkies": "too_clever", "Kiran Kedlaya": "too_clever",
    "Ravi Vakil": "too_clever",
    "Kevin Mark Buzzard": "too_clever", "L\u00e1szl\u00f3 Babai": "too_clever", "Yufei Zhao": "too_clever",
}
EXTRA_ALIASES = {
    "Grigorij Perelman": ["Grigori Perelman", "Perelman", "Grisha Perelman"],
    "William Timothy (Tim) Gowers": ["Tim Gowers", "Timothy Gowers", "Gowers"],
    "Richard Ewen Borcherds": ["Richard Borcherds", "Borcherds"],
    "Jean Christophe Yoccoz": ["Jean-Christophe Yoccoz", "Yoccoz"],
    "Vincent Lafforgue": ["V. Lafforgue", "Lafforgue"],
    "Artur \u00c1vila Cordeiro de Melo": ["Artur Avila", "Avila", "Artur \u00c1vila"],
    "Zhuo Qun (Alex) Song": ["Alex Song", "Zhuo Qun Song"],
    "Kevin Mark Buzzard": ["Kevin Buzzard", "Buzzard"],
    "L\u00e1szl\u00f3 Babai": ["Laszlo Babai", "Babai"],
}
LEGEND_NOTES = {
    "Terence Tao": "Youngest-ever IMO gold medalist (age 12); Fields Medal 2006",
    "Grigorij Perelman": "Perfect 42/42 in 1982; later proved the Poincar\u00e9 conjecture",
    "Maryam Mirzakhani": "42/42 in 1995; first female Fields Medalist (2014)",
    "Peter Scholze": "Fields Medal 2018",
    "William Timothy (Tim) Gowers": "Fields Medal 1998",
    "Richard Ewen Borcherds": "Fields Medal 1998",
    "Ng\u00f4 B\u00e0o Ch\u00e2u": "Fields Medal 2010",
    "Artur \u00c1vila Cordeiro de Melo": "Fields Medal 2014",
    "Stanislav Smirnov": "Fields Medal 2010",
    "Vladimir Drinfeld": "Fields Medal 1990",
    "Jean Christophe Yoccoz": "Fields Medal 1994",
    "Vincent Lafforgue": "Fields Medal 2002",
    "Zhuo Qun (Alex) Song": "Most decorated IMO contestant ever \u00b7 5 golds + bronze, perfect 42 in 2015",
    "Lisa Sauermann": "Perfect 42/42 in 2008",
    "Ciprian Manolescu": "Perfect 42/42 in all three of his IMOs \u2014 the only three-time perfect scorer",
    "Christian Reiher": "Solved the legendary IMO 1988 P6 as a contestant",
    "Kevin Mark Buzzard": "Imperial College professor & Lean Xena Project leader",
    "L\u00e1szl\u00f3 Babai": "G\u00f6del Prize laureate; quasipolynomial graph isomorphism algorithm",
    "Yufei Zhao": "MIT professor, US IMO coach & Graph Theory and Additive Combinatorics author",
}
golds = {pid: p for pid, p in people.items() if p["g"] >= 1}
print(f"Unique gold medalists: {len(golds)}")
name_to_pid = {}
for pid, p in golds.items():
    name_to_pid.setdefault(norm(p["name"]), pid)

MAJOR = {"CHN","USA","RUS","KOR","ROU","HUN","UNK","VNM","IRN","JPN","GER","POL","UKR","TWN","SGP","CAN","AUS","IND","THA","PRK","URS","BUL"}

# country gold totals for krillion gem picking
country_golds = {}
for pid, p in golds.items():
    for y in p["years"]:
        pass
    country_golds[p["cc"]] = country_golds.get(p["cc"], 0) + p["g"]

# krillion gems: gold medalists from countries with very few total golds, oldest first
gem_candidates = []
for pid, p in golds.items():
    if country_golds.get(p["cc"], 99) <= 2 and p["g"] >= 1:
        gem_candidates.append((min(p["years"]), pid))
gem_candidates.sort()
KRILLION_GEMS = [pid for _, pid in gem_candidates[:5]]
# fallback guarantee 5 distinct
krillion_names = [people[pid]["name"] for pid in KRILLION_GEMS]
print("Krillion gold gems:", krillion_names)

gold_answers = []
legend_hit = []
for pid, p in sorted(golds.items(), key=lambda kv: (-kv[1]["g"], kv[1]["years"][0])):
    nm = p["name"]
    det = medal_summary(p)
    if nm in LEGEND_NOTES:
        det += f" \u00b7 {LEGEND_NOTES[nm]}"
    aliases = person_aliases(nm) + EXTRA_ALIASES.get(nm, [])
    if nm in LEGENDS:
        tier = LEGENDS[nm]
        legend_hit.append(nm)
    elif pid in KRILLION_GEMS:
        tier = "krillion"
        det += f" \u00b7 one of {p['country']}'s very few IMO gold medalists"
    elif p["g"] >= 2 or p["perfect"]:
        tier = "schooler"
    elif max(p["years"]) >= 2005 and p["cc"] in MAJOR:
        tier = "rare"
    else:
        tier = "deep_cut"
    gold_answers.append(dict(canonical=nm, tier=tier, detail=det, aliases=aliases))
missing = [n for n in LEGENDS if n not in legend_hit]
if missing:
    raise AssertionError(f"Legend names not found in gold DB: {missing}")
add_prompt(dict(
    id="imo-gold-medalist", pack="imo_lore", dailySlot="imo_people", featuredClassic=True,
    title="Name an IMO Gold Medalist",
    scopeNote="Any of the 1,512 unique IMO gold medalists, 1959\u20132025. Type their name.",
    placeholder="e.g. Terence Tao", matchMode="person",
    sourceLabel="IMO Official Mirror (1959\u20132025)", answers=gold_answers))

# ---------------------------------------------------------------- perfect scorers
perfect_answers = []
nperfect = 0
for pid, p in sorted(people.items(), key=lambda kv: kv[1]["years"][0]):
    if not p["perfect"]:
        continue
    nperfect += 1
    det = medal_summary(p)
    y0 = min(p["perfect"])
    tier = "rare" if y0 >= 2005 else "deep_cut"
    if p["name"] in LEGENDS:
        tier = "plankton" if LEGENDS[p["name"]] == "plankton" else "too_clever"
    if len(p["perfect"]) >= 2:
        tier = "too_clever" if tier in ("rare", "deep_cut") else tier
    perfect_answers.append(dict(canonical=p["name"], tier=tier, detail=det, aliases=person_aliases(p["name"])))
# ensure krillion + plankton coverage for perfect scorers
tiers_present = {a["tier"] for a in perfect_answers}
print(f"Perfect scorers: {nperfect}, tiers: {sorted(tiers_present)}")
# force tier coverage deterministically: assign earliest perfect scorers to schooler/krillion
ps_sorted = sorted([a for a in perfect_answers], key=lambda a: a["canonical"])
# pick: earliest year perfect scorer as krillion gem
earliest = None
for pid, p in sorted(people.items(), key=lambda kv: kv[1]["years"][0]):
    if p["perfect"]:
        earliest = p["name"]; break
for a in perfect_answers:
    if a["canonical"] == "Ciprian Manolescu":
        a["tier"] = "plankton"
    elif a["canonical"] == earliest and a["tier"] in ("deep_cut", "rare"):
        a["tier"] = "krillion"
        a["detail"] += " \u00b7 the first 42/42 of the modern era"
# coverage fix: ensure schooler exists
if not any(a["tier"] == "schooler" for a in perfect_answers):
    cnt = 0
    for a in perfect_answers:
        if a["tier"] in ("rare", "deep_cut") and cnt < 40:
            a["tier"] = "schooler"; cnt += 1
add_prompt(dict(
    id="imo-perfect-scorer", pack="imo_lore", dailySlot="imo_people",
    title="Name an IMO 42/42 perfect scorer",
    scopeNote="Contestants who scored a perfect 42/42 at the IMO (1981\u20132025 scoring era).",
    placeholder="e.g. Ciprian Manolescu", matchMode="person",
    sourceLabel="IMO Official Mirror (1959\u20132025)", answers=perfect_answers))

# ---------------------------------------------------------------- multi gold
mg_answers = []
for pid, p in sorted(people.items(), key=lambda kv: (-kv[1]["g"], kv[1]["years"][0])):
    if p["g"] < 2:
        continue
    det = medal_summary(p)
    if p["g"] >= 4:
        tier = "too_clever"
    elif p["g"] == 3:
        tier = "schooler"
    elif max(p["years"]) >= 2010:
        tier = "rare"
    else:
        tier = "deep_cut"
    mg_answers.append(dict(canonical=p["name"], tier=tier, detail=det, aliases=person_aliases(p["name"])))
# ensure krillion: oldest 2x gold medalist
mg_sorted = sorted([(p["years"][0], pid) for pid, p in people.items() if p["g"] >= 2 and p["name"] not in LEGENDS])
if mg_sorted:
    first_pid = mg_sorted[0][1]
    for a in mg_answers:
        if a["canonical"] == people[first_pid]["name"]:
            a["tier"] = "krillion"
            a["detail"] += " \u00b7 among the earliest repeat gold medalists in IMO history"
# ensure plankton exists: use legends already in list (Tao is 1G only). Zhuo Qun Song 5G is too_clever; make the 5-gold record holder plankton
for a in mg_answers:
    if a["canonical"] == "Zhuo Qun (Alex) Song":
        a["tier"] = "plankton"
        a["detail"] += " \u00b7 record 5 IMO gold medals"
print(f"Multi-gold answers: {len(mg_answers)}, tiers: {sorted({a['tier'] for a in mg_answers})}")
add_prompt(dict(
    id="imo-multi-gold", pack="imo_lore", dailySlot="imo_people",
    title="Name a multi-time IMO Gold Medalist (2+ Golds)",
    scopeNote="Contestants with at least two IMO gold medals.",
    placeholder="e.g. Reid Barton", matchMode="person",
    sourceLabel="IMO Official Mirror (1959\u20132025)", answers=mg_answers))

# ---------------------------------------------------------------- special prize
sp_answers = []
sp_list = [(pid, p) for pid, p in people.items() if p["sp"] > 0]
sp_list.sort(key=lambda kv: kv[1]["years"][0])
for idx, (pid, p) in enumerate(sp_list):
    det = medal_summary(p) + " \u00b7 IMO Special Prize for an outstanding solution"
    tier = "deep_cut"
    if idx < 8:
        tier = "rare"
    sp_answers.append(dict(canonical=p["name"], tier=tier, detail=det, aliases=person_aliases(p["name"])))
# tier coverage: special prize list is small; famous names high, rest spread
if sp_answers:
    sp_answers[0]["tier"] = "krillion"
    sp_answers[0]["detail"] += " \u00b7 one of the first IMO special prizes ever awarded"
    SP_FAME_P = ("L\u00e1szl\u00f3 Lov\u00e1sz",)
    SP_FAME_TC = ("L\u00e1szl\u00f3 Babai", "Simon Phillips Norton", "J\u00f3zsef Pelik\u00e1n")
    for a in sp_answers:
        if a["canonical"].startswith(SP_FAME_P):
            a["tier"] = "plankton"
        elif a["canonical"].startswith(SP_FAME_TC):
            a["tier"] = "too_clever"
    # ensure schooler coverage
    need = [t for t in TIERS if t not in {a["tier"] for a in sp_answers}]
    pool = [a for a in sp_answers if a["tier"] in ("rare", "deep_cut")]
    for t in need:
        if pool:
            pool[len(pool)//2]["tier"] = t
            pool.pop(len(pool)//2)
print(f"Special prize winners: {len(sp_answers)}, tiers: {sorted({a['tier'] for a in sp_answers})}")
add_prompt(dict(
    id="imo-special-prize", pack="imo_lore", dailySlot="imo_people",
    title="Name an IMO Special Prize winner",
    scopeNote="Winners of the IMO special prize for particularly elegant solutions.",
    placeholder="e.g. a special prize winner", matchMode="person",
    sourceLabel="IMO Official Mirror (1959\u20132025)", answers=sp_answers))

# ---------------------------------------------------------------- gold country
country_stats = {}
for ys_, recs in ind.items():
    for r in recs:
        aw = r.get("award") or []
        if "gold" in aw:
            cs = country_stats.setdefault(r["country"], dict(code=r["country_code"], golds=0))
            cs["golds"] += 1
gc_sorted = sorted(country_stats.items(), key=lambda kv: -kv[1]["golds"])
print(f"Countries with >=1 gold: {len(gc_sorted)}")
gc_answers = []
for rank, (cname, cs) in enumerate(gc_sorted):
    g = cs["golds"]
    aliases = list(COUNTRY_ALIASES.get(cname, []))
    aliases.append(cs["code"])
    det = f"{g} IMO gold medal{'s' if g != 1 else ''} all-time"
    if g == 1:
        det += " \u00b7 a single golden moment"
    if rank < 6:
        tier = "plankton"
    elif rank < 14:
        tier = "too_clever"
    elif g >= 20:
        tier = "schooler"
    elif g >= 5:
        tier = "rare"
    elif g >= 2:
        tier = "deep_cut"
    else:
        tier = "krillion" if rank >= len(gc_sorted) - 20 else "deep_cut"
    gc_answers.append(dict(canonical=cname, tier=tier, detail=det, aliases=aliases))
add_prompt(dict(
    id="imo-gold-country", pack="imo_lore", dailySlot="imo_history",
    title="Name a country that has won at least one IMO Gold Medal",
    scopeNote="Countries with at least one IMO gold medal, 1959\u20132025. Country names or 3-letter codes.",
    placeholder="e.g. Romania", matchMode="text",
    sourceLabel="IMO Official Mirror (1959\u20132025)", answers=gc_answers))

# ---------------------------------------------------------------- host city
CITY_ALIASES = {
    "Havanna": ("Havana", ["Havanna"]),
    "Washington, D.C.": ("Washington DC", ["Washington", "Washington, D.C.", "DC"]),
    "St. Petersburg": ("St. Petersburg", ["Saint Petersburg", "St Petersburg", "St. Pete", "Leningrad"]),
    "Rio de Janeiro": ("Rio de Janeiro", ["Rio"]),
    "Cluj-Napoca": ("Cluj-Napoca", ["Cluj"]),
    "Bra\u0219ov": ("Bra\u0219ov", ["Brasov"]),
    "Mérida": ("Mérida", ["Merida"]),
    "Moscow": ("Moscow", ["Moskva"]),
}
hc_answers = []
seen_cities = {}
for t in sorted(editions, key=lambda x: -x["year"]):
    city = t["city"].strip()
    if not city or "distributed" in city.lower():
        city = "St. Petersburg"
    canon_city, caliases = CITY_ALIASES.get(city, (city, []))
    if canon_city in seen_cities:
        seen_cities[canon_city]["detail"] += f", {t['year']}"
        continue
    city = canon_city
    y = t["year"]
    tier = host_tier(y)
    det = f"IMO {y} \u00b7 {t['country']}"
    ans = dict(canonical=city, tier=tier, detail=det, aliases=list(caliases))
    seen_cities[city] = ans
    hc_answers.append(ans)
# ensure tier coverage: cities mirror host tiers so all 6 exist already
print(f"Host cities: {len(hc_answers)}, tiers: {sorted({a['tier'] for a in hc_answers})}")
add_prompt(dict(
    id="imo-host-city", pack="imo_lore", dailySlot="imo_history",
    title="Name a city that has hosted the IMO",
    scopeNote="Host cities of completed IMOs, 1959\u20132025.",
    placeholder="e.g. Bath", matchMode="text",
    sourceLabel="IMO Official Mirror (1959\u20132025)", answers=hc_answers))

# ---------------------------------------------------------------- team first
tf = {}
for ys_, recs in ctry.items():
    y = int(ys_)
    for r in recs:
        if r.get("rank") == 1:
            e = tf.setdefault(r["country"], {"years": [], "code": r["code"]})
            e["years"].append(y)
print(f"Countries finished #1: {len(tf)}")
tf_answers = []
tf_sorted = sorted(tf.items(), key=lambda kv: -len(kv[1]["years"]))
n = len(tf_sorted)
for i, (cname, e) in enumerate(tf_sorted):
    yrs = sorted(e["years"])
    cnt = len(yrs)
    aliases = list(COUNTRY_ALIASES.get(cname, [])) + [e["code"]]
    yrstr = ", ".join(map(str, yrs)) if cnt <= 12 else f"{yrs[0]}\u2013{yrs[-1]} ({cnt} times)"
    det = f"{cnt} team title{'s' if cnt != 1 else ''}: {yrstr}"
    frac = i / max(n - 1, 1)
    if cnt >= 10:
        tier = "plankton"
    elif cnt >= 7:
        tier = "too_clever"
    elif cnt >= 4:
        tier = "schooler"
    elif cnt == 2:
        tier = "rare"
    elif i < n - 2:
        tier = "deep_cut"
    else:
        tier = "krillion"
    tf_answers.append(dict(canonical=cname, tier=tier, detail=det, aliases=aliases))
add_prompt(dict(
    id="imo-team-first", pack="imo_lore", dailySlot="imo_history",
    title="Name a country that has finished 1st overall at an IMO",
    scopeNote="Countries that have topped the unofficial IMO team ranking, 1959\u20132025.",
    placeholder="e.g. China", matchMode="text",
    sourceLabel="IMO Official Mirror (1959\u20132025)", answers=tf_answers))

# ---------------------------------------------------------------- host countries
hctry = {}
for t in editions:
    c = t["country"]
    hctry.setdefault(c, []).append(t["year"])
hctry_sorted = sorted(hctry.items(), key=lambda kv: (-len(kv[1]), -max(kv[1])))
hctry_answers = []
for i, (cname, yrs) in enumerate(hctry_sorted):
    yrs = sorted(yrs)
    cnt = len(yrs)
    aliases = list(COUNTRY_ALIASES.get(cname, []))
    yrstr = ", ".join(map(str, yrs))
    det = f"Hosted IMO {cnt} time{'s' if cnt != 1 else ''}: {yrstr}"
    if cnt >= 4 or max(yrs) >= 2023: tier = "plankton"
    elif cnt == 3 or max(yrs) >= 2018: tier = "too_clever"
    elif cnt == 2 or max(yrs) >= 2005: tier = "schooler"
    elif max(yrs) >= 1990: tier = "rare"
    elif max(yrs) >= 1975: tier = "deep_cut"
    else: tier = "krillion"
    hctry_answers.append(dict(canonical=cname, tier=tier, detail=det, aliases=aliases))
if hctry_answers and not any(a["tier"] == "krillion" for a in hctry_answers):
    hctry_answers[-1]["tier"] = "krillion"
add_prompt(dict(
    id="imo-host-country", pack="imo_lore", dailySlot="imo_history",
    title="Name a country that has hosted the IMO",
    scopeNote="Countries that have hosted a completed IMO, 1959\u20132025.",
    placeholder="e.g. Romania or Japan", matchMode="text",
    sourceLabel="IMO Official Mirror (1959\u20132025)", answers=hctry_answers))

# ---------------------------------------------------------------- team top 3
t3 = {}
for ys_, recs in ctry.items():
    y = int(ys_)
    for r in recs:
        rk = r.get("rank")
        if rk in (1, 2, 3):
            e = t3.setdefault(r["country"], {"years": [], "code": r["code"]})
            e["years"].append(y)
t3_sorted = sorted(t3.items(), key=lambda kv: -len(kv[1]["years"]))
t3_answers = []
n3 = len(t3_sorted)
for i, (cname, e) in enumerate(t3_sorted):
    yrs = sorted(e["years"])
    cnt = len(yrs)
    aliases = list(COUNTRY_ALIASES.get(cname, [])) + [e["code"]]
    yrstr = ", ".join(map(str, yrs)) if cnt <= 10 else f"{yrs[0]}\u2013{yrs[-1]} ({cnt} times)"
    det = f"{cnt} top-3 team finish{'es' if cnt != 1 else ''}: {yrstr}"
    if cnt >= 20: tier = "plankton"
    elif cnt >= 12: tier = "too_clever"
    elif cnt >= 5: tier = "schooler"
    elif cnt >= 2: tier = "rare"
    elif i < n3 - 2: tier = "deep_cut"
    else: tier = "krillion"
    t3_answers.append(dict(canonical=cname, tier=tier, detail=det, aliases=aliases))
add_prompt(dict(
    id="imo-team-top3", pack="imo_lore", dailySlot="imo_history",
    title="Name a country that has finished in the top 3 overall at an IMO",
    scopeNote="Countries with at least one top-3 unofficial team ranking at the IMO, 1959\u20132025.",
    placeholder="e.g. Hungary or South Korea", matchMode="text",
    sourceLabel="IMO Official Mirror (1959\u20132025)", answers=t3_answers))

# ---------------------------------------------------------------- triple gold (3+ golds)
tg_answers = []
for pid, p in sorted(people.items(), key=lambda kv: (-kv[1]["g"], -kv[1]["years"][-1])):
    if p["g"] < 3:
        continue
    det = medal_summary(p)
    if p["g"] >= 5 or p["name"] in ("Zhuo Qun (Alex) Song", "Reid Barton"): tier = "plankton"
    elif p["g"] == 4 or p["name"] in LEGENDS: tier = "too_clever"
    elif p["years"][-1] >= 2015: tier = "schooler"
    elif p["years"][-1] >= 1995: tier = "rare"
    elif p["years"][-1] >= 1975: tier = "deep_cut"
    else: tier = "krillion"
    tg_answers.append(dict(canonical=p["name"], tier=tier, detail=det, aliases=person_aliases(p["name"])))
if tg_answers and not any(a["tier"] == "krillion" for a in tg_answers):
    tg_answers[-1]["tier"] = "krillion"
add_prompt(dict(
    id="imo-triple-gold", pack="imo_lore", dailySlot="imo_people",
    title="Name a contestant who has won 3 or more IMO Gold Medals",
    scopeNote="Contestants with at least three IMO gold medals (1959\u20132025).",
    placeholder="e.g. Alex Song or Peter Scholze", matchMode="person",
    sourceLabel="IMO Official Mirror (1959\u20132025)", answers=tg_answers))

# ---------------------------------------------------------------- 4+ IMO medals (any color)
fm_answers = []
for pid, p in sorted(people.items(), key=lambda kv: (-(kv[1]["g"] + kv[1]["s"] + kv[1]["b"]), -kv[1]["years"][-1])):
    tot = p["g"] + p["s"] + p["b"]
    if tot < 4:
        continue
    det = medal_summary(p)
    if tot >= 6 or p["name"] in ("Zhuo Qun (Alex) Song", "Christian Reiher", "Lisa Sauermann"): tier = "plankton"
    elif tot == 5 or p["name"] in LEGENDS: tier = "too_clever"
    elif p["years"][-1] >= 2015: tier = "schooler"
    elif p["years"][-1] >= 1998: tier = "rare"
    elif p["years"][-1] >= 1980: tier = "deep_cut"
    else: tier = "krillion"
    fm_answers.append(dict(canonical=p["name"], tier=tier, detail=det, aliases=person_aliases(p["name"])))
if fm_answers and not any(a["tier"] == "krillion" for a in fm_answers):
    fm_answers[-1]["tier"] = "krillion"
add_prompt(dict(
    id="imo-four-medals", pack="imo_lore", dailySlot="imo_people",
    title="Name a contestant who has won 4 or more IMO medals (any color)",
    scopeNote="Contestants with at least four IMO medals (Gold, Silver, or Bronze), 1959\u20132025.",
    placeholder="e.g. Lisa Sauermann", matchMode="person",
    sourceLabel="IMO Official Mirror (1959\u20132025)", answers=fm_answers))

# ---------------------------------------------------------------- country-specific IMO gold medalists & recent golds
def country_gold_prompt(pid, title, scope, placeholder, codes):
    ans = []
    for _pid, p in sorted(people.items(), key=lambda kv: (-kv[1]["g"], -kv[1]["years"][-1])):
        if p["g"] < 1:
            continue
        if p.get("cc") not in codes:
            continue
        det = medal_summary(p)
        if p["g"] >= 3 or p["name"] in LEGENDS: tier = "plankton"
        elif p["g"] == 2: tier = "too_clever"
        elif p["years"][-1] >= 2016: tier = "schooler"
        elif p["years"][-1] >= 2002: tier = "rare"
        elif p["years"][-1] >= 1985: tier = "deep_cut"
        else: tier = "krillion"
        ans.append(dict(canonical=p["name"], tier=tier, detail=det, aliases=person_aliases(p["name"])))
    if ans:
        ensure_tier_spread_people(ans)
    add_prompt(dict(
        id=pid, pack="imo_lore", dailySlot="imo_people",
        title=title, scopeNote=scope, placeholder=placeholder, matchMode="person",
        sourceLabel="IMO Official Mirror (1959\u20132025)", answers=ans))

def ensure_tier_spread_people(ans):
    present = {a["tier"] for a in ans}
    if "krillion" not in present and ans:
        ans[-1]["tier"] = "krillion"
    if "deep_cut" not in present and len(ans) >= 2:
        ans[-2]["tier"] = "deep_cut"
    if "plankton" not in present and ans:
        ans[0]["tier"] = "plankton"
    if "too_clever" not in present and len(ans) >= 2:
        ans[1]["tier"] = "too_clever"

# Recent IMO Gold Medalists (2020-2025)
rec_g = []
for _pid, p in sorted(people.items(), key=lambda kv: (-kv[1]["g"], -kv[1]["years"][-1])):
    if p["g"] < 1 or max(p["years"]) < 2020:
        continue
    det = medal_summary(p)
    if p["g"] >= 3 or p["name"] in LEGENDS: tier = "plankton"
    elif p["g"] == 2: tier = "too_clever"
    elif p["years"][-1] >= 2024: tier = "schooler"
    elif p["years"][-1] >= 2022: tier = "rare"
    elif p["years"][-1] == 2021: tier = "deep_cut"
    else: tier = "krillion"
    rec_g.append(dict(canonical=p["name"], tier=tier, detail=det, aliases=person_aliases(p["name"])))
ensure_tier_spread_people(rec_g)
add_prompt(dict(
    id="imo-recent-gold", pack="imo_lore", dailySlot="imo_people",
    title="Name an IMO Gold Medalist from 2020\u20132025",
    scopeNote="Contestants who won an IMO Gold Medal and competed in 2020\u20132025.",
    placeholder="e.g. Luke Robitaille or Wang Chunji", matchMode="person",
    sourceLabel="IMO Official Mirror (2020\u20132025)", answers=rec_g))

# Countries that hosted the IMO 2+ times
mh = []
for cname, yrs in sorted(hctry.items(), key=lambda kv: (-len(kv[1]), kv[0])):
    if len(yrs) < 2:
        continue
    cnt = len(yrs)
    aliases = list(COUNTRY_ALIASES.get(cname, []))
    det = f"Hosted {cnt} times: {', '.join(map(str, sorted(yrs)))}"
    if cnt >= 5: tier = "plankton"
    elif cnt >= 4: tier = "too_clever"
    elif cnt == 3: tier = "schooler"
    elif max(yrs) >= 2010: tier = "rare"
    elif max(yrs) >= 1995: tier = "deep_cut"
    else: tier = "krillion"
    mh.append(dict(canonical=cname, tier=tier, detail=det, aliases=aliases))
if mh and not any(a["tier"] == "krillion" for a in mh):
    mh[-1]["tier"] = "krillion"
add_prompt(dict(
    id="imo-multi-host", pack="imo_lore", dailySlot="imo_history",
    title="Name a country that has hosted the IMO 2 or more times",
    scopeNote="Repeat IMO host countries (1959\u20132025).",
    placeholder="e.g. Romania or United Kingdom", matchMode="text",
    sourceLabel="IMO Official Mirror (1959\u20132025)", answers=mh))

# Team top 5 & top 10
def team_top_k(pid, k, title, scope, placeholder):
    tk = {}
    for ys_, recs in ctry.items():
        y = int(ys_)
        for r in recs:
            rk = r.get("rank")
            if rk is not None and 1 <= rk <= k:
                e = tk.setdefault(r["country"], {"years": [], "code": r["code"]})
                e["years"].append(y)
    sorted_k = sorted(tk.items(), key=lambda kv: -len(kv[1]["years"]))
    ans = []
    nk = len(sorted_k)
    for i, (cname, e) in enumerate(sorted_k):
        yrs = sorted(e["years"])
        cnt = len(yrs)
        aliases = list(COUNTRY_ALIASES.get(cname, [])) + [e["code"]]
        yrstr = ", ".join(map(str, yrs)) if cnt <= 8 else f"{yrs[0]}\u2013{yrs[-1]} ({cnt} times)"
        det = f"{cnt} top-{k} finish{'es' if cnt != 1 else ''}: {yrstr}"
        if cnt >= 25: tier = "plankton"
        elif cnt >= 12: tier = "too_clever"
        elif cnt >= 5: tier = "schooler"
        elif cnt >= 2: tier = "rare"
        elif i < nk - 3: tier = "deep_cut"
        else: tier = "krillion"
        ans.append(dict(canonical=cname, tier=tier, detail=det, aliases=aliases))
    add_prompt(dict(
        id=pid, pack="imo_lore", dailySlot="imo_history",
        title=title, scopeNote=scope, placeholder=placeholder, matchMode="text",
        sourceLabel="IMO Official Mirror (1959\u20132025)", answers=ans))

team_top_k("imo-team-top5", 5,
    "Name a country that has finished in the top 5 overall at an IMO",
    "Countries with at least one top-5 unofficial team ranking at the IMO (1959\u20132025).",
    "e.g. Vietnam or Poland")
team_top_k("imo-team-top10", 10,
    "Name a country that has finished in the top 10 overall at an IMO",
    "Countries with at least one top-10 unofficial team ranking at the IMO (1959\u20132025).",
    "e.g. Australia or Thailand")

# ---------------------------------------------------------------- IMOSL cross-match with IMO
imo_norms = {}
for (y, num), r in imo_rows.items():
    if 2006 <= y <= 2023:
        imo_norms[(y, num)] = norm_text_math(r["problem"])

def sl_selected_for_imo(row):
    """True if this SL problem's text matches an IMO problem of the same/adjacent year."""
    stext = norm_text_math(row["problem"])
    if len(stext) < 30:
        return None
    y = int(row["year"])
    for yy in (y, y + 1):
        for (iy, num), t in imo_norms.items():
            if iy != yy:
                continue
            if len(t) < 30:
                continue
            if stext[:60] in t or t[:60] in stext:
                return num
            m = difflib.SequenceMatcher(None, stext, t).find_longest_match(0, len(stext), 0, len(t))
            shorter = min(len(stext), len(t))
            if m.size >= 30 and m.size >= 0.35 * shorter:
                return num
            if difflib.SequenceMatcher(None, stext[:250], t[:250]).ratio() > 0.7:
                return num
    return None

SL_SELECTED = {}
for key, r in sl.items():
    sel = sl_selected_for_imo(r)
    if sel:
        SL_SELECTED[key] = sel
print(f"SL problems matched to IMO selection: {len(SL_SELECTED)}")

def sl_tier(key, row):
    y, label = key
    sel = SL_SELECTED.get(key)
    num = int(label[1:]) if label[1:].isdigit() else 9
    if sel in (1, 2, 4, 5):
        return "plankton"
    if sel in (3, 6):
        return "too_clever"
    if y >= 2020 and num <= 2:
        return "plankton"
    if num >= 7 and y >= 2018:
        return "too_clever"
    if y >= 2018:
        return "schooler"
    if y >= 2012:
        return "rare"
    return "deep_cut"

def imosl_hunter(pid, title, scope, placeholder, subj_prefix, pattern, highlight):
    rx = re.compile(pattern, re.I)
    hits = []
    for (y, label), r in sorted(sl.items()):
        if not label.startswith(subj_prefix):
            continue
        stmt = strip_prefix_junk(strip_marker(strip_proposer(clean_statement(r["problem"]))))
        if not rx.search(stmt):
            continue
        canon = f"{y} {label}"
        sel = SL_SELECTED.get((y, label))
        det = f"IMOSL {y} {label} ({r['problem_type']})"
        if sel:
            det += f" \u00b7 selected as IMO {y if (y, sel) in imo_rows else y+1} P{sel}"
        hits.append(dict(canonical=canon, tier=sl_tier((y, label), r), detail=det,
                         statement=stmt, aopsQuery=f"IMO Shortlist {y} {label}",
                         aliases=[f"{y}{label}", f"{label} {y}", f"{y} {label[0]}{int(label[1:])}"]))
    # krillion: hardest/deepest gem — latest-numbered problem of earliest year
    if hits:
        def depth(a):
            y = int(a["canonical"][:4]); num = int(re.search(r"(\d+)$", a["canonical"]).group(1))
            return (y, -num)
        gem = min(hits, key=depth)
        gem["tier"] = "krillion"
        gem["detail"] += " \u00b7 a deep-cut shortlist gem"
    print(f"{pid}: {len(hits)} matches, tiers {sorted({a['tier'] for a in hits})}")
    add_prompt(dict(
        id=pid, pack="problem_hunter",
        dailySlot="problem_hunter_2",
        title=title, scopeNote=scope, placeholder=placeholder,
        matchMode="imosl_code", highlightTerm=highlight,
        featuredClassic=False,
        sourceLabel="IMO Shortlist (2006\u20132023)", answers=hits))

imosl_hunter("imosl-geo-orthocenter",
    "Name an IMOSL Geometry problem with the word 'orthocenter' in its statement",
    "IMO Shortlist 2006\u20132023 Geometry problems whose statement mentions the orthocenter. Format: e.g. '2019 G3'.",
    "e.g. 2019 G3", "G", r"\borthocent(?:er|re)s?\b", r"orthocent(er|re)s?")
imosl_hunter("imosl-geo-incenter",
    "Name an IMOSL Geometry problem with the word 'incenter' in its statement",
    "IMO Shortlist 2006\u20132023 Geometry problems whose statement mentions the incenter. Format: e.g. '2019 G3'.",
    "e.g. 2019 G3", "G", r"\bincent(?:er|re)s?\b", r"incent(er|re)s?")
imosl_hunter("imosl-geo-tangent",
    "Name an IMOSL Geometry problem with the word 'tangent' in its statement",
    "IMO Shortlist 2006\u20132023 Geometry problems whose statement mentions tangents. Format: e.g. '2019 G3'.",
    "e.g. 2019 G3", "G", r"\btangents?\b", r"tangents?")
imosl_hunter("imosl-alg-fe",
    "Name an IMOSL Algebra problem about a functional equation",
    "IMO Shortlist 2006\u20132023 Algebra problems asking to find/determine functions. Format: e.g. '2015 A2'.",
    "e.g. 2015 A2", "A", r"(find|determine)\s+all\s+functions|functions?\s+\$?f|f\s*:\s*\\?(mathbb|mathbf)?\{?[RZQNC]", r"functions?")
imosl_hunter("imosl-nt-prime",
    "Name an IMOSL Number Theory problem with the word 'prime' in its statement",
    "IMO Shortlist 2006\u20132023 Number Theory problems mentioning primes. Format: e.g. '2013 N1'.",
    "e.g. 2013 N1", "N", r"\bprimes?\b", r"primes?")
imosl_hunter("imosl-combo-grid",
    "Name an IMOSL Combinatorics problem mentioning a 'grid', 'board', or 'chessboard'",
    "IMO Shortlist 2006\u20132023 Combinatorics problems about grids, boards, tables or chessboards. Format: e.g. '2014 C2'.",
    "e.g. 2014 C2", "C", r"\b(grid|grids|chessboard|chessboards|board|boards|table|tables)\b", r"grid|grids|chessboard|chessboards|board|boards|table|tables")
imosl_hunter("imosl-geo-circumcircle",
    "Name an IMOSL Geometry problem with the word 'circumcircle' in its statement",
    "IMO Shortlist 2006\u20132023 Geometry problems mentioning a circumcircle. Format: e.g. '2018 G1'.",
    "e.g. 2018 G1", "G", r"\bcircumcircles?\b", r"circumcircles?")
imosl_hunter("imosl-geo-circumcenter",
    "Name an IMOSL Geometry problem with the word 'circumcenter' in its statement",
    "IMO Shortlist 2006\u20132023 Geometry problems mentioning a circumcenter. Format: e.g. '2019 G2'.",
    "e.g. 2019 G2", "G", r"\bcircumcent(?:er|re)s?\b", r"circumcent(er|re)s?")
imosl_hunter("imosl-geo-cyclic",
    "Name an IMOSL Geometry problem with the word 'cyclic' in its statement",
    "IMO Shortlist 2006\u20132023 Geometry problems mentioning cyclic points or quadrilaterals. Format: e.g. '2016 G2'.",
    "e.g. 2016 G2", "G", r"\bcyclic\b", r"cyclic")
imosl_hunter("imosl-geo-bisector",
    "Name an IMOSL Geometry problem with the word 'bisector' in its statement",
    "IMO Shortlist 2006\u20132023 Geometry problems mentioning angle or perpendicular bisectors. Format: e.g. '2017 G1'.",
    "e.g. 2017 G1", "G", r"\bbisectors?\b", r"bisectors?")
imosl_hunter("imosl-alg-polynomial",
    "Name an IMOSL Algebra problem with the word 'polynomial' in its statement",
    "IMO Shortlist 2006\u20132023 Algebra problems mentioning polynomials. Format: e.g. '2016 A2'.",
    "e.g. 2016 A2", "A", r"\bpolynomials?\b", r"polynomials?")
imosl_hunter("imosl-alg-sequence",
    "Name an IMOSL Algebra problem with the word 'sequence' in its statement",
    "IMO Shortlist 2006\u20132023 Algebra problems mentioning sequences. Format: e.g. '2018 A1'.",
    "e.g. 2018 A1", "A", r"\bsequences?\b", r"sequences?")
imosl_hunter("imosl-nt-divisor",
    "Name an IMOSL Number Theory problem with the word 'divisor' in its statement",
    "IMO Shortlist 2006\u20132023 Number Theory problems mentioning divisors. Format: e.g. '2017 N1'.",
    "e.g. 2017 N1", "N", r"\bdivisors?\b", r"divisors?")
imosl_hunter("imosl-nt-polynomial",
    "Name an IMOSL Number Theory problem with the word 'polynomial' in its statement",
    "IMO Shortlist 2006\u20132023 Number Theory problems mentioning polynomials. Format: e.g. '2019 N2'.",
    "e.g. 2019 N2", "N", r"\bpolynomials?\b", r"polynomials?")
imosl_hunter("imosl-combo-game",
    "Name an IMOSL Combinatorics problem about a game or two players",
    "IMO Shortlist 2006\u20132023 Combinatorics game problems (players, turns, moves, winning). Format: e.g. '2018 C3'.",
    "e.g. 2018 C3", "C", r"\b(Alice|Bob|players?|turns?|moves?|wins?)\b", r"Alice|Bob|players?|turns?|moves?|wins?")
imosl_hunter("imosl-combo-coloring",
    "Name an IMOSL Combinatorics problem about coloring",
    "IMO Shortlist 2006\u20132023 Combinatorics problems mentioning colors or coloring. Format: e.g. '2016 C2'.",
    "e.g. 2016 C2", "C", r"\b(colou?r(?:ed|ing|s)?|red|blue)\b", r"colou?r(ed|ing|s)?|red|blue")

# ---------------------------------------------------------------- imo-hard-problems
hard = []
for (y, num), r in sorted(imo_rows.items()):
    if y < 1981 or y > 2025:
        continue
    ps = perfect_solves(y, num)
    if ps is None or ps >= 15:
        continue
    stmt = strip_prefix_junk(strip_marker(strip_proposer(clean_statement(r["problem"]))))
    prop = proposer_of(r, y)
    canon = f"{y} P{num}"
    det = f"IMO {y} P{num} \u00b7 only {ps} contestant{'s' if ps != 1 else ''} scored 7/7"
    if prop:
        det += f" \u00b7 proposed by {prop}"
    ICONIC = {(1988, 6): "plankton", (2009, 6): "plankton", (2011, 6): "plankton",
              (2017, 3): "too_clever", (2023, 6): "too_clever", (2024, 5): "too_clever", (2024, 6): "too_clever",
              (2007, 6): "too_clever", (1996, 6): "too_clever", (1998, 6): "too_clever"}
    tier = ICONIC.get((y, num))
    if not tier:
        if y >= 2010: tier = "schooler"
        elif y >= 1995: tier = "rare"
        else: tier = "deep_cut"
    hard.append(dict(canonical=canon, tier=tier, detail=det, statement=stmt,
                     aopsQuery=f"IMO {y} Problem {num}",
                     aliases=[f"{y}P{num}", f"{y} {num}", f"{y}p{num}", f"P{num} {y}", f"imo {y} p{num}", f"imo {y} problem {num}"]))
if hard:
    gem = min(hard, key=lambda a: int(re.search(r"only (\d+)", a["detail"]).group(1)))
    gem["tier"] = "krillion"
    gem["detail"] += " \u00b7 among the least-solved problems in IMO history"
print(f"imo-hard-problems: {len(hard)} matches, tiers {sorted({a['tier'] for a in hard})}")
add_prompt(dict(
    id="imo-hard-problems", pack="problem_hunter", dailySlot="problem_hunter_2", featuredClassic=True,
    title="Name an IMO problem (1981\u20132025) where fewer than 15 contestants scored 7/7",
    scopeNote="The true killers of IMO history \u2014 perfect-score count shown on reveal. Format: e.g. '2011 P6'.",
    placeholder="e.g. 2011 P6", matchMode="imo_code",
    sourceLabel="IMO Official Mirror (1959\u20132025) + IMO Compendium", answers=hard))

# ---------------------------------------------------------------- usamo-prime
us_prime = []
for (y, num), r in sorted(usamo_rows.items()):
    stmt = strip_prefix_junk(strip_marker(strip_proposer(clean_statement(r["problem"]))))
    if not re.search(r"\bprimes?\b", stmt, re.I):
        continue
    canon = f"{y} P{num}"
    if y >= 2015: tier = "schooler"
    elif y >= 1995: tier = "rare"
    else: tier = "deep_cut"
    us_prime.append(dict(canonical=canon, tier=tier,
                         detail=f"USAMO {y} Problem {num}",
                         statement=stmt, aopsQuery=f"USAMO {y} Problem {num}",
                         aliases=[f"{y}P{num}", f"{y} {num}", f"usamo {y} p{num}", f"usamo {y} problem {num}", f"P{num} {y}"]))
if us_prime:
    gem = min(us_prime, key=lambda a: a["canonical"][:4])
    gem["tier"] = "krillion"
    gem["detail"] += " \u00b7 the earliest USAMO prime problem in the bank"
    for a in us_prime[:3]:
        if a["tier"] != "krillion":
            a["tier"] = "too_clever"
    recent = [a for a in us_prime if int(a["canonical"][:4]) >= 2020]
    if recent:
        recent[0]["tier"] = "plankton"
print(f"usamo-prime: {len(us_prime)} matches, tiers {sorted({a['tier'] for a in us_prime})}")
add_prompt(dict(
    id="usamo-prime", pack="problem_hunter", dailySlot="problem_hunter_2",
    title="Name a USAMO problem with the word 'prime' in its statement",
    scopeNote="USAMO problems (1972\u20132025) whose statement mentions primes. Format: e.g. '2019 P2'.",
    placeholder="e.g. 2019 P2", matchMode="usamo_code", highlightTerm=r"primes?",
    sourceLabel="USAMO (1972\u20132025)", answers=us_prime))

def usamo_hunter(pid, title, scope, placeholder, pattern, highlight):
    rx = re.compile(pattern, re.I)
    hits = []
    for (y, num), r in sorted(usamo_rows.items()):
        stmt = strip_prefix_junk(strip_marker(strip_proposer(clean_statement(r["problem"]))))
        if not rx.search(stmt):
            continue
        canon = f"{y} P{num}"
        tier = "schooler" if y >= 2015 else ("rare" if y >= 1995 else "deep_cut")
        hits.append(dict(canonical=canon, tier=tier, detail=f"USAMO {y} Problem {num}",
                         statement=stmt, aopsQuery=f"USAMO {y} Problem {num}",
                         aliases=[f"{y}P{num}", f"{y} {num}", f"usamo {y} p{num}", f"usamo {y} problem {num}", f"P{num} {y}"]))
    if hits:
        gem = min(hits, key=lambda a: a["canonical"][:4])
        gem["tier"] = "krillion"
        gem["detail"] += " \u00b7 earliest matching USAMO problem"
        for a in hits[:2]:
            if a["tier"] != "krillion":
                a["tier"] = "too_clever"
        recent = [a for a in hits if int(a["canonical"][:4]) >= 2018]
        if recent:
            recent[0]["tier"] = "plankton"
    print(f"{pid}: {len(hits)} matches, tiers {sorted({a['tier'] for a in hits})}")
    add_prompt(dict(
        id=pid, pack="problem_hunter", dailySlot="problem_hunter_2",
        title=title, scopeNote=scope, placeholder=placeholder,
        matchMode="usamo_code", highlightTerm=highlight,
        sourceLabel="USAMO (1972\u20132025)", answers=hits))

usamo_hunter("usamo-polynomial",
    "Name a USAMO problem with the word 'polynomial' in its statement",
    "USAMO problems (1972\u20132025) mentioning polynomials. Format: e.g. '2018 P4'.",
    "e.g. 2018 P4", r"\bpolynomials?\b", r"polynomials?")
usamo_hunter("usamo-triangle",
    "Name a USAMO problem with the word 'triangle' in its statement",
    "USAMO problems (1972\u20132025) mentioning triangles. Format: e.g. '2021 P1'.",
    "e.g. 2021 P1", r"\btriangles?\b", r"triangles?")
usamo_hunter("usamo-circle",
    "Name a USAMO problem with the word 'circle' in its statement",
    "USAMO problems (1972\u20132025) mentioning circles. Format: e.g. '2020 P1'.",
    "e.g. 2020 P1", r"\bcircles?\b", r"circles?")
usamo_hunter("usamo-grid",
    "Name a USAMO problem mentioning a 'grid', 'board', or 'chessboard'",
    "USAMO problems (1972\u20132025) about grids, boards, tables, or chessboards. Format: e.g. '2019 P1'.",
    "e.g. 2019 P1", r"\b(grid|chessboard|board|table)s?\b", r"(grid|chessboard|board|table)s?")

def imo_hunter(pid, title, scope, placeholder, pattern, highlight):
    rx = re.compile(pattern, re.I)
    hits = []
    for (y, num), r in sorted(imo_rows.items()):
        stmt = strip_prefix_junk(strip_marker(strip_proposer(clean_statement(r["problem"]))))
        if not rx.search(stmt):
            continue
        canon = f"{y} P{num}"
        if y >= 2018 and num in (1, 4): tier = "plankton"
        elif y >= 2012 and num in (3, 6): tier = "too_clever"
        elif y >= 2012: tier = "schooler"
        elif y >= 1995: tier = "rare"
        else: tier = "deep_cut"
        hits.append(dict(canonical=canon, tier=tier, detail=f"IMO {y} Problem {num}",
                         statement=stmt, aopsQuery=f"IMO {y} Problem {num}",
                         aliases=[f"{y}P{num}", f"{y} {num}", f"{y}p{num}", f"P{num} {y}", f"imo {y} p{num}", f"imo {y} problem {num}"]))
    if hits:
        gem = min(hits, key=lambda a: (int(a["canonical"][:4]), -int(a["canonical"][-1])))
        gem["tier"] = "krillion"
        gem["detail"] += " \u00b7 earliest matching IMO problem"
    print(f"{pid}: {len(hits)} matches, tiers {sorted({a['tier'] for a in hits})}")
    add_prompt(dict(
        id=pid, pack="problem_hunter", dailySlot="problem_hunter_2",
        title=title, scopeNote=scope, placeholder=placeholder,
        matchMode="imo_code", highlightTerm=highlight,
        sourceLabel="IMO (1959\u20132025)", answers=hits))

imo_hunter("imo-triangle",
    "Name an IMO problem with the word 'triangle' in its statement",
    "IMO problems (1959\u20132025) mentioning triangles. Format: e.g. '2019 P2'.",
    "e.g. 2019 P2", r"\btriangles?\b", r"triangles?")
imo_hunter("imo-prime",
    "Name an IMO problem with the word 'prime' in its statement",
    "IMO problems (1959\u20132025) mentioning primes. Format: e.g. '2018 P5'.",
    "e.g. 2018 P5", r"\bprimes?\b", r"primes?")
imo_hunter("imo-function",
    "Name an IMO functional equation problem",
    "IMO problems (1959\u20132025) asking to find or determine all functions. Format: e.g. '2019 P1'.",
    "e.g. 2019 P1", r"(find|determine)\s+all\s+functions", r"functions?")
imo_hunter("imo-circle",
    "Name an IMO problem with the word 'circle' in its statement",
    "IMO problems (1959\u20132025) mentioning circles. Format: e.g. '2019 P2'.",
    "e.g. 2019 P2", r"\bcircles?\b", r"circles?")
imo_hunter("imo-sequence",
    "Name an IMO problem with the word 'sequence' in its statement",
    "IMO problems (1959\u20132025) mentioning sequences. Format: e.g. '2018 P2'.",
    "e.g. 2018 P2", r"\bsequences?\b", r"sequences?")
imo_hunter("imo-real",
    "Name an IMO problem mentioning 'real numbers'",
    "IMO problems (1959\u20132025) mentioning real numbers. Format: e.g. '2019 P1'.",
    "e.g. 2019 P1", r"\breal numbers?\b", r"real numbers?")
imo_hunter("imo-integer",
    "Name an IMO problem mentioning 'positive integers'",
    "IMO problems (1959\u20132025) mentioning positive integers. Format: e.g. '2019 P4'.",
    "e.g. 2019 P4", r"\bpositive integers?\b", r"positive integers?")
usamo_hunter("usamo-integer",
    "Name a USAMO problem mentioning 'positive integers'",
    "USAMO problems mentioning positive integers. Format: e.g. '2019 P1'.",
    "e.g. 2019 P1", r"\bpositive integers?\b", r"positive integers?")
usamo_hunter("usamo-function",
    "Name a USAMO problem mentioning 'function'",
    "USAMO problems mentioning functions. Format: e.g. '2018 P1'.",
    "e.g. 2018 P1", r"\bfunctions?\b", r"functions?")

imosl_hunter("imosl-geo-midpoint",
    "Name an IMO Shortlist Geometry problem with 'midpoint' in its statement",
    "IMOSL 2006\u20132023 Geometry problems mentioning midpoints. Format: e.g. '2019 G1'.",
    "e.g. 2019 G1", "G", r"\bmidpoints?\b", r"midpoints?")
imosl_hunter("imosl-geo-perpendicular",
    "Name an IMO Shortlist Geometry problem with 'perpendicular' in its statement",
    "IMOSL 2006\u20132023 Geometry problems mentioning perpendicularity. Format: e.g. '2018 G1'.",
    "e.g. 2018 G1", "G", r"\bperpendicular\b", r"perpendicular")
imosl_hunter("imosl-alg-positive-reals",
    "Name an IMO Shortlist Algebra problem about 'positive real numbers'",
    "IMOSL 2006\u20132023 Algebra problems over positive real numbers. Format: e.g. '2017 A1'.",
    "e.g. 2017 A1", "A", r"\bpositive real numbers?\b", r"positive real numbers?")
imosl_hunter("imosl-combo-graph",
    "Name an IMO Shortlist Combinatorics problem mentioning graphs or vertices",
    "IMOSL 2006\u20132023 Combinatorics problems mentioning graphs, vertices, or edges. Format: e.g. '2016 C2'.",
    "e.g. 2016 C2", "C", r"\b(graphs?|vertices|vertex|edges?)\b", r"graphs?|vertices|vertex|edges?")
imosl_hunter("imosl-geo-altitude",
    "Name an IMO Shortlist Geometry problem with 'altitude' in its statement",
    "IMOSL 2006\u20132023 Geometry problems mentioning altitudes. Format: e.g. '2018 G2'.",
    "e.g. 2018 G2", "G", r"\baltitudes?\b", r"altitudes?")
imosl_hunter("imosl-geo-incircle",
    "Name an IMO Shortlist Geometry problem with 'incircle' in its statement",
    "IMOSL 2006\u20132023 Geometry problems mentioning an incircle. Format: e.g. '2017 G1'.",
    "e.g. 2017 G1", "G", r"\bincircles?\b", r"incircles?")
imosl_hunter("imosl-geo-parallel",
    "Name an IMO Shortlist Geometry problem with 'parallel' in its statement",
    "IMOSL 2006\u20132023 Geometry problems mentioning parallel lines. Format: e.g. '2019 G1'.",
    "e.g. 2019 G1", "G", r"\bparallel\b", r"parallel")
imosl_hunter("imosl-geo-collinear",
    "Name an IMO Shortlist Geometry problem with 'collinear' in its statement",
    "IMOSL 2006\u20132023 Geometry problems mentioning collinear points. Format: e.g. '2016 G1'.",
    "e.g. 2016 G1", "G", r"\bcollinear\b", r"collinear")
imosl_hunter("imosl-geo-concurrent",
    "Name an IMO Shortlist Geometry problem with 'concurrent' in its statement",
    "IMOSL 2006\u20132023 Geometry problems mentioning concurrent lines. Format: e.g. '2015 G1'.",
    "e.g. 2015 G1", "G", r"\bconcur(?:rent|s)?\b", r"concur(?:rent|s)?")

# ---------------------------------------------------------------- tier coverage enforcement for small factual sets
def ensure_coverage(prompt, donor_pref=None):
    """Ensure all 6 tiers present by reassigning from populous tiers (deterministic)."""
    present = {a["tier"] for a in prompt["answers"]}
    missing = [t for t in TIERS if t not in present]
    if not missing:
        return
    counts = {t: sum(1 for a in prompt["answers"] if a["tier"] == t) for t in TIERS}
    def pick_donor(tier):
        cands = [a for a in prompt["answers"] if counts.get(a["tier"], 0) > 2 and a["tier"] != "krillion"]
        if not cands:
            cands = [a for a in prompt["answers"] if counts.get(a["tier"], 0) > 1]
        if not cands:
            return None
        if tier in ("plankton", "too_clever"):
            # most visible: lowest label number / most recent
            def key(a):
                m = re.search(r"(\d{4})\s*([A-Z])(\d+)", a["canonical"])
                return (-int(m.group(3)), -int(m.group(1))) if m else (0, 0)
            return sorted(cands, key=key)[0]
        if tier == "schooler":
            def key(a):
                m = re.match(r"(\d{4})", a["canonical"])
                return -int(m.group(1)) if m else 0
            return sorted(cands, key=key)[0]
        return cands[len(cands)//2]
    for t in missing:
        d = pick_donor(t)
        if d is None:
            break
        counts[d["tier"]] -= 1
        counts[t] = counts.get(t, 0) + 1
        d["tier"] = t

for p in PROMPTS:
    if p["matchMode"] in ("imosl_code", "usamo_code", "imo_code"):
        ensure_coverage(p)

# ---------------------------------------------------------------- IMO statement word frequency prompt
def build_imo_statement_word_prompt():
    from collections import defaultdict
    COMMON_2 = {
        "in", "on", "of", "to", "is", "be", "at", "by", "or", "an", "as",
        "if", "we", "no", "so", "up", "do", "go", "it", "he", "us", "me",
        "my", "ok", "pi", "am",
    }
    word_probs = defaultdict(list)
    for (y, num), r in sorted(imo_rows.items()):
        text = r.get("problem", "")
        if not text:
            continue
        no_math = re.sub(r"\$\$.*?\$\$", " ", text, flags=re.S)
        no_math = re.sub(r"\\\[.*?\\\]", " ", no_math, flags=re.S)
        no_math = re.sub(r"\$.*?\$", " ", no_math, flags=re.S)
        no_math = re.sub(r"\\[a-zA-Z]+", " ", no_math)
        seen_here = set()
        for w in re.findall(r"[A-Za-z]+", no_math):
            wl = w.lower()
            if len(wl) == 1:
                continue
            if len(wl) == 2 and wl not in COMMON_2:
                continue
            if w.isupper() and len(w) <= 6 and wl not in {"imo", "gcd", "lcm"}:
                continue
            if wl not in seen_here:
                seen_here.add(wl)
                word_probs[wl].append((y, num))
    ans_list = []
    for wl, probs in sorted(word_probs.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        cnt = len(probs)
        if cnt >= 40:
            tier = "plankton"
        elif cnt >= 12:
            tier = "schooler"
        elif cnt >= 4:
            tier = "rare"
        elif cnt >= 2:
            tier = "deep_cut"
        else:
            tier = "krillion"
        if cnt == 1:
            y, num = probs[0]
            detail = f"Appears in 1 IMO problem (IMO {y} P{num})"
        elif cnt <= 3:
            sample = ", ".join(f"IMO {y} P{num}" for y, num in probs[:3])
            detail = f"Appears in {cnt} IMO problems ({sample})"
        else:
            detail = f"Appears in {cnt} IMO problem statements"
        ans_list.append(dict(canonical=wl, tier=tier, detail=detail))
    return dict(
        id="imo-statement-word",
        pack="imo_lore",
        dailySlot="imo_history",
        title="Name a word that appears in an IMO problem statement",
        scopeNote="Any English word from official IMO statements (1959–2025). Scored by rarity across problems.",
        placeholder="Your guess…",
        matchMode="text",
        featuredClassic=False,
        sourceLabel="Official IMO problem statements (1959–2025)",
        answers=ans_list,
    )

# Disabled: imo-statement-word (1,199 random English words) is spammable/low-signal.
# add_prompt(build_imo_statement_word_prompt())

# ---------------------------------------------------------------- auto short aliases for text prompts
def auto_aliases(prompt):
    suffixes = [s.lower() for s in prompt.get("stripSuffixes", [])]
    if prompt["matchMode"] != "text":
        return
    existing = set()
    for a in prompt["answers"]:
        existing.add(norm(a["canonical"]))
        for al in a.get("aliases", []):
            existing.add(norm(al))
    for a in prompt["answers"]:
        canon = a["canonical"]
        if any(len(x) <= 30 for x in [canon] + a.get("aliases", [])):
            continue  # already typeable
        cands = []
        base = canon.lower()
        words = base.split()
        if words and words[-1] in suffixes:
            short = " ".join(words[:-1])
            cands.append(short)
            # drop possessive trailing 's
            cands.append(re.sub(r"'s\b", "", short))
            cands.append(re.sub(r"\bs\b", "", short).strip())
        # first+last token combos for long names
        toks = canon.split()
        if len(toks) >= 3:
            cands.append(toks[0] + " " + toks[-1].lower())
        for c in cands:
            c = c.strip(" -")
            if len(c) >= 4 and len(c) <= 30 and norm(c) not in existing:
                a.setdefault("aliases", []).append(c)
                existing.add(norm(c))
                break

# ---------------------------------------------------------------- optional discord overlay
overlay_path = ROOT / "data" / "discord_custom.json"
if overlay_path.exists():
    try:
        overlay = json.load(open(overlay_path))
        for op in overlay.get("prompts", []):
            PROMPTS.append(op)
        for pid, extra in overlay.get("extraAnswers", {}).items():
            for p in PROMPTS:
                if p["id"] == pid:
                    p["answers"].extend(extra)
        print("discord_custom.json overlay merged")
    except Exception as ex:
        print(f"WARN: discord_custom.json failed to merge: {ex}")

# ---------------------------------------------------------------- DeepSeek swarm verified additions
swarm_path = ROOT / "data" / "bank" / "swarm-additions.json"
if swarm_path.exists():
    swarm_data = json.load(open(swarm_path))
    pmap_tmp = {p["id"]: p for p in PROMPTS}
    for pid, al_list in swarm_data.get("aliases", {}).items():
        p = pmap_tmp.get(pid)
        if not p:
            continue
        used = {norm(a["canonical"]) for a in p["answers"]}
        for a in p["answers"]:
            used.update(norm(x) for x in a.get("aliases", []))
        by_canon = {a["canonical"]: a for a in p["answers"]}
        for item in al_list:
            c, al = item["canonical"], item["alias"]
            nal = norm(al)
            if c in by_canon and nal and nal not in used:
                by_canon[c].setdefault("aliases", []).append(al)
                used.add(nal)
    for pid, nw_list in swarm_data.get("newAnswers", {}).items():
        p = pmap_tmp.get(pid)
        if not p:
            continue
        used = {norm(a["canonical"]) for a in p["answers"]}
        for a in p["answers"]:
            used.update(norm(x) for x in a.get("aliases", []))
        for idx_s, item in enumerate(nw_list):
            nc = norm(item["canonical"])
            if not nc or nc in used:
                continue
            clean_al = []
            for x in item.get("aliases", []):
                nx = norm(x)
                if nx and nx != nc and nx not in used:
                    clean_al.append(x)
                    used.add(nx)
            ans_obj = dict(id=f"swarm-{pid}-{idx_s}", canonical=item["canonical"], tier=item["tier"])
            if item.get("detail"):
                ans_obj["detail"] = item["detail"]
            if clean_al:
                ans_obj["aliases"] = clean_al
            p["answers"].append(ans_obj)
            used.add(nc)

# Rebalance daily slots: broad theorem/inequality prompts fill `broad_theorem` instead of a second problem-hunter slot
for p in PROMPTS:
    if p.get("pack") == "theorems" and p.get("dailySlot") == "theory":
        p["dailySlot"] = "broad_theorem"
    elif p.get("dailySlot") == "imosl_hunter":
        p["dailySlot"] = "problem_hunter_2"

# Reduce `too_clever` frequency so it behaves like a rare "smartass trap" rather than a common penalty tier
KEEP_TOO_CLEVER = {
    "geo-theorem", "alg-theorem", "combo-theorem", "nt-theorem",
    "cauchy-fe", "named-inequality", "oly-slang-degen",
    "imo-gold-medalist", "imo-perfect-scorer", "imo-multi-gold",
    "famous-geometric-construction", "famous-olympiad-problem",
    "imo-problem-characters", "famous-special-integer",
}
for p in PROMPTS:
    if p.get("matchMode") == "number":
        continue
    if p["id"] not in KEEP_TOO_CLEVER:
        for a in p["answers"]:
            if a["tier"] == "too_clever":
                a["tier"] = "schooler"

# Apply explicit tierOverrides from swarm-additions.json (fixes theorem tier inversions like Poncelet vs Desargues)
if swarm_path.exists():
    swarm_ov = json.load(open(swarm_path)).get("tierOverrides", {})
    pmap_ov = {p["id"]: p for p in PROMPTS}
    for pid, cmap in swarm_ov.items():
        p = pmap_ov.get(pid)
        if not p:
            continue
        for a in p["answers"]:
            if a["canonical"] in cmap:
                a["tier"] = cmap[a["canonical"]]

# Krillion Tier Pyramid Calibrator: fix inverted curated prompts where Trivial+Standard dominate (>50% of prompt)
for p in PROMPTS:
    if p.get("matchMode") in ("number", "person", "imo_code", "imosl_code", "usamo_code") or p.get("rule"):
        continue
    ans = p["answers"]
    n = len(ans)
    if n < 24:
        continue
    by_t = {t: [a for a in ans if a["tier"] == t] for t in ("plankton", "schooler", "rare", "deep_cut", "krillion")}
    low_n = len(by_t["plankton"]) + len(by_t["schooler"])
    if len(by_t["plankton"]) <= 8 and low_n <= int(0.50 * n) and len(by_t["rare"]) >= 5 and len(by_t["deep_cut"]) >= 4:
        continue
    # Smoothly shift overflow from the tail of plankton -> schooler -> rare -> deep_cut -> krillion
    max_p = min(8, max(3, round(0.14 * n)))
    max_s = min(30, max(7, round(0.28 * n)))
    while len(by_t["plankton"]) > max_p:
        item = by_t["plankton"].pop()
        item["tier"] = "schooler"
        by_t["schooler"].insert(0, item)
    while len(by_t["schooler"]) > max_s:
        item = by_t["schooler"].pop()
        item["tier"] = "rare"
        by_t["rare"].insert(0, item)
    target_d = max(4, round(0.22 * n))
    target_k = max(2, min(12, round(0.08 * n)))
    while len(by_t["deep_cut"]) < target_d and len(by_t["rare"]) > max(5, round(0.25 * n)):
        item = by_t["rare"].pop()
        item["tier"] = "deep_cut"
        by_t["deep_cut"].insert(0, item)
    while len(by_t["krillion"]) < target_k and len(by_t["deep_cut"]) > 4:
        item = by_t["deep_cut"].pop()
        item["tier"] = "krillion"
        by_t["krillion"].insert(0, item)

# ---------------------------------------------------------------- assertions
fails = []
warns = []
feat = [p["id"] for p in PROMPTS if p.get("featuredClassic")]
if len(feat) != 7:
    fails.append(f"featuredClassic count is {len(feat)} ({feat}), expected 7")
expect_feat = {"geo-theorem","named-inequality","cauchy-fe","imo-host-year","imo-gold-medalist","imo-hard-problems","oly-slang-degen"}
if set(feat) != expect_feat:
    fails.append(f"featuredClassic set mismatch: {sorted(set(feat) ^ expect_feat)}")

CORE_TIERS = ["plankton", "schooler", "rare", "deep_cut", "krillion"]
for p in PROMPTS:
    n = len(p["answers"])
    if n < 10:
        fails.append(f"{p['id']}: only {n} answers")
    tiers = {a["tier"] for a in p["answers"]}
    if "krillion" not in tiers:
        fails.append(f"{p['id']}: no krillion answer")
    missing = [t for t in CORE_TIERS if t not in tiers]
    if missing:
        if p["id"] in ("imo-team-first", "imo-special-prize", "imo-perfect-scorer"):
            warns.append(f"{p['id']}: small factual set missing tiers {missing}")
        else:
            fails.append(f"{p['id']}: missing tiers {missing}")
    # dupe check
    seen = {}
    for a in p["answers"]:
        keys = {norm(a["canonical"])} | {norm(x) for x in a.get("aliases", [])}
        for k in keys:
            if k in seen:
                fails.append(f"{p['id']}: duplicate key {k!r} in {a['canonical']!r} and answer#{seen[k]}")
            seen.setdefault(k, a["id"])
    # short-alias check for non-person/non-code prompts
    if p["matchMode"] == "text":
        long_ones = []
        for a in p["answers"]:
            lens = [len(a["canonical"])] + [len(x) for x in a.get("aliases", [])]
            if min(lens) > 32:
                long_ones.append((a["canonical"], min(lens)))
        if long_ones:
            warns.append(f"{p['id']}: {len(long_ones)} answers need >32 chars: {long_ones[:4]}")
    # statement checks for problem hunters
    if p["matchMode"] in ("imosl_code", "imo_code", "usamo_code"):
        for a in p["answers"]:
            st = a.get("statement", "")
            if not st.strip():
                fails.append(f"{p['id']}: empty statement for {a['canonical']}")
            elif p.get("highlightTerm") and not re.search(p["highlightTerm"], st, re.I):
                fails.append(f"{p['id']}: statement for {a['canonical']} fails highlight regex")

# imo-hard-problems solve-count re-verify
for p in PROMPTS:
    if p["id"] == "imo-hard-problems":
        for a in p["answers"]:
            m = re.match(r"(\d+) P(\d+)$", a["canonical"])
            if not m:
                fails.append(f"imo-hard-problems: bad canonical {a['canonical']}")
                continue
            ps = perfect_solves(int(m.group(1)), int(m.group(2)))
            if ps is None or ps >= 15:
                fails.append(f"imo-hard-problems: {a['canonical']} solve count {ps} violates <15")

print("\n--- assertion results ---")
for w in warns:
    print("WARN:", w)
if fails:
    print("FAILURES:")
    for f in fails[:30]:
        print(" -", f)
    raise SystemExit(f"{len(fails)} assertion failures")
print("all assertions passed")

# ---------------------------------------------------------------- problem lookup
imosl_lookup = {}
for (y, label), r in sorted(sl.items()):
    imosl_lookup[f"{y} {label}"] = {"subject": r["problem_type"], "year": y, "code": label}
imo_lookup = {}
for ys_ in ystat:
    y = int(ys_)
    for num in range(1, 7):
        r = imo_rows.get((y, num))
        imo_lookup[f"{y} P{num}"] = {"year": y, "num": num,
                                     "perfectSolves": perfect_solves(y, num),
                                     "proposerCountry": proposer_of(r, y) if r else None}
usamo_lookup = {}
for (y, num), r in sorted(usamo_rows.items()):
    usamo_lookup[f"{y} P{num}"] = {"year": y, "num": num}
lookup = {"imosl": imosl_lookup, "imo": imo_lookup, "usamo": usamo_lookup}

# ---------------------------------------------------------------- write outputs
OUT.mkdir(parents=True, exist_ok=True)
meta = {
    "generatedAt": datetime.now(timezone.utc).isoformat(),
    "promptCount": len(PROMPTS),
    "totalAnswers": sum(len(p["answers"]) for p in PROMPTS),
    "imoslProblemCount": len(imosl_lookup),
    "imoProblemCount": len(imo_lookup),
    "usamoProblemCount": len(usamo_lookup),
    "imoGoldMedalistCount": len(golds),
    "imoEditionCount": len(editions),
    "imoTeamFirstCountryCount": len(tf),
    "imoPerfectScorerCount": nperfect,
    "imoSpecialPrizeCount": len(sp_answers),
    "sources": [
        "IMO Official Mirror (ryanbai1412/imo-mirror, MIT) \u2014 timeline, individual & country results, year statistics",
        "Project Numina olympiads dataset \u2014 IMO Shortlist 2006\u20132023, IMO compendium & notes, USAMO",
        "Curated Olympiad Bank \u2014 hand-written theorems, theory & culture prompts",
    ],
}
_overrides_path = bank.BANK / "prompt_text_overrides.json"
if _overrides_path.exists():
    _text_overrides = json.loads(_overrides_path.read_text())
    for _p in PROMPTS:
        _ov = _text_overrides.get(_p["id"])
        if _ov:
            for _k in ("title", "scopeNote", "placeholder"):
                if _k in _ov and isinstance(_ov[_k], str):
                    _p[_k] = _ov[_k]

# Add 1 Trivial-tier (plankton) clarifying example to vague / format-sensitive prompts
_VAGUE_PATTERNS = (
    "slang", "meme", "lore", "tradition", "archetype", "character", "technique",
    "strategy", "condition", "tool", "code", "abbreviation", "puzzle", "structure",
    "statement", "feature", "bash", "invariant", "monovariant", "config", "handout",
    "family", "way to", "culture", "trick", "fallacy", "paradox", "notation",
    "symbol", "word", "term", "nickname", "format", "ritual", "event", "game",
    "joke", "phrase", "quote", "mistake", "blunder", "rule", "law", "principle",
    "object", "property", "representation", "transform", "construction", "proof",
    "method", "approach", "heuristic", "concept", "idea", "phenomenon", "effect",
    "camp", "journal", "publication", "media", "website", "forum", "community",
)
_CLEAR_PREFIXES = (
    "name a country", "name an imo host", "name a city", "name a fields medalist",
    "name an abel", "name a mathematician", "name a woman mathematician",
    "name an ancient", "name a prime", "name a polygon", "name a polyhedron",
    "name a geometric shape", "name a special kind of", "name a geometry theorem",
    "name an algebra theorem", "name a combinatorics theorem", "name a number theory theorem",
    "name a named inequality", "name a triangle center", "name an imo gold",
)
_eg_added = 0
for _p in PROMPTS:
    _sn = (_p.get("scopeNote") or "").strip()
    _ph = (_p.get("placeholder") or "").strip()
    if "e.g." in _sn.lower() or "e.g." in _ph.lower():
        continue
    if _p.get("answerKind") == "problem":
        continue
    _title_l = (_p.get("title") or "").lower()
    if any(_title_l.startswith(pref) for pref in _CLEAR_PREFIXES):
        continue
    _blob = f"{_p['id']} {_title_l}".lower()
    if not any(tok in _blob for tok in _VAGUE_PATTERNS):
        continue
    _plankton = [
        a["canonical"] for a in _p.get("answers", [])
        if a.get("tier") == "plankton"
        and isinstance(a.get("canonical"), str)
        and 2 <= len(a["canonical"]) <= 28
        and "(" not in a["canonical"]
    ]
    if not _plankton:
        continue
    _ex = _plankton[0]
    _base = _sn.rstrip(".")
    _p["scopeNote"] = f"{_base} (e.g. {_ex})." if _base else f"e.g. {_ex}."
    _eg_added += 1
print(f"Added 1 Trivial clarifying example to {_eg_added} vague/format-sensitive prompts")

with open(OUT / "prompts.json", "w") as f:
    json.dump(PROMPTS, f, ensure_ascii=False, separators=(",", ":"))
with open(OUT / "problem_lookup.json", "w") as f:
    json.dump(lookup, f, ensure_ascii=False, separators=(",", ":"))
with open(OUT / "meta.json", "w") as f:
    json.dump(meta, f, ensure_ascii=False, indent=1)

with open(bank.BASE, "w") as f:
    json.dump(BANK_BASE, f, ensure_ascii=False, separators=(",", ":"))
with open(bank.BANK / "reports" / "_merge.json", "w") as f:
    json.dump(BANK_LOG, f, ensure_ascii=False, indent=1)
if BANK_LOG:
    print("\n=== ANSWER BANK OVERLAY (details in data/bank/reports/_merge.json) ===")
    for pid, st in BANK_LOG.items():
        print(f"{pid:<26} +{st['added']:>5} added, {len(st['duplicates'])} duplicates, {len(st['invalid'])} invalid, "
              f"{len(st['aliases_dropped'])} aliases dropped, {st['tiers_changed']} tiers changed, {len(st['tiers_unknown'])} unknown tier names")

# ---------------------------------------------------------------- summary
print("\n=== PROMPT SUMMARY ===")
print(f"{'id':<26} {'n':>5}  tier breakdown (P/TC/S/R/DC/K)  samples")
total = 0
for p in sorted(PROMPTS, key=lambda x: x["id"]):
    tc = {t: 0 for t in TIERS}
    for a in p["answers"]:
        tc[a["tier"]] += 1
    total += len(p["answers"])
    def samp(t):
        xs = [a["canonical"] for a in p["answers"] if a["tier"] == t]
        return xs[0] if xs else "-"
    print(f"{p['id']:<26} {len(p['answers']):>5}  {tc['plankton']:>3}/{tc['too_clever']:>3}/{tc['schooler']:>3}/{tc['rare']:>3}/{tc['deep_cut']:>3}/{tc['krillion']:>3}  P:{samp('plankton')[:28]} | TC:{samp('too_clever')[:26]} | K:{samp('krillion')[:26]}")
print(f"\nTOTAL prompts: {len(PROMPTS)}, answers: {total}")
import os
for fn in ("prompts.json", "problem_lookup.json", "meta.json"):
    sz = os.path.getsize(OUT / fn)
    print(f"{fn}: {sz:,} bytes ({sz/1024/1024:.2f} MB)")
