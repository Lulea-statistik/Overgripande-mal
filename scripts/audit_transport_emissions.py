import json, urllib.request, urllib.parse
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
for term in ("växthusgaser transporter","utsläpp till luft av växthusgaser","transporter"):
    for item in read("/kpi?title="+urllib.parse.quote(term)):
        title=item.get("title","").casefold()
        if "transport" in title and ("växthusgas" in title or "co2" in title or "koldioxid" in title):
            candidates[item["id"]]=item
controls={"2580":[2.51,2.44,2.27,2.07,2.05,1.86,1.79,1.59,1.76,2.30],"0000":[1.91,1.81,1.75,1.66,1.64,1.49,1.48,1.33,1.32,1.59]}
print("TRANSPORT KPI COUNT",len(candidates),flush=True)
if not candidates: raise ValueError("No matching KPI found")
for k,m in candidates.items():
    print("KPI",json.dumps(m,ensure_ascii=False),flush=True)
    for area in ("2580","0025","0000"):
        rows=read("/data/municipality/"+area+"/kpi/"+k)
        values={}
        for item in rows:
            if item.get("kpi")!=k or str(item.get("municipality"))!=area: raise ValueError("Unexpected identity")
            y=int(item["period"])
            if y<2010: continue
            if y in values: raise ValueError("Duplicate year")
            totals=[v for v in item["values"] if v.get("gender")=="T"]
            if len(totals)!=1: continue
            v=totals[0]
            values[y]=None if v.get("isdeleted") or v.get("status") in ("Privacy","Missing") else v.get("value")
        print("SERIES",k,area,json.dumps(values),flush=True)
        if area in controls:
            diffs={y:round(values[y]-v,6) if values.get(y) is not None else None for y,v in zip(range(2015,2025),controls[area])}
            print("CONTROLS",k,area,json.dumps(diffs),flush=True)
