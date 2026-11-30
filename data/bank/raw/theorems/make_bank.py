#!/usr/bin/env python3
"""Build the theorem answer banks from candidates + extracts + curation tables.

Usage:
  python3 make_bank.py            build + write the bank JSONs and print stats
  python3 make_bank.py --review   write review-<subject>.txt listings instead
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent.parent   # project root
sys.path.insert(0, str(ROOT / "scripts"))
import bank as banklib  # noqa: E402

from names import canonicalize, decode  # noqa: E402
from compress import compress_detail  # noqa: E402
import curation  # noqa: E402

PROMPTS = {"geo": "geo-theorem", "alg": "alg-theorem", "combo": "combo-theorem",
           "nt": "nt-theorem", "ineq": "named-inequality"}
WIKI = "https://en.wikipedia.org/wiki/"


def load():
    cand = json.load(open(HERE / "candidates.json"))
    ext = json.load(open(HERE / "wiki-extracts" / "extracts.json"))
    existing = json.load(open(HERE / "existing_keys.json"))
    return cand, ext, existing


def resolve(cand, ext):
    """Merge entries that redirect to the same article."""
    out = {}
    for title, e in cand.items():
        title = title.replace("_", " ")
        x = ext.get(title, {})
        rt = x.get("resolved_title") or title
        rt = rt.replace("_", " ")
        if rt in out:
            o = out[rt]
            for c in e["cats"]:
                if c not in o["cats"]:
                    o["cats"].append(c)
            for s in e["sections"]:
                if s not in o["sections"]:
                    o["sections"].append(s)
            for k, v in e.get("votes", {}).items():
                o["votes"][k] = o["votes"].get(k, 0) + v
            if title != rt and title not in o["aka"]:
                o["aka"].append(title)
        else:
            o = dict(e)
            o["votes"] = dict(e.get("votes", {}))
            o["aka"] = [title] if title != rt else []
            out[rt] = o
    for rt, o in out.items():
        if o["votes"]:
            o["subject"] = max(o["votes"], key=o["votes"].get)
    return out


def wiki_url(title):
    return WIKI + title.replace(" ", "_")


def build_rows():
    cand, ext, existing = load()
    res = resolve(cand, ext)
    rows = []
    for rt, e in sorted(res.items()):
        x = ext.get(rt)
        if x is None or not x.get("extract"):
            # try akas
            for a in e["aka"]:
                if a in ext and ext[a].get("extract"):
                    x = ext[a]
                    break
        extract = x.get("extract", "") if x else ""
        subj = curation.SUBJECT_OVERRIDES.get(rt) or e.get("subject")
        rows.append({
            "title": rt,
            "aka": e.get("aka", []),
            "subject": subj,
            "extract": extract,
            "missing": (x or {}).get("missing", True),
            "cats": e.get("cats", []),
        })
    return rows, existing


def make_entry(row, existing_keys):
    """Turn one resolved row into a bank entry, or None if it should be skipped, or a skip-reason string."""
    rt = row["title"]
    if curation.is_excluded(rt):
        return "excluded"
    subj = row["subject"]
    if subj not in PROMPTS:
        return "no subject"
    if not row["extract"] and rt not in curation.DETAIL:
        return "no extract"
    canon = curation.CANON_OVERRIDES.get(rt) if hasattr(curation, "CANON_OVERRIDES") else None
    canon = canon or canonicalize(rt)
    detail = curation.DETAIL.get(rt) or compress_detail(rt, row["extract"])
    tier = curation.TIER.get(rt, "deep_cut")
    aliases = list(curation.ALIASES.get(rt, []))
    # redirect aka's as aliases when they add a new key
    canon_keys = banklib.keys_of(canon)
    for a in row["aka"]:
        a = re.sub(r"\s*\([^()]*\)\s*$", "", a).strip()
        if not a or len(a) < 3:
            continue
        ak = banklib.keys_of(a)
        if not any(k in canon_keys for k in ak):
            ca = canonicalize(a)
            if ca != canon and ca not in aliases and len(ca) < 60:
                aliases.append(ca)
                canon_keys |= ak
    entry = {"canonical": canon, "tier": tier, "detail": detail,
             "source": wiki_url(rt)}
    if aliases:
        entry["aliases"] = aliases
    return entry, subj


def main():
    rows, existing = build_rows()
    out = {pid: [] for pid in PROMPTS.values()}
    skips = {}
    seen_keys = {PROMPTS[p]: dict(existing[PROMPTS[p]]["keys"]) for p in PROMPTS}
    review = {PROMPTS[p]: [] for p in PROMPTS}
    for row in rows:
        r = make_entry(row, existing)
        if isinstance(r, str) or r is None:
            skips[row["title"]] = r or "?"
            continue
        entry, subj = r
        pid = PROMPTS[subj]
        # dedupe within prompt (existing + own output)
        keys = set()
        for f in [entry["canonical"]] + entry.get("aliases", []):
            keys |= banklib.keys_of(f)
        clash = next((seen_keys[pid][k] for k in keys if k in seen_keys[pid]), None)
        if clash:
            skips[row["title"]] = "dup of " + clash
            continue
        for k in keys:
            seen_keys[pid][k] = entry["canonical"]
        out[pid].append(entry)
        review[pid].append((row["title"], entry))
        # cross-listing
        for extra in curation.CROSS.get(row["title"], []):
            pid2 = PROMPTS[extra]
            keys2 = set()
            for f in [entry["canonical"]] + entry.get("aliases", []):
                keys2 |= banklib.keys_of(f)
            clash2 = next((seen_keys[pid2][k] for k in keys2 if k in seen_keys[pid2]), None)
            if not clash2:
                for k in keys2:
                    seen_keys[pid2][k] = entry["canonical"]
                out[pid2].append(dict(entry))
                review[pid2].append((row["title"], entry))

    if "--review" in sys.argv:
        for pid, lines in review.items():
            with open(HERE / ("review-" + pid + ".txt"), "w") as f:
                for title, e in sorted(lines, key=lambda z: z[1]["canonical"].lower()):
                    f.write("%s\t%s\t%s\t%s\n" % (e["tier"], e["canonical"], title, e["detail"]))
        print("review files written")
    nskip = {}
    for v in skips.values():
        nskip[v.split()[0]] = nskip.get(v.split()[0], 0) + 1
    for pid in out:
        print("%-18s %4d entries" % (pid, len(out[pid])))
    print("skips:", nskip)
    json.dump({k: sorted([t for t, v in skips.items()], key=str.lower) for k in []}, open("/dev/null", "w")) if False else None
    with open(HERE / "skips.txt", "w") as f:
        for t, v in sorted(skips.items(), key=lambda z: z[0].lower()):
            f.write("%s\t%s\n" % (v, t))

    if "--write" in sys.argv:
        for pid, entries in out.items():
            if not entries:
                continue
            d = ROOT / "data" / "bank" / "answers" / pid
            d.mkdir(parents=True, exist_ok=True)
            with open(d / "theorems-wikipedia.json", "w") as f:
                json.dump(entries, f, indent=1, ensure_ascii=False)
            print("wrote", pid, len(entries))


if __name__ == "__main__":
    main()
