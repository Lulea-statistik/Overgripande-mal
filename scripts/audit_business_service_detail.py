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
IDS=("U07446","U07447","U07448","U07449","U07450","U07451","U07453","U07455","U07459","U07508","U07509","U07510","U07511","U07512","U07513","U07551","U07552","U07553","U07554")
COUNTS={"U07551","U07554"}
municipalities={m["id"] for m in read("/municipality") if m.get("type")=="K"}
county={m for m in municipalities if m.startswith("25")}
if len(municipalities)!=290 or len(county)!=14: raise ValueError("Unexpected geography")
all_rows={}
for k in IDS:
    meta=list(read("/kpi/"+k))
    if len(meta)!=1: raise ValueError("Missing metadata "+k)
    print("DETAIL META",json.dumps(meta[0],ensure_ascii=False),flush=True)
    # Query each year independently using the verified year endpoint.
    a={}
    for y in range(2010,2026):
        path="/data/kpi/"+k+"/year/"+str(y)
        print("DETAIL REQUEST",path,flush=True)
        page=records(path,k)
        if any(t!=y for r,t in page): raise ValueError("Unexpected year "+path)
        if a.keys() & page.keys(): raise ValueError("Duplicate year observations "+path)
        a.update(page)
    # Fetch direct national and local historical values separately as a cross-check.
    for region in ("2580","0000"):
        direct=records("/data/municipality/"+region+"/kpi/"+k,k)
        for key,value in direct.items():
            if not 2010<=key[1]<=2025: continue
            if key[0]!=region: raise ValueError("Unexpected region")
            if key in a and abs(a[key]-value)>1e-8: raise ValueError("Conflicting endpoint values "+str(key))
            a[key]=value
    # Retain official municipality IDs and the direct national aggregate only.
    excluded={r for r,y in a if r not in municipalities and r!="0000"}
    print("EXCLUDED GROUPS",k,len(excluded),sorted(excluded),flush=True)
    a={key:v for key,v in a.items() if key[0] in municipalities or key[0]=="0000"}
    for key,v in a.items():
        # A national published count may itself be an aggregate mean.
        # Only municipality-level respondent counts can serve as integer weights.
        if v<0 or (k not in COUNTS and v>100) or (k in COUNTS and key[0] in municipalities and v!=int(v)):
            raise ValueError("Invalid scale "+str((k,key,v)))
    all_rows[k]=a
    for (r,y),v in sorted(a.items()):
        if r in ("2580","0000"):
            print("DETAIL OBS",k,r,y,v,flush=True)
    for y in sorted({y for r,y in a}):
        row={"kpi":k,"year":y,"lulea":a.get(("2580",y)),"national_published":a.get(("0000",y))}
        for name,group in (("county",county),("national",municipalities)):
            vals=[v for (r,t),v in a.items() if r in group and t==y]
            row[name+"_n"]=len(vals)
            row[name+"_mean"]=statistics.mean(vals) if vals else None
            if k in COUNTS: row[name+"_sum"]=sum(vals) if vals else None
        print("DETAIL COVERAGE",json.dumps(row,ensure_ascii=False),flush=True)
for k,count in (("U07451","U07551"),("U07453","U07554")):
    a,b=all_rows[k],all_rows[count]
    for y in sorted({y for r,y in a}):
        for name,group in (("county",county),("national",municipalities)):
            eligible={r:v for (r,t),v in a.items() if t==y and r in group}
            matched={r:v for r,v in eligible.items() if b.get((r,y),0)>0}
            total=sum(b[r,y] for r in matched)
            weighted=sum(v*b[r,y] for r,v in matched.items())/total if total else None
            print("WEIGHTED",json.dumps({"kpi":k,"year":y,"region":name,"nki_n":len(eligible),"matched_n":len(matched),"missing_weight":sorted(eligible.keys()-matched.keys()),"responses":total,"weighted":weighted,"matched_unweighted":statistics.mean(matched.values()) if matched else None,"all_unweighted":statistics.mean(eligible.values()) if eligible else None,"published":a.get(("0000",y)) if name=="national" else None},ensure_ascii=False),flush=True)
old,new=all_rows["U07451"],all_rows["U07453"]
for name,group in (("county",county),("national",municipalities)):
    pairs=[(r,new[r,2024]-old[r,2024]) for r in sorted(group) if (r,2024) in old and (r,2024) in new]
    ds=[v for r,v in pairs]
    print("PAIRED OVERLAP",json.dumps({"region":name,"n":len(ds),"mean":statistics.mean(ds) if ds else None,"median":statistics.median(ds) if ds else None,"min":min(ds) if ds else None,"max":max(ds) if ds else None,"lulea":dict(pairs).get("2580"),"pairs":pairs},ensure_ascii=False),flush=True)
print("Audit only. Weighted estimates are diagnostic, not official pooled NKI.",flush=True)
