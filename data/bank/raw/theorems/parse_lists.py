#!/usr/bin/env python3
"""Parse the wikitext of 'List of theorems' / 'List of lemmas' into
{title: [sections]} so the subject classification comes from the list itself.

Writes list_pages_parsed.json: {page: {section: [linked titles]}}
"""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent

LINK_RE = re.compile(r"\[\[([^\]|]+)(?:\|[^\]]*)?\]\]")
SEC_RE = re.compile(r"^(==+)\s*([^=]+?)\s*==+\s*$", re.M)


def parse(wt):
    sections = {}
    parts = SEC_RE.split(wt)
    # parts: [pre, ==, name, body, ==, name, body, ...]
    cur = "intro"
    sections[cur] = []
    i = 1
    # simpler: iterate over matches and slice
    matches = list(SEC_RE.finditer(wt))
    chunks = [("intro", wt[: matches[0].start()] if matches else wt)]
    for j, m in enumerate(matches):
        name = m.group(2).strip()
        start = m.end()
        end = matches[j + 1].start() if j + 1 < len(matches) else len(wt)
        chunks.append((name, wt[start:end]))
    out = {}
    for name, body in chunks:
        titles = []
        for line in body.splitlines():
            if not line.lstrip().startswith("*"):
                continue
            # first link on the bullet line is the entry; later ones are subject annotations
            lm = LINK_RE.search(line)
            if not lm:
                continue
            t = lm.group(1).strip()
            if t.startswith(("Category:", "File:", "Image:")):
                continue
            if "#" in t:
                t = t.split("#", 1)[0]
            if t:
                titles.append(t)
        if titles:
            out[name] = titles
    return out


def main():
    res = {}
    for f in sorted((HERE / "wiki-pages").glob("*.json")):
        try:
            d = json.load(open(f))
        except json.JSONDecodeError:
            print(f.name, "unreadable (rate limited?) - skipping")
            continue
        if "parse" not in d:
            print(f.name, "no parse key - skipping")
            continue
        wt = d["parse"]["wikitext"]["*"]
        res[f.stem] = parse(wt)
        n = sum(len(v) for v in res[f.stem].values())
        print("%-35s %4d links in %d sections" % (f.stem, n, len(res[f.stem])))
    json.dump(res, open(HERE / "list_pages_parsed.json", "w"), indent=1)


if __name__ == "__main__":
    main()
