"""Verify catalog-matched questions and national municipal coverage."""
import datetime, math, json, statistics
from update_population import TABLES, metadata_v2, data_v2
from enterprises import retry_json
SPECS={"2.4":("TAB5868","960","påverka innehållet i politiska beslut"),"2.5":("TAB5868","950","påverka inom de kommunala verksamheterna"),"3.5":("TAB5855","510","nyttja kommunens idrotts- och motions-anläggningar"),"3.8":("TAB5879","470","det lokala kultur- och nöjeslivet")}
def norm(s): return " ".join(s.casefold().split())
def audit(code,tid,q,phrase):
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
    for r in refs:
        for y in years:
            for g in bg:
                v=values.get((r,y,g),{})
                print("CITIZEN OBS",json.dumps([code,r,y,g,v.get(high),v.get(err)],ensure_ascii=False),flush=True)
    for y in years:
        obs={r:values[r,y,bg[0]][high] for r in mun if high in values.get((r,y,bg[0]),{})}
        l=obs.get("2580")
        rank=None if l is None else 1+sum(v>l for v in obs.values())
        print("CITIZEN RANK",code,y,json.dumps(dict(n=len(obs),rank=rank,lulea=l,mean=statistics.mean(obs.values()) if obs else None,median=statistics.median(obs.values()) if obs else None,ties=sum(v==l for v in obs.values()) if l is not None else None,matched_uncertainty=sum(err in values[r,y,bg[0]] for r in obs))),flush=True)
    pairs=sum(high in v and err in v for v in values.values())
    print("CITIZEN SUMMARY",code,len([v for v in values.values() if high in v]),pairs,flush=True)
    if not any(high in v for v in values.values()): raise ValueError("No estimates "+code)
if __name__=="__main__":
    for code,(tid,q,phrase) in SPECS.items(): audit(code,tid,q,phrase)
