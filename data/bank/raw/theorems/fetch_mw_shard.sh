#!/bin/bash
# fetch one shard of mathworld pages: $1 = shard file
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) KrillionBankBuilder/0.1 (local research)"
while read -r slug; do
  [ -z "$slug" ] && continue
  out="mw-pages/$slug.html"
  [ -s "$out" ] && continue
  for attempt in 1 2 3; do
    code=$(curl -sL -A "$UA" -o "$out" -w "%{http_code}" --max-time 40 "https://mathworld.wolfram.com/$slug.html")
    [ "$code" = "200" ] && break
    sleep $((attempt * 3))
  done
  if [ "$code" != "200" ]; then rm -f "$out"; echo "FAIL $slug $code"; fi
  sleep 0.4
done < "$1"
echo "shard $1 done"
