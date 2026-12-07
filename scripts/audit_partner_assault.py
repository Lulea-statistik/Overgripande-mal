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
candidates={}
for term in ("misshandelsbrott mot kvinna","parrelation"):
    for m in read("/kpi?title="+urllib.parse.quote(term)):
        candidates[m["id"]]=m
print("CANDIDATES",len(candidates),flush=True)
for k,m in candidates.items():
    print("KPI",json.dumps(m,ensure_ascii=False),flush=True)
    title=m.get("title","").casefold()
    if not all(t in title for t in ("misshandel","kvinna","inomhus","parrelation")): continue
    for area in ("2580","0025","0000"):
        vals={}
        seen=set()
        for item in read("/data/municipality/"+area+"/kpi/"+k):
            if item.get("kpi")!=k or str(item.get("municipality"))!=area: raise ValueError("Unexpected identity")
            y=int(item["period"])
            if y<2010: continue
            if y in seen: raise ValueError("Duplicate year")
            seen.add(y)
            totals=[v for v in item["values"] if v.get("gender")=="T"]
            if len(totals)!=1: continue
            v=totals[0]
            raw=v.get("value")
            if v.get("isdeleted") or raw is None or v.get("status") in ("Privacy","Missing"): continue
            val=float(raw)
            if not math.isfinite(val) or val<0: raise ValueError("Invalid value")
            vals[y]=val
        print("SERIES",k,area,json.dumps(vals),flush=True)
        if area in ("2580","0000"):
            print("REPORT CONTROL 2022",k,area,vals.get(2022),"expected 107",flush=True)
print("Audit only: no substitution, averaging or publication.",flush=True)
