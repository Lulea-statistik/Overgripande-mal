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
controls={"2580":[786,707,874,843,944,827,780,855,827,847,1025,973],"0000":[1102,1098,1129,1074,1057,1069,1049,1017,1020,1037,1050,1067]}
candidates={m["id"]:m for m in read("/kpi?title="+urllib.parse.quote("Anmälda våldsbrott"))}
print("VIOLENT CRIME CANDIDATES",len(candidates),flush=True)
if not candidates: raise ValueError("No matching KPI")
for k,m in candidates.items():
    print("KPI",json.dumps(m,ensure_ascii=False),flush=True)
    for area in ("2580","0025","0000"):
        vals={}
        seen=set()
        for item in read("/data/municipality/"+area+"/kpi/"+k):
            if item.get("kpi")!=k or str(item.get("municipality"))!=area: raise ValueError("Unexpected KPI identity")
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
            if not math.isfinite(val) or val<0: raise ValueError("Invalid crime value")
            vals[y]=val
        print("SERIES",k,area,json.dumps(vals),flush=True)
        if area in controls:
            diffs={y:round(vals[y]-v,4) if y in vals else None for y,v in zip(range(2014,2026),controls[area])}
            print("CONTROLS",k,area,json.dumps(diffs),flush=True)
