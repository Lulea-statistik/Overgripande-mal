"""Read-only discovery and coverage audit; candidates are not automatically adopted."""
import json, math, unicodedata, urllib.parse
from enterprises import read
TARGETS={
 "1.1":("självskattad hälsa","gott hälsotillstånd","god hälsa","hälsotillstånd"),
 "1.9":("psykiskt välbefinnande","psykisk hälsa","välbefinnande"),
 "2.3":("tillit till andra","tillit till människor","avsaknad av tillit","låg tillit"),
 "3.4":("fysiskt aktiv","fysisk aktivitet","150 minuter"),
 "3.6":("fetma","obesitas","bmi"),
}
AREAS={"2580":"Luleå","0025":"Norrbotten","0000":"Riket"}
def norm(s):
    return unicodedata.normalize("NFKC",s or "").casefold()
def main():
    # Search all plausible title variants and retain complete metadata, including uncertainty measures.
    catalog={}
    for terms in TARGETS.values():
        for term in terms:
            for m in read("/kpi?title="+urllib.parse.quote(term)):
                catalog[m["id"]]=m
    print("HEALTH DISCOVERY",len(catalog),"unique candidates",flush=True)
    candidates={}
    for code,terms in TARGETS.items():
        matches=[m for m in catalog.values() if any(norm(t) in norm(m.get("title","")) for t in terms)]
        print("HEALTH TARGET",code,[(m["id"],m.get("title")) for m in matches],flush=True)
        for m in matches:
            print("HEALTH META",code,json.dumps(m,ensure_ascii=False),flush=True)
            desc=norm(m.get("description",""))
            title=norm(m.get("title",""))
            if "folkhälsomyndigheten" in desc or "folkhälsomyndigheten" in title or "hälsa på lika villkor" in desc:
                candidates.setdefault(m["id"],set()).add(code)
    coverage={}
    for k,codes in sorted(candidates.items()):
        meta=list(read("/kpi/"+k))
        if len(meta)!=1 or meta[0].get("id")!=k: raise ValueError("KPI metadata mismatch "+k)
        print("HEALTH VERIFIED META",k,json.dumps(meta[0],ensure_ascii=False),flush=True)
        for area,name in AREAS.items():
            obs={}; missing=[]; statuses={}
            for item in read("/data/municipality/"+area+"/kpi/"+k):
                if item.get("kpi")!=k or item.get("municipality")!=area: raise ValueError("Identity mismatch "+k)
                y=int(item["period"])
                if y<2010: continue
                for v in item["values"]:
                    g=v.get("gender"); key=(y,g); raw=v.get("value")
                    status=str(v.get("status")); statuses[status]=statuses.get(status,0)+1
                    if v.get("isdeleted") or raw is None or status in ("Privacy","Missing"):
                        missing.append([y,g,status]); continue
                    if not isinstance(raw,(int,float)) or not math.isfinite(raw) or raw<0: raise ValueError("Invalid value "+k)
                    if key in obs: raise ValueError("Duplicate observation "+k)
                    obs[key]=raw
            coverage[k,area]=obs
            print("HEALTH COVERAGE",json.dumps(dict(kpi=k,targets=sorted(codes),area=area,name=name,observations=len(obs),years_by_gender={g:sorted(y for y,h in obs if h==g) for g in ("T","M","K")},missing=missing,statuses=statuses),ensure_ascii=False),flush=True)
            for (y,g),v in sorted(obs.items()): print("HEALTH OBS",k,area,y,g,v,flush=True)
    # Report candidate coverage, not an automatic equivalence decision.
    for code in TARGETS:
        ks=[k for k,cs in candidates.items() if code in cs]
        print("HEALTH TARGET SUMMARY",code,[(k,len(coverage.get((k,"2580"),{})),len(coverage.get((k,"0025"),{})),len(coverage.get((k,"0000"),{}))) for k in ks],flush=True)
    if not candidates or not any(coverage.values()): raise ValueError("No health data retrieved")
    print("Audit only: confirm age, threshold, direction, period, uncertainty definition and report equivalence before production.",flush=True)
if __name__=="__main__": main()
