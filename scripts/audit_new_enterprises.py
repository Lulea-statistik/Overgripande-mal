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

from collections import defaultdict
import re
ROOT="https://statistik.tillvaxtanalys.se/PxWeb/api/v1/sv/"
FOLDER="Tillväxtanalys statistikdatabas/Nystartade företag/"
def px(url,body=None):
    req=urllib.request.Request(url,data=json.dumps(body).encode() if body else None,headers={"Content-Type":"application/json","User-Agent":"Lulea-statistik audit"})
    with urllib.request.urlopen(req,timeout=90) as r: return json.load(r)
# Discover the actual folder hierarchy rather than assuming the UI path is the API path.
def discover(url,depth=0):
    if depth>4: raise ValueError("Too many directory levels")
    entries=px(url)
    print("PX DIRECTORY",url,json.dumps(entries,ensure_ascii=False),flush=True)
    found={}
    for e in entries:
        ident=e.get("id") or e.get("dbid")
        if not isinstance(ident,str) or not ident: raise ValueError("Unknown directory entry: "+repr(e))
        child=url.rstrip("/")+"/"+urllib.parse.quote(ident,safe="")
        if "dbid" in e:
            if depth!=0: raise ValueError("Unexpected nested database")
            found.update(discover(child+"/",depth+1))
        elif e.get("type")=="t" and "nystartade_foretag_kvartal" in ident:
            found[ident]=child
        elif e.get("type")=="l" and ("nystart" in (ident+" "+e.get("text","")).casefold() or depth==0):
            found.update(discover(child+"/",depth+1))
        elif e.get("type") not in ("t","l"):
            raise ValueError("Unknown directory entry type: "+repr(e))
    return found
tables=discover(ROOT)
print("PX TABLES",tables,flush=True)
names=("kom","lan","lan_bransch","lan_jurform","tot_bransch","tot_bransch_jurform")
datasets={}
for name in names:
    candidates=[url for k,url in tables.items() if k.removesuffix(".px")=="nystartade_foretag_kvartal_"+name]
    if len(candidates)!=1:
        print("TABLE UNRESOLVED",name,flush=True)
        continue
    url=candidates[0]
    meta=px(url)
    print("PX META",name,json.dumps(meta,ensure_ascii=False),flush=True)
    variables=meta["variables"]
    q=[{"code":v["code"],"selection":{"filter":"item","values":v["values"]}} for v in variables]
    result=px(url,{"query":q,"response":{"format":"json"}})
    dims=[c["code"] for c in result["columns"] if c.get("type")!="c"]
    print("PX COLUMNS",name,json.dumps(result["columns"],ensure_ascii=False),flush=True)
    data={}
    for row in result["data"]:
        key=tuple(row["key"])
        if key in data: raise ValueError("Duplicate PX key")
        if len(row["values"])!=1: raise ValueError("Unexpected value columns")
        raw=row["values"][0]
        if raw in ("..",".","-",None,""): value=None
        else:
            value=float(raw)
            if value<0 or value!=int(value): raise ValueError("Invalid enterprise count")
            value=int(value)
        data[key]=value
    print("PX SUMMARY",name,len(data),"missing",sum(v is None for v in data.values()),flush=True)
    # Decode keys through labels, never assume geographic codes.
    maps={v["code"]:dict(zip(v["values"],v["valueTexts"])) for v in variables}
    decoded=[(tuple(maps[d][k] for d,k in zip(dims,key)),value) for key,value in data.items()]
    datasets[name]=(dims,decoded)
    if name in ("kom","lan"):
        for key,value in decoded:
            if any(re.match(r"^(2580|25)\s",x) for x in key):
                print("LOCAL QUARTER",name,json.dumps([key,value],ensure_ascii=False),flush=True)
    else:
        for key,value in decoded:
            if any(x.startswith("25 ") for x in key) or name.startswith("tot"):
                print("DETAIL QUARTER",name,json.dumps([key,value],ensure_ascii=False),flush=True)
if not {"kom","lan"}<=datasets.keys(): raise ValueError("Municipality or county table unresolved")
def aggregate(name,pattern):
    dims,rows=datasets[name]
    out=defaultdict(list)
    for key,v in rows:
        quarter=next((x for x in key if re.fullmatch(r"\d{4}Q[1-4]",x)),None)
        if quarter and any(re.match(pattern,x) for x in key): out[quarter].append(v)
    return {q:sum(vs) if all(v is not None for v in vs) else None for q,vs in out.items()}
local=aggregate("kom",r"^2580\s")
county=aggregate("lan",r"^25\s")
county_mun=aggregate("kom",r"^25\d{2}\s")
national=aggregate("lan",r"^\d{2}\s")
for q in sorted(county):
    print("QUARTER CHECK",q,local.get(q),county[q],county_mun.get(q),national.get(q),flush=True)
for y in sorted({q[:4] for q in local}):
    qs=[y+"Q"+str(i) for i in range(1,5)]
    def total(a):
        return sum(a[q] for q in qs) if all(a.get(q) is not None for q in qs) else None
    print("ANNUAL",y,total(local),total(county),total(national),flush=True)
for term in ("nystartade företag","nyregistrerade företag","nyföretagande"):
    for m in read("/kpi?title="+urllib.parse.quote(term)):
        print("KOLADA META",json.dumps(m,ensure_ascii=False),flush=True)
        for r in ("2580","0000"):
            for (reg,y),v in sorted(records("/data/municipality/"+r+"/kpi/"+m["id"],m["id"]).items()):
                print("KOLADA OBS",m["id"],reg,y,v,flush=True)
print("Audit only; no production changes.",flush=True)
