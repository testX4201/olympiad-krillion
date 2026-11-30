#!/usr/bin/env python3
"""Build the theorem answer banks from candidates + extracts + curation tables.

Reads:  candidates.json, wiki-extracts/extracts.json, curation.py, existing_keys.json
Writes: review.txt (a flat review listing) and, with --write, the final bank JSONs in
        data/bank/answers/<prompt-id>/theorems-*.json

Pipeline: resolve redirects -> exclude -> classify -> dedupe -> canonical/detail/alias/tier.
"""
import json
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


def load():
    cand = json.load(open(HERE / "candidates.json"))
    ext = json.load(open(HERE / "wiki-extracts" / "extracts.json"))
    existing = json.load(open(HERE / "existing_keys.json"))
    return cand, ext, existing


def resolve(cand, ext):
    """Merge entries that redirect to the same article. Returns {resolved_title: candidate-info}."""
    out = {}
    for title, e in cand.items():
        title = title.replace("_", " ")
        x = ext.get(title, {})
        rt = x.get("resolved_title") or title
        if rt in out:
            # merge evidence
            o = out[rt]
            for c in e["cats"]:
                if c not in o["cats"]:
                    o["cats"].append(c)
            for s in e["sections"]:
                if s not in o["sections"]:
                    o["sections"].append(s)
            for k, v in e.get("votes", {}).items():
                o["votes"][k] = o["votes"].get(k, 0) + v
            o["aka"].append(title)
        else:
            o = dict(e)
            o["votes"] = dict(e.get("votes", {}))
            o["aka"] = [title] if title != rt else []
            out[rt] = o
    # recompute subject after merge
    for rt, o in out.items():
        if o["votes"]:
            o["subject"] = max(o["votes"], key=o["votes"].get)
    return out


def main():
    cand, ext, existing = load()
    res = resolve(cand, ext)
    rows = []
    for rt, e in sorted(res.items()):
        x = ext.get(rt) or next((ext[a] for a in e["aka"] if a in ext), {})
        extract = x.get("extract", "") if x else ""
        subj = curation.SUBJECT_OVERRIDES.get(rt) or e.get("subject")
        rows.append({
            "title": rt,
            "aka": e["aka"],
            "subject": subj,
            "extract": extract,
            "cats": e["cats"],
            "sections": e["sections"],
            "missing": x.get("missing", True) if x else True,
        })

    # classify review buckets
    stats = {"total": len(rows)}
    json.dump(rows, open(HERE / "resolved.json", "w"), indent=1)
    print("resolved candidates:", len(rows))
    have_extract = sum(1 for r in rows if r["extract"])
    print("with extract:", have_extract)


if __name__ == "__main__":
    main()
