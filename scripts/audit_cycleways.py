import json, math, statistics, urllib.request, urllib.parse
ROOT="https://api.kolada.se/v3"
def read(path):
    url=ROOT+path; rows=[]
    for _ in range(100):
        with urllib.request.urlopen(url,timeout=90) as r: d=json.load(r)
        rows.extend(d["values"])
        nxt=d.get("next_page")
        if not nxt: return rows
        url=urllib.parse.urljoin(url,nxt)
        if not url.startswith(ROOT+"/"): raise ValueError("Unexpected pagination")
    raise ValueError("Too many pages")
areas={str(x["id"]) for x in read("/municipality") if x.get("type")=="K"}
county={a for a in areas if a.startswith("25")}
if len(areas)!=290 or len(county)!=14: raise ValueError("Unexpected municipality roster")
catalog=read("/kpi?"+urllib.parse.urlencode({"title":"Cykelväg i kommunen"}))
meta={x["id"]:x for x in catalog if x.get("title","").casefold().startswith("cykelväg i kommunen,")}
for k in ("N07806","N07803","N07822","N07820"):
    m=read("/kpi/"+k)
    if len(m)!=1 or m[0]["id"]!=k: raise ValueError("Missing metadata "+k)
    meta[k]=m[0]
print("METADATA",json.dumps(meta,ensure_ascii=False),flush=True)
def extract(items,k,y=None):
    vals={}
    for item in items:
        if item["kpi"]!=k or (y is not None and int(item["period"])!=y): raise ValueError("Wrong identity")
        a=str(item["municipality"]); t=int(item["period"])
        totals=[v for v in item["values"] if v.get("gender")=="T"]
        if len(totals)>1: raise ValueError("Duplicate total")
        if not totals: continue
        v=totals[0]
        if v.get("isdeleted") or v.get("value") is None or v.get("status") in ("Privacy","Missing"): continue
        n=float(v["value"])
        if not math.isfinite(n) or n<0 or (a,t) in vals: raise ValueError("Invalid or duplicate observation")
        vals[a,t]=n
    return vals
allvals={}
for k,m in sorted(meta.items()):
    title=m["title"].casefold()
    if not any(w in title for w in ("meter/inv","meter")): continue
    local=extract(read("/data/municipality/2580/kpi/"+k),k)
    national=extract(read("/data/municipality/0000/kpi/"+k),k)
    years=sorted({y for a,y in local}|{y for a,y in national}|{2025})
    allvals[k]=local
    print("SERIES",k,"local",sorted(local.items()),"national",sorted(national.items()),flush=True)
    for y in years:
        vals=extract(read(f"/data/kpi/{k}/year/{y}"),k,y)
        cv=[v for (a,t),v in vals.items() if a in county]
        rv=[v for (a,t),v in vals.items() if a in areas]
        lv=local.get(("2580",y)); nv=national.get(("0000",y))
        if lv is not None and vals.get(("2580",y))!=lv: raise ValueError("Local endpoint mismatch")
        print("YEAR",k,y,"LULEA",lv,"COUNTY_MEAN",statistics.mean(cv) if cv else None,"COUNTY_SUM",sum(cv) if len(cv)==14 else None,"COUNTY_N",len(cv),"NATIONAL_PUBLISHED",nv,"NATIONAL_MEAN",statistics.mean(rv) if rv else None,"NATIONAL_SUM",sum(rv) if len(rv)==290 else None,"NATIONAL_N",len(rv),flush=True)
    if k=="N07806":
        for y in (2024,2025):
            v=local.get(("2580",y))
            print("CONTROL",k,y,v,"3.0","MATCH" if v is not None and abs(v-3.0)<0.050001 else "DIFFERENCE",flush=True)
        for y in years:
            a=local.get(("2580",y-1)); b=local.get(("2580",y))
            if a is not None and b is not None and a>0 and abs(b/a-1)>0.2:
                print("LARGE_CHANGE",y,a,b,100*(b/a-1),flush=True)
print("Audit only; no production publication. County and national sums of ratios are not valid aggregate ratios.",flush=True)
