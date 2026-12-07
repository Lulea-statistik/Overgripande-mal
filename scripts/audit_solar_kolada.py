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
for term in ("solcellsanläggningar","solceller","solcell","installerad effekt"):
    for item in read("/kpi?title="+urllib.parse.quote(term)):
        candidates[item["id"]]=item
print("SOLAR KPI COUNT",len(candidates),flush=True)
for k,m in candidates.items():
    print("KPI",json.dumps(m,ensure_ascii=False),flush=True)
if not candidates: raise ValueError("No matching KPI found")
areas=read("/municipality")
refs=[x for x in areas if str(x.get("id"))=="2580" or any(t in x.get("title","").casefold() for t in ("riket","norrbotten"))]
print("REFERENCE AREAS",json.dumps(refs,ensure_ascii=False),flush=True)
for k,m in candidates.items():
    for a in refs:
        code=str(a["id"])
        try:
            rows=read("/data/municipality/"+code+"/kpi/"+k)
            print("SERIES",k,code,json.dumps(rows,ensure_ascii=False),flush=True)
        except Exception as exc:
            print("SERIES ERROR",k,code,str(exc),flush=True)
