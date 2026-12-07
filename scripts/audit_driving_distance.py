import json, urllib.request, urllib.parse, math, statistics
ROOT="https://api.kolada.se/v3"
def read(path):
    url=ROOT+path; rows=[]
    for _ in range(100):
        with urllib.request.urlopen(url,timeout=60) as response: d=json.load(response)
        rows.extend(d["values"])
        nxt=d.get("next_page")
        if not nxt: return rows
        url=urllib.parse.urljoin(url,nxt)
        if not url.startswith(ROOT+"/"): raise ValueError("Unexpected pagination")
    raise ValueError("Too many pages")
areas={str(a["id"]) for a in read("/municipality") if a.get("type")=="K"}
county={a for a in areas if a.startswith("25")}
if len(areas)!=290 or len(county)!=14: raise ValueError("Unexpected geography")
controls={"2580":[682,689,697,692,676,659,609,621,630,623,641],"00":[655,663,673,673,670,651,605,611,617,616,625],"25":[813,821,826,823,817,793,726,736,743,747,757]}
for k in ("N07934","U07917"):
    meta=read("/kpi/"+k)
    print("METADATA",k,json.dumps(meta,ensure_ascii=False),flush=True)
    if not meta:
        if k=="N07934": raise ValueError("Primary KPI missing")
        continue
    if len(meta)!=1 or meta[0].get("id")!=k: raise ValueError("Metadata identity")
    title=meta[0]["title"].casefold()
    if not all(t in title for t in ("körsträcka","personbil","mil/inv")): raise ValueError("Unexpected KPI title")
    def extract(items,year=None):
        vals={}
        for item in items:
            if item.get("kpi")!=k: raise ValueError("Wrong KPI")
            y=int(item["period"]); a=str(item["municipality"])
            if year is not None and y!=year: raise ValueError("Wrong year")
            totals=[v for v in item["values"] if v.get("gender")=="T"]
            if len(totals)>1: raise ValueError("Duplicate total")
            if not totals: continue
            v=totals[0]
            if v.get("isdeleted") or v.get("value") is None or v.get("status") in ("Privacy","Missing"): continue
            n=float(v["value"])
            if not math.isfinite(n) or n<0 or (a,y) in vals: raise ValueError("Invalid or duplicate observation")
            vals[a,y]=n
        return vals
    local=extract(read("/data/municipality/2580/kpi/"+k))
    national=extract(read("/data/municipality/0000/kpi/"+k))
    print("LOCAL",k,sorted(local.items()),flush=True)
    print("NATIONAL",k,sorted(national.items()),flush=True)
    years=sorted({y for a,y in local}|set(range(2014,2026)))
    matches=[]
    for y in years:
        vals=extract(read(f"/data/kpi/{k}/year/{y}"),y)
        lv=local.get(("2580",y)); nv=national.get(("0000",y))
        cv=[v for (a,t),v in vals.items() if a in county]
        rv=[v for (a,t),v in vals.items() if a in areas]
        cm=statistics.mean(cv) if cv else None
        rm=statistics.mean(rv) if rv else None
        if lv is not None and vals.get(("2580",y))!=lv: raise ValueError("Local endpoint mismatch")
        print("YEAR",k,y,"LULEA",lv,"COUNTY_MEAN",cm,"COUNTY_N",len(cv),"NATIONAL_PUBLISHED",nv,"NATIONAL_MEAN",rm,"NATIONAL_N",len(rv),flush=True)
        for r,v in (("2580",lv),("25",cm),("00",nv)):
            if not 2014<=y<=2024: continue
            c=controls[r][y-2014]; ok=v is not None and abs(v-c)<=0.500001
            matches.append(ok); print("CONTROL",k,r,y,v,c,"MATCH" if ok else "DIFFERENCE",flush=True)
    print("SUMMARY",k,sum(matches),"of",len(matches),"controls match",flush=True)
print("Audit only: never splice old and new methods automatically.",flush=True)
