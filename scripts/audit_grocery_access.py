import json, urllib.request, urllib.parse, math
ROOT="https://api.kolada.se/v3"
def read(path):
    url=ROOT+path
    rows=[]
    for _ in range(100):
        with urllib.request.urlopen(url,timeout=60) as response:
            d=json.load(response)
        rows.extend(d["values"])
        nxt=d.get("next_page")
        if not nxt: return rows
        url=urllib.parse.urljoin(url,nxt)
        if not url.startswith(ROOT+"/"): raise ValueError("Unexpected pagination URL")
    raise ValueError("Too many pages")
k="N07530"
meta=read("/kpi/"+k)
if len(meta)!=1 or meta[0].get("id")!=k: raise ValueError("Wrong metadata")
print("KPI",json.dumps(meta[0],ensure_ascii=False),flush=True)
title=meta[0]["title"].casefold()
desc=meta[0]["description"].casefold()
if not all(t in title for t in ("dagligvarubutik","2 km","andel")) or not all(t in desc for t in ("tillväxtverket","pipos")): raise ValueError("Definition mismatch")
controls={"2580":{2017:73.7,2018:73.6,2022:73.6,2023:73.5,2024:74.0,2025:73.2},"0000":{2017:78.3,2018:78.3,2022:78.3,2023:78.3,2024:78.7,2025:78.1}}
for area in ("2580","0025","0000"):
    a=read("/municipality/"+area)
    print("AREA",json.dumps(a,ensure_ascii=False),flush=True)
    vals={}
    for item in read("/data/municipality/"+area+"/kpi/"+k):
        if item.get("kpi")!=k or str(item.get("municipality"))!=area: raise ValueError("Wrong identity")
        y=int(item["period"])
        if y<2010: continue
        totals=[v for v in item["values"] if v.get("gender")=="T"]
        if len(totals)!=1: continue
        v=totals[0]
        if v.get("isdeleted") or v.get("value") is None or v.get("status") in ("Privacy","Missing"): continue
        val=float(v["value"])
        if not math.isfinite(val) or not 0<=val<=100 or y in vals: raise ValueError("Invalid or duplicate observation")
        vals[y]=val
    print("SERIES",area,json.dumps(vals),flush=True)
    for y,c in controls.get(area,{}).items():
        v=vals.get(y)
        print("CONTROL",area,y,v,c,"MATCH" if v is not None and abs(v-c)<0.050001 else "DIFFERENCE",flush=True)
    print("MISSING",area,[y for y in range(2010,2026) if y not in vals],flush=True)
print("Audit only: no substitution, imputation or production publication.",flush=True)
