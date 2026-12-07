import json, urllib.request, urllib.parse, math, statistics, re
ROOT="https://api.kolada.se/v3"
KPI="U07801"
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
meta=read("/kpi/"+KPI)
if len(meta)!=1 or meta[0].get("id")!=KPI: raise ValueError("Wrong metadata")
print("METADATA",json.dumps(meta[0],ensure_ascii=False),flush=True)
desc=(meta[0]["title"]+" "+meta[0]["description"]).casefold()
if not all(t in desc for t in ("avfall","justerat","producentansvar","avfall sverige")): raise ValueError("Definition mismatch")
municipalities={str(x["id"]):x for x in read("/municipality") if str(x.get("type","")).upper()=="K" and re.fullmatch(r"[0-9]{4}",str(x["id"]))}
if len(municipalities)!=290: raise ValueError(f"Unexpected municipality universe: {len(municipalities)}")
county={a for a in municipalities if a.startswith("25")}
if len(county)!=14 or "2580" not in county: raise ValueError("County identity mismatch")
local=dict(zip(range(2014,2025),[564,577,540,511,508,499,525,492,462,434,462]))
national=dict(zip(range(2014,2024),[520.264,527.267,517.619,514.885,498.924,502.942,516.866,495.55,466.211,450.277]))
checks=[]
for year in range(2011,2027):
    vals={}
    for item in read(f"/data/kpi/{KPI}/year/{year}"):
        if item.get("kpi")!=KPI or int(item["period"])!=year: raise ValueError("Wrong identity")
        a=str(item["municipality"])
        if a not in municipalities: continue
        totals=[v for v in item["values"] if v.get("gender")=="T"]
        if len(totals)>1: raise ValueError("Duplicate total")
        if not totals: continue
        v=totals[0]
        if v.get("isdeleted") or v.get("value") is None or v.get("status") in ("Privacy","Missing"): continue
        n=float(v["value"])
        if not math.isfinite(n) or n<0 or a in vals: raise ValueError("Invalid or duplicate observation")
        vals[a]=n
    cv=[v for a,v in vals.items() if a in county]
    lv=vals.get("2580")
    nm=statistics.mean(vals.values()) if vals else None
    cm=statistics.mean(cv) if cv else None
    print("YEAR",year,"LULEA",lv,"COUNTY_MEAN",cm,"COUNTY_N",len(cv),"NATIONAL_MEAN",nm,"NATIONAL_N",len(vals),"COUNTY_MISSING",sorted(county-vals.keys()),flush=True)
    for name,value,control,tolerance in [("LULEA",lv,local.get(year),0.500001),("NATIONAL",nm,national.get(year),0.000501)]:
        if control is None: continue
        ok=value is not None and abs(value-control)<tolerance
        checks.append(ok)
        print("CONTROL",name,year,value,control,"MATCH" if ok else "DIFFERENCE",flush=True)
print("SUMMARY",sum(checks),"of",len(checks),"controls match; investigate differences before production",flush=True)
print("Audit only: no production changes, no imputation.",flush=True)
