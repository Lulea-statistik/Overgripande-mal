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
for term in ("avstår från att gå ut ensam","avstått från att gå ut","gå ut ensam"):
    for item in read("/kpi?title="+urllib.parse.quote(term)):
        candidates[item["id"]]=item
print("FEAR KPI COUNT",len(candidates),flush=True)
if not candidates: raise ValueError("No matching KPI found")
for k,m in candidates.items():
    print("KPI",json.dumps(m,ensure_ascii=False),flush=True)
    for area in ("2580","0025","0000"):
        rows=read("/data/municipality/"+area+"/kpi/"+k)
        for item in rows:
            if item.get("kpi")!=k or str(item.get("municipality"))!=area: raise ValueError("Unexpected identity")
            if int(item["period"])<2010: continue
            print("SERIES",k,area,json.dumps(item,ensure_ascii=False),flush=True)
            controls={"2580":{"T":22,"M":7,"K":38},"0000":{"T":28}}
            if area in controls:
                matches={v.get("gender"):abs(v["value"]-controls[area][v["gender"]])<=0.5 for v in item["values"] if v.get("gender") in controls[area] and isinstance(v.get("value"),(int,float))}
                print("REPORT CONTROL",k,area,item["period"],json.dumps(matches),flush=True)
