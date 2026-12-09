"""Published HLV estimates, with exact-key uncertainty joins."""
import math
from enterprises import read
SPECS={
 "1.1":("U01405","U01511","hälsotillstånd","hälsotillstånd",70.4),
 "1.9":("U01473","U01573","psykiskt välbefinnande","psykiskt välbefinnande",88.2),
 "2.3":("U01413","U01519","avsaknad av tillit","låg tillit",24.8),
 "3.4":("U01429","U01545","150","150",65.5),
 "3.6":("U01411","U01517","fetma","fetma",17.5),
 "overweight":("U01760","U01560","övervikt eller fetma","övervikt eller fetma",55.3),
}
AREAS={"2580":"2580","25":"0025","00":"0000"}
SEX={"T":"totalt","K":"kvinnor","M":"män"}
def public_health(code):
    k,e,term,eterm,control=SPECS[code]
    def metadata(k,term,error):
        a=list(read("/kpi/"+k))
        if len(a)!=1 or a[0]["id"]!=k: raise ValueError("Unexpected health metadata")
        m=a[0]; title=m["title"].casefold(); desc=m["description"].casefold()
        if term not in title or ("osäkerhetstal" in title)!=error or "folkhälsomyndigheten" not in desc: raise ValueError("Changed health definition "+k)
        if not error:
            if code=="3.6" and "30 eller högre" not in desc: raise ValueError("Changed BMI threshold")
            if code=="overweight" and "25 eller högre" not in desc: raise ValueError("Changed BMI threshold")
            if code!="overweight" and "16-84" not in desc: raise ValueError("Changed age definition")
        print("HEALTH PRODUCTION META",k,m["title"],flush=True)
        return m
    m=metadata(k,term,False); metadata(e,eterm,True)
    def get(k):
        out={}
        for r,a in AREAS.items():
            for item in read("/data/municipality/"+a+"/kpi/"+k):
                if item["municipality"]!=a or item["kpi"]!=k: raise ValueError("Unexpected health identity")
                y=int(item["period"])
                if y<2010: continue
                for v in item["values"]:
                    g=v.get("gender"); value=v.get("value")
                    if g not in SEX or v.get("isdeleted") or value is None or v.get("status") in ("Privacy","Missing"): continue
                    if not isinstance(value,(int,float)) or not math.isfinite(value) or not 0<=value<=100: raise ValueError("Invalid health value")
                    key=(r,y,g)
                    if key in out: raise ValueError("Duplicate health key")
                    out[key]=value
        return out
    estimates=get(k); errors=get(e)
    for r in AREAS:
        for g in SEX:
            if (r,2024,g) not in estimates: raise ValueError("Missing audited health control")
    rows=[]
    for (r,y,g),v in sorted(estimates.items()):
        # Metadata specifies local rolling windows; the national reference period is not
        # independently verified. Do not silently label national figures as four-year means.
        period=f"{y-3}–{y}" if r!="00" else f"{y} (referensår)"
        age="16–84 enligt KPI-metadata" if code!="overweight" or y<=2020 else "16 år och äldre"
        rows.append(dict(region=r,year=y,sex=SEX[g],value=v,uncertainty=errors.get((r,y,g)),period=period,age=age,source="Kolada "+k+" (FHM)",uncertainty_source=e,ckm=None,measure="overweight" if code=="overweight" else "main"))
    actual=estimates["2580",2024,"T"]
    print("HEALTH CONTROL",code,actual,control,"MATCH" if abs(actual-control)<0.051 else "REVISED",flush=True)
    print("HEALTH PRODUCTION SUMMARY",code,len(rows),"matched uncertainty",len(estimates.keys()&errors.keys()),"orphan uncertainty",len(errors.keys()-estimates.keys()),flush=True)
    return rows,{"matched_uncertainty":len(estimates.keys()&errors.keys()),"orphan_uncertainty":len(errors.keys()-estimates.keys()),"national_period_verified":False}
