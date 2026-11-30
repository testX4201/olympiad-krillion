#!/usr/bin/env python3
"""Parse downloaded MathWorld pages: subject paths, title, first content paragraphs
(text merged with math alt-text). Writes mathworld_parsed.json.
"""
import html as htmllib
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent


def parse_page(path):
    raw = open(path, encoding="utf-8", errors="replace").read()
    subs = re.findall(r'name="DC.Subject" scheme="MathWorld" content="([^"]+)"', raw)
    msc = re.findall(r'name="DC.Subject" scheme="MSC_2000" content="([^"]+)"', raw)
    m = re.search(r"<h1[^>]*>(.*?)</h1>", raw, re.S)
    title = re.sub(r"<[^>]+>", "", m.group(1)).strip() if m else path.stem

    def img_repl(mm):
        a = re.search(r'alt="([^"]*)"', mm.group(0))
        if a:
            return " " + htmllib.unescape(a.group(1)).strip() + " "
        return " "

    # the statement lives right after the H1 inside the entry content
    content = ""
    m2 = re.search(r"</h1>(.{0,9000}?)(?:See also|References|Weisstein,|\bCITE THIS PAGE\b)", raw, re.S)
    if m2:
        chunk = m2.group(1)
        chunk = re.sub(r"<script.*?</script>", " ", chunk, flags=re.S)
        chunk = re.sub(r"<style.*?</style>", " ", chunk, flags=re.S)
        chunk = re.sub(r"<img[^>]*>", img_repl, chunk)
        txt = re.sub(r"<[^>]+>", " ", chunk)
        txt = htmllib.unescape(txt)
        txt = re.sub(r"\s+", " ", txt).strip()
        # drop leading slug (the page name repeated) and nav junk
        txt = re.sub(r"^" + re.escape(path.stem) + r"\s*", "", txt)
        txt = re.sub(r"^Download Wolfram Notebook\s*", "", txt)
        content = txt.strip()
    return {"subjects": subs, "msc": msc, "title": title, "content": content,
            "paras": [content]}


def main():
    out = {}
    for f in sorted((HERE / "mw-pages").glob("*.html")):
        out[f.stem] = parse_page(f)
    json.dump(out, open(HERE / "mathworld_parsed.json", "w"), indent=1)
    # subject distribution
    dist = {}
    for slug, v in out.items():
        s = v["subjects"][0] if v["subjects"] else "?"
        top = ":".join(s.split(":")[:2])
        dist[top] = dist.get(top, 0) + 1
    for k, n in sorted(dist.items(), key=lambda kv: -kv[1]):
        print("%-60s %4d" % (k, n))


if __name__ == "__main__":
    main()
