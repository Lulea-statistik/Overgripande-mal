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
k="N07923"
meta=read("/kpi/"+k)
if len(meta)!=1 or meta[0].get("id")!=k: raise ValueError("Wrong metadata")
print("KPI",json.dumps(meta[0],ensure_ascii=False),flush=True)
title=meta[0]["title"].casefold()
if not all(t in title for t in ("planberedskap","detaljplaner","31/12","1000 inv")): raise ValueError("Definition mismatch")
areas=read("/municipality")
for a in areas:
    if str(a.get("id")) in ("2580","0025","0000") or any(t in a.get("title","").casefold() for t in ("ovägt","alla kommuner","norrbotten","riket")):
        print("AREA",json.dumps(a,ensure_ascii=False),flush=True)
def extract(items,area=None):
    vals={}
    for item in items:
        if item.get("kpi")!=k: raise ValueError("Wrong KPI")
        a=str(item["municipality"])
        if area is not None and a!=area: raise ValueError("Wrong area")
        y=int(item["period"])
        if y<2010: continue
        totals=[v for v in item["values"] if v.get("gender")=="T"]
        if len(totals)!=1: continue
        v=totals[0]
        raw=v.get("value")
        if v.get("isdeleted") or raw is None or v.get("status") in ("Privacy","Missing"): continue
        val=float(raw)
        if not math.isfinite(val) or val<0: raise ValueError("Invalid value")
        if (a,y) in vals: raise ValueError("Duplicate observation")
        vals[a,y]=val
    return vals
for area in ("2580","0025","0000"):
    vals=extract(read("/data/municipality/"+area+"/kpi/"+k),area)
    print("SERIES",area,json.dumps({y:v for (a,y),v in vals.items()}),flush=True)
    if area=="2580":
        for y,control in zip((2017,2019,2021,2023,2025),(52,59,38,3,27)):
            print("CONTROL",y,vals.get((area,y)),control,"KNOWN ERRONEOUS CONTROL" if y==2023 else "",flush=True)
# Independently test unweighted means of reporting municipalities, not a population-weighted national rate.
county={"2505","2506","2510","2513","2514","2518","2521","2523","2560","2580","2581","2582","2583","2584"}
for y in (2015,2017,2019,2021,2023,2025):
    vals=extract(read("/data/kpi/"+k+"/year/"+str(y)))
    municipalities={a:v for (a,t),v in vals.items() if t==y and len(a)==4 and a.isdigit() and int(a[:2]) in range(1,26) and int(a[2:])>0}
    local=[v for a,v in municipalities.items() if a in county]
    print("UNWEIGHTED",y,"national",len(municipalities),sum(municipalities.values())/len(municipalities) if municipalities else None,"county",len(local),sum(local)/len(local) if local else None,flush=True)
print("Audit only. No production changes.",flush=True)
