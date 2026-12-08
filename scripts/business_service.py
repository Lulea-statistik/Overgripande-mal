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
import datetime

def business_service():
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
        for y in range(2010,datetime.date.today().year+1):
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
                if not 2010<=key[1]<=datetime.date.today().year: continue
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
    rows=[]
    for k,a in all_rows.items():
        for y in sorted({y for r,y in a}):
            def add(region,method,value,n=None,total=None,responses=None):
                if value is not None:
                    rows.append(dict(region=region,year=y,kpi=k,method=method,value=value,reporting_count=n,municipality_count=total,responses=responses,source="Kolada "+k,ckm=None))
            add("2580","direct",a.get(("2580",y)))
            add("00","direct",a.get(("0000",y)))
            for region,group in (("25",county),("00",municipalities)):
                vals={r:v for (r,t),v in a.items() if t==y and r in group}
                add(region,"coverage",100*len(vals)/len(group),len(vals),len(group))
                if not vals: continue
                add(region,"unweighted",statistics.mean(vals.values()),len(vals),len(group))
                if k in COUNTS: add(region,"sum",sum(vals.values()),len(vals),len(group))
                if k in ("U07451","U07453"):
                    b=all_rows["U07551" if k=="U07451" else "U07554"]
                    matched={r:v for r,v in vals.items() if b.get((r,y),0)>0}
                    total=sum(b[r,y] for r in matched)
                    if total: add(region,"weighted",sum(v*b[r,y] for r,v in matched.items())/total,len(matched),len(group),total)
    old,new=all_rows["U07451"],all_rows["U07453"]
    pairs=[dict(code=r,county=r in county,value=new[r,2024]-old[r,2024]) for r in sorted(municipalities) if (r,2024) in old and (r,2024) in new]
    keys={(r["region"],r["year"],r["kpi"],r["method"]) for r in rows}
    if len(keys)!=len(rows): raise ValueError("Duplicate NKI observation")
    for k,y,v in (("U07451",2024,69.95485139),("U07453",2024,71.0726738),("U07453",2025,69.25204804)):
        actual=all_rows[k].get(("2580",y))
        if actual is None: raise ValueError("Missing historical NKI control")
        print("NKI CONTROL",k,y,actual,v,"MATCH" if abs(actual-v)<1e-8 else "REVISED",flush=True)
    print("NKI SUMMARY",len(rows),"observations",len(pairs),"paired municipalities",flush=True)
    return rows,{"overlap":pairs,"kpis":list(IDS)}
