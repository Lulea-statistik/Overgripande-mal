import json, urllib.request, urllib.parse, statistics, math
BASE="https://api.kolada.se/v3"
def read(path):
    url=BASE+path
    seen=set()
    while url:
        if not url.startswith(BASE+"/") or url in seen: raise ValueError("Invalid pagination")
        seen.add(url)
        with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"Lulea-statistik audit"}),timeout=90) as r: d=json.load(r)
        yield from d["values"]
        url=urllib.parse.urljoin(url,d["next_page"]) if d.get("next_page") else None
def records(path,kpi):
    result={}
    for x in read(path):
        if x["kpi"]!=kpi: raise ValueError("Unexpected KPI")
        key=(x["municipality"],int(x["period"]))
        for v in x["values"]:
            if v.get("gender")!="T" or v.get("isdeleted") or v.get("value") is None or v.get("status") in ("Privacy","Missing"): continue
            n=v["value"]
            if not isinstance(n,(int,float)) or not math.isfinite(n): raise ValueError("Invalid number")
            if key in result: raise ValueError("Duplicate observation "+str(key))
            result[key]=n
    return result
ids=("U07451","U07453")
controls={"2580":{2014:69.7,2017:69.1,2018:69.8,2019:71.6,2020:71.0,2021:73.3,2022:73.0,2023:69.9,2024:70.0},"0000":{2014:68.3,2015:68.4,2016:70.4,2017:70.7,2018:71.8,2019:73.1,2020:73.7,2021:73.9,2022:74.6}}
municipalities={m["id"] for m in read("/municipality") if m.get("type")=="K"}
county={m for m in municipalities if m.startswith("25")}
if len(municipalities)!=290 or len(county)!=14: raise ValueError("Unexpected municipalities")
catalog={}
for term in ("Företagsklimat Insikt","Insikt","NKI","Svarsfrekvens"):
    for m in read("/kpi?title="+urllib.parse.quote(term)):
        title=m.get("title","")
        if any(s in title.casefold() for s in ("insikt","företagsklimat","nki")): catalog[m["id"]]=m
for k,m in sorted(catalog.items()): print("CATALOG",json.dumps(m,ensure_ascii=False),flush=True)
series={}
for k in ids:
    meta=list(read("/kpi/"+k))
    if len(meta)!=1: raise ValueError("Missing metadata "+k)
    print("METADATA",json.dumps(meta[0],ensure_ascii=False),flush=True)
    a={}
    for region in ("2580","0000"):
        a.update(records("/data/municipality/"+region+"/kpi/"+k,k))
    if not any(r=="2580" for r,y in a): raise ValueError("Missing Lulea "+k)
    series[k]=a
    for (r,y),v in sorted(a.items()):
        if not 0<=v<=100: raise ValueError("Index outside scale")
        print("OBS",k,r,y,v,flush=True)
    for r,ys in controls.items():
        for y,expected in ys.items():
            value=a.get((r,y))
            print("CONTROL",k,r,y,expected,value,"MISSING" if value is None else "MATCH" if abs(value-expected)<0.051 else "ROUNDED MATCH" if round(value)==round(expected) else "DIFFERENCE",flush=True)
    for y in sorted({y for r,y in a if y>=2010}):
        rows=records("/data/kpi/"+k+"/year/"+str(y),k)
        cv=[v for (r,t),v in rows.items() if r in county and t==y]
        rv=[v for (r,t),v in rows.items() if r in municipalities and t==y]
        print("COVERAGE",json.dumps({"kpi":k,"year":y,"county_n":len(cv),"county_mean_unweighted":statistics.mean(cv) if cv else None,"national_n":len(rv),"national_mean_unweighted":statistics.mean(rv) if rv else None,"national_published":a.get(("0000",y))},ensure_ascii=False),flush=True)
for key in sorted(series[ids[0]].keys() & series[ids[1]].keys()):
    old,new=(series[k][key] for k in ids)
    print("OVERLAP",key,old,new,new-old,flush=True)
print("Audit only. No production changes.",flush=True)
