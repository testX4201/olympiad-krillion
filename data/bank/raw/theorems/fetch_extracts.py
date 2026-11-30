#!/usr/bin/env python3
"""Fetch Wikipedia intro extracts for a list of titles, 20 per API call.

Input: titles_to_fetch.txt (one title per line). Output: wiki-extracts/extracts.json
{title: {"extract": ..., "pageid": ..., "missing": bool}}
Incremental: already-fetched titles are skipped.
"""
import json
import subprocess
import time
import urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent
UA = "KrillionBankBuilder/0.1 (local research)"
API = "https://en.wikipedia.org/w/api.php"


def curl_get(url):
    out = subprocess.run(["curl", "-sL", "-A", UA, url], capture_output=True, timeout=90)
    return out.stdout.decode("utf-8", "replace")


def api_get(params):
    q = dict(params, format="json", formatversion="2")
    url = API + "?" + urllib.parse.urlencode(q)
    for attempt in range(6):
        text = curl_get(url)
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            wait = 5 * (attempt + 1)
            print("   (retry in %ds)" % wait)
            time.sleep(wait)
    raise RuntimeError("failed: " + url[:100])


def main():
    titles = [l.strip() for l in open(HERE / "titles_to_fetch.txt") if l.strip()]
    out = {}
    cache = HERE / "wiki-extracts" / "extracts.json"
    if cache.exists():
        out = json.load(open(cache))
    todo = [t for t in titles if t not in out]
    print("%d titles, %d cached, %d to fetch" % (len(titles), len(out), len(todo)))
    for i in range(0, len(todo), 20):
        batch = todo[i:i + 20]
        data = api_get({
            "action": "query", "prop": "extracts|info",
            "exintro": "1", "explaintext": "1", "exsentences": "3",
            "redirects": "1", "titles": "|".join(batch),
        })
        # redirects: map normalized/redirected titles back
        back = {}
        for r in data.get("query", {}).get("redirects", []):
            back[r["to"]] = r["from"]
        for n in data.get("query", {}).get("normalized", []):
            back[n["to"]] = n["from"]
        for p in data.get("query", {}).get("pages", []):
            t = p["title"]
            src = back.get(t, t)
            rec = {
                "extract": p.get("extract", ""),
                "pageid": p.get("pageid"),
                "missing": "missing" in p,
                "resolved_title": t,
            }
            out[src] = rec
            if src != t:
                out[t] = rec
        # titles absent from response (badchars etc.)
        for t in batch:
            if t not in out:
                out[t] = {"extract": "", "pageid": None, "missing": True, "resolved_title": t}
        json.dump(out, open(cache, "w"), indent=1)
        print("fetched %d/%d" % (min(i + 20, len(todo)), len(todo)))
        time.sleep(1.5)
    print("done. total cached:", len(out))


if __name__ == "__main__":
    main()
