#!/usr/bin/env python3
"""Build bank entries from MathWorld-only pages (mathworld_parsed.json).

Subject mapping from DC.Subject paths. Dedupe against wikipedia candidates, existing bank,
and the already-built wikipedia bank entries. Writes review-mw.txt and mathworld entries json.
"""
import html as htmllib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import bank as banklib  # noqa: E402

import curation  # noqa: E402
import mw_curation  # noqa: E402

PROMPTS = {"geo": "geo-theorem", "alg": "alg-theorem", "combo": "combo-theorem",
           "nt": "nt-theorem", "ineq": "named-inequality"}


def subj_of(v):
    if not v["subjects"]:
        return None
    path = v["subjects"][0]
    low = path.lower()
    if low.startswith("mathematics:geometry"):
        return "geo"
    if low.startswith("mathematics:number theory"):
        return "nt"
    if low.startswith("mathematics:discrete mathematics"):
        return "combo"
    if low.startswith("mathematics:algebra"):
        return "alg"
    return None


def clean_detail(content, title):
    if not content:
        return ""
    t = content
    # strip leading notebook/download junk
    t = re.sub(r"^(?:DOWNLOAD Mathematica Notebook|Download Wolfram Notebook)\s*", "", t)
    # strip leading title repetition
    t = re.sub(r"^" + re.escape(title).replace("\\ ", "\\s*") + r"\s*", "", t, flags=re.I)
    # first sentence or two
    m = re.search(r"(?<=[a-z0-9\)])\.(?:\s|$)", t)
    s = t[: m.end()] if m else t
    if len(s) < 60 and m:
        m2 = re.search(r"(?<=[a-z0-9\)])\.(?:\s|$)", t[m.end():])
        if m2:
            s = t[: m.end() + m2.end()]
    s = re.sub(r"\s+", " ", s).strip()
    # drop naming preamble 'X theorem states that'
    m3 = re.search(r"\b(?:states|says|implies) that\b\s*", s, re.I)
    if m3 and m3.start() < 90:
        s2 = s[m3.end():]
        if len(s2) > 24:
            s = s2
    s = s.rstrip(".")
    # drop latex-ish Delta, deg artifacts
    s = re.sub(r"\bdeg\b", "°", s)
    if len(s) > 160:
        for cut in (" which ", " where ", "; ", ", and ", ". "):
            i = s.find(cut, 60)
            if 0 < i < 155:
                s = s[:i]
                break
    if len(s) > 160:
        i = s.rfind(" ", 60, 158)
        s = (s[:i] if i > 0 else s[:158]).rstrip(" ,;:-")
    if s and s[0].islower():
        s = s[0].upper() + s[1:]
    return s


def norm_mw_title(t):
    return htmllib.unescape(t).strip()


def main():
    mw = json.load(open(HERE / "mathworld_parsed.json"))
    only = json.load(open(HERE / "mathworld_only.json"))
    existing = json.load(open(HERE / "existing_keys.json"))
    cand = json.load(open(HERE / "candidates.json"))

    # keys already covered by wikipedia candidates (rough, to avoid dupes across waves)
    wikkeys = {}
    for t in cand:
        tt = re.sub(r"\s*\([^()]*\)\s*$", "", t.replace("_", " "))
        for k in banklib.keys_of(tt):
            wikkeys.setdefault(k, tt)

    out = {pid: [] for pid in PROMPTS.values()}
    review_rows = []
    skips = {}
    for slug in sorted(only):
        v = mw.get(slug)
        if not v:
            skips[slug] = "no page"
            continue
        title = norm_mw_title(v["title"])
        if mw_curation.is_excluded(slug, title):
            skips[slug] = "excluded"
            continue
        subj = mw_curation.SUBJECT_OVERRIDES.get(slug) or subj_of(v)
        if subj is None and re.search(r"Inequality|Inequalities$", slug):
            subj = "ineq"
        if subj not in PROMPTS:
            skips[slug] = "no subject"
            continue
        canon = mw_curation.CANON.get(slug) or title
        # dedupe vs existing bank + wikipedia wave
        keys = banklib.keys_of(canon)
        hit = None
        for pid in PROMPTS.values():
            for k in keys:
                if k in existing[pid]["keys"]:
                    hit = "inbank:" + existing[pid]["keys"][k]
                    break
        if not hit:
            for k in keys:
                if k in wikkeys:
                    hit = "wiki:" + wikkeys[k]
                    break
        if hit:
            skips[slug] = hit
            continue
        detail = mw_curation.DETAIL.get(slug) or clean_detail(v.get("content", ""), title)
        if len(detail) < 20:
            skips[slug] = "no detail"
            continue
        tier = mw_curation.TIER.get(slug, "deep_cut")
        aliases = list(mw_curation.ALIASES.get(slug, []))
        entry = {"canonical": canon, "tier": tier, "detail": detail,
                 "source": "https://mathworld.wolfram.com/" + slug + ".html"}
        if aliases:
            entry["aliases"] = aliases
        out[PROMPTS[subj]].append(entry)
        review_rows.append((subj, slug, entry))

    with open(HERE / "review-mw.txt", "w") as f:
        for subj, slug, e in sorted(review_rows, key=lambda z: (z[0], z[2]["canonical"])):
            f.write("%s\t%s\t%s\t%s\n" % (subj, e["tier"] if False else e["tier"], e["canonical"] + " | " + slug, e["detail"]))
    for pid in out:
        print("%-18s %4d mw entries" % (pid, len(out[pid])))
    sc = {}
    for v in skips.values():
        sc[v.split(":")[0]] = sc.get(v.split(":")[0], 0) + 1
    print("skips:", sc)
    with open(HERE / "mw-skips.txt", "w") as f:
        for s, v in sorted(skips.items()):
            f.write("%s\t%s\n" % (v, s))
    json.dump({pid: entries for pid, entries in out.items()}, open(HERE / "mw_entries.json", "w"), indent=1)


if __name__ == "__main__":
    main()
