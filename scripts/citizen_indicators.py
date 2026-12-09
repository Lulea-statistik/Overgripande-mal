"""Production SCB citizen survey series with exact cell matches."""
import datetime, math, json, statistics
from enterprises import retry_json
SPECS={"2.4":("TAB5868","960","påverka innehållet i politiska beslut"),"2.5":("TAB5868","950","påverka inom de kommunala verksamheterna"),"3.5":("TAB5855","510","nyttja kommunens idrotts- och motions-anläggningar"),"3.8":("TAB5879","470","det lokala kultur- och nöjeslivet")}
def norm(s): return " ".join(s.casefold().split())
def citizen_indicators(code,TABLES,metadata_v2,data_v2):
    tid,q,phrase=SPECS[code]
    TABLES[tid]=tid
    meta=retry_json(tid,lambda:metadata_v2(tid))
    maps={v["code"]:dict(zip(v["values"],v["valueTexts"])) for v in meta["variables"]}
    required={"Region","Tid","MedBakgrund","ContentsCode"}
    if not required<=maps.keys() or len(maps)!=5: raise ValueError("Unexpected dimensions")
    qdim=next(k for k in maps if k not in required)
    if norm(phrase) not in norm(maps[qdim].get(q,"")): raise ValueError("Changed question "+code)
    print("CITIZEN VERIFIED QUESTION",code,tid,q,maps[qdim][q],flush=True)
    print("CITIZEN CONTENTS",tid,json.dumps(maps["ContentsCode"],ensure_ascii=False),flush=True)
    print("CITIZEN BACKGROUND",tid,json.dumps(maps["MedBakgrund"],ensure_ascii=False),flush=True)
    def unique(dim,label):
        matches=[k for k,v in maps[dim].items() if norm(v)==label]
        if len(matches)!=1: raise ValueError("Ambiguous label "+label)
        return matches[0]
    high=unique("ContentsCode","andel höga betyg (mycket och ganska bra)")
    err=unique("ContentsCode","andel höga betyg (mycket och ganska bra) - osäkerhetstal")
    bg=[unique("MedBakgrund",x) for x in ("samtliga","män","kvinnor")]
    years=[y for y in maps["Tid"] if y.isdigit() and 2021<=int(y)<=datetime.date.today().year]
    mun=[r for r in maps["Region"] if len(r)==4 and r.isdigit()]
    refs=["2580","25","00"]
    if len(mun)!=290 or not set(refs)<=maps["Region"].keys(): raise ValueError("Unexpected geography inventory")
    print("CITIZEN CODES",code,high,err,bg,years,len(mun),flush=True)
    values={}
    def fetch(regions,backgrounds,content):
        sels={"Region":regions,"Tid":years,"MedBakgrund":backgrounds,qdim:[q],"ContentsCode":[content]}
        query=[{"code":k,"selection":{"filter":"item","values":v}} for k,v in sels.items()]
        axes=[k for k in sels if k!="ContentsCode"]
        result=retry_json(tid,lambda:data_v2(tid,query))
        seen=set()
        for row in result["data"]:
            key=tuple(row["key"])
            if key in seen: raise ValueError("Duplicate response")
            seen.add(key); rec=dict(zip(axes,key)); raw=row["values"][0]
            if raw=="..": continue
            v=float(raw)
            if not math.isfinite(v) or not 0<=v<=100: raise ValueError("Invalid percentage")
            k=(rec["Region"],rec["Tid"],rec["MedBakgrund"])
            if content in values.get(k,{}) and values[k][content]!=v: raise ValueError("Conflicting repeated cell")
            values.setdefault(k,{})[content]=v
        if len(seen)!=len(regions)*len(backgrounds)*len(years): raise ValueError("Incomplete grid")
    for content in (high,err):
        fetch(refs,bg,content)
        for i in range(0,len(mun),30): fetch(mun[i:i+30],[bg[0]],content)
    sex={bg[0]:"totalt",bg[1]:"män",bg[2]:"kvinnor"}
    rows=[]
    for (r,y,g),v in sorted(values.items()):
        if high not in v: continue
        rows.append(dict(region=r,year=int(y),sex=sex[g],value=v[high],uncertainty=v.get(err),measure="main",source=f"SCB {tid}:{q}",ckm=None))
    annual={}
    for y in years:
        obs={r:values[r,y,bg[0]][high] for r in mun if high in values.get((r,y,bg[0]),{})}
        l=obs.get("2580")
        n=len(obs)
        rank=None if l is None else 1+sum(v>l for v in obs.values())
        ties=None if l is None else sum(v==l for v in obs.values())
        percentile=None if l is None or n<2 else 100*(sum(v<l for v in obs.values())+(ties-1)/2)/(n-1)
        annual[y]=dict(n=n,rank=rank,ties=ties,percentile=percentile,mean=statistics.mean(obs.values()) if obs else None,median=statistics.median(obs.values()) if obs else None)
        print("CITIZEN PRODUCTION RANK",code,y,json.dumps(annual[y]),flush=True)
    controls={"2.4":(30.2,56),"2.5":(47.6,43),"3.5":(81.5,59),"3.8":(86.9,4)}
    expected,rank=controls[code]
    actual=values.get(("2580","2025",bg[0]),{}).get(high)
    if actual is None or annual.get("2025",{}).get("rank") is None: raise ValueError("Missing audited control "+code)
    print("CITIZEN PRODUCTION CONTROL",code,actual,annual["2025"]["rank"],"MATCH" if abs(actual-expected)<.051 and annual["2025"]["rank"]==rank else "REVISED",flush=True)
    for r in refs:
        if not any(x["region"]==r and x["sex"]=="totalt" for x in rows): raise ValueError("Missing reference "+r)
    matched=sum(r["uncertainty"] is not None for r in rows)
    print("CITIZEN PRODUCTION SUMMARY",code,len(rows),matched,flush=True)
    return rows,dict(annual=annual,matched_uncertainty=matched,orphan_uncertainty=sum(err in v and high not in v for v in values.values()),table=tid,question=q,question_label=maps[qdim][q],age_verified=False)
