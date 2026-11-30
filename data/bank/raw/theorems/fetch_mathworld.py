#!/usr/bin/env python3
"""Fetch MathWorld entry pages for mathworld_only.json slugs.
Saves raw HTML to mw-pages/<slug>.html. Incremental. Polite: ~1s between requests.
"""
import json
import subprocess
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "mw-pages"
OUT.mkdir(exist_ok=True)
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) KrillionBankBuilder/0.1 (local research)"


def main():
    only = json.load(open(HERE / "mathworld_only.json"))
    todo = [s for s in sorted(only) if not (OUT / (s + ".html")).exists()]
    print(len(todo), "pages to fetch")
    n = 0
    for slug in todo:
        url = "https://mathworld.wolfram.com/" + slug + ".html"
        for attempt in range(4):
            r = subprocess.run(["curl", "-sL", "-A", UA, "-o", str(OUT / (slug + ".html")), "-w", "%{http_code}", url],
                               capture_output=True, timeout=60)
            code = r.stdout.decode().strip()
            if code == "200":
                break
            time.sleep(4 * (attempt + 1))
        n += 1
        if n % 50 == 0:
            print("fetched", n, "/", len(todo))
        if code != "200":
            print("FAIL", slug, code)
            (OUT / (slug + ".html")).unlink(missing_ok=True)
        time.sleep(0.8)
    print("done")


if __name__ == "__main__":
    main()
