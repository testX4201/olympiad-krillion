#!/usr/bin/env python3
"""Fetch the national-MO sites linked from imo-official.org/countries.aspx for audit/source use."""
import json, subprocess, pathlib, concurrent.futures, re, html
ROOT=pathlib.Path(__file__).parent
rows=json.load(open(ROOT/'imo_country_sites.json'))
outdir=ROOT/'mo_sites'; outdir.mkdir(exist_ok=True)

def fetch(r):
    code=r['code']; url=r['site']
    if not url: return {**r,'ok':False,'error':'no site'}
    path=outdir/(code+'.html')
    cmd=['curl','-L','--max-time','12','--connect-timeout','5','-A','KrillionBankBuilder/0.1 (local research)','-o',str(path),'-w','%{http_code} %{url_effective}',url]
    p=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
    text=''
    try: text=path.read_text(errors='ignore')[:200000]
    except Exception: pass
    title=''
    m=re.search(r'<title[^>]*>(.*?)</title>',text,re.I|re.S)
    if m: title=html.unescape(re.sub(r'\s+',' ',re.sub('<[^>]+>','',m.group(1)))).strip()
    h1=''
    m=re.search(r'<h1[^>]*>(.*?)</h1>',text,re.I|re.S)
    if m: h1=html.unescape(re.sub(r'\s+',' ',re.sub('<[^>]+>','',m.group(1)))).strip()
    desc=''
    m=re.search(r'<meta[^>]+(?:name|property)=["\'](?:description|og:description)["\'][^>]+content=["\']([^"\']+)',text,re.I|re.S)
    if m: desc=html.unescape(m.group(1)).strip()
    return {**r,'ok':p.returncode==0 and path.exists() and path.stat().st_size>100,'curl':p.stdout.strip(),'title':title,'h1':h1,'description':desc,'bytes':path.stat().st_size if path.exists() else 0}
with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
    results=list(ex.map(fetch,rows))
json.dump(results,open(ROOT/'imo_mo_site_titles.json','w'),ensure_ascii=False,indent=2)
for x in results:
    if x['site']:
        print(f"{x['code']:3} {x['country'][:28]:28} ok={x['ok']} {x['title'][:100]!r} h1={x['h1'][:70]!r}")
