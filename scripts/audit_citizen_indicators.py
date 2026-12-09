"""Read-only SCB question discovery, exact cells and coverage."""
import datetime, math, json, re, unicodedata
from update_population import TABLES, metadata_v2, data_v2
from enterprises import retry_json
TARGETS={"2.4":("politisk","beslut"),"2.5":("påverk","verksamhet"),"3.5":("idrott","motion"),"3.8":("kultur","nöje")}
def norm(s): return unicodedata.normalize("NFKC",s).casefold()
def main():
    tid="TAB5878"; TABLES[tid]=tid
    meta=retry_json(tid,lambda:metadata_v2(tid))
    variables={v["code"]:v for v in meta["variables"]}
    required={"Region","Tid","MedBakgrund","ContentsCode"}
    if not required<=variables.keys() or len(variables)!=5: raise ValueError("Unexpected dimensions")
    qdim=next(k for k in variables if k not in required)
    maps={k:dict(zip(v["values"],v["valueTexts"])) for k,v in variables.items()}
    for k,m in maps.items():
        print("CITIZEN META",k,json.dumps(m if k!="Region" else {r:m.get(r) for r in ("2580","25","00")},ensure_ascii=False),flush=True)
    for k,label in (("000005EG","andel höga betyg (mycket och ganska bra)"),("000005EH","andel höga betyg (mycket och ganska bra) - osäkerhetstal")):
        if norm(maps["ContentsCode"].get(k,"")).strip()!=label: raise ValueError("Unexpected contents definition "+k)
    if norm(maps["MedBakgrund"].get("000","")).strip()!="samtliga": raise ValueError("Unexpected total background")
    years=[y for y in maps["Tid"] if y.isdigit() and 2021<=int(y)<=datetime.date.today().year]
    backgrounds=["000"]
    # Discover sex/background categories without imposing code assumptions.
    backgrounds += [k for k,t in maps["MedBakgrund"].items() if norm(t).strip() in ("kvinnor","män","kvinna","man")]
    backgrounds=list(dict.fromkeys(backgrounds))
    candidates={}
    for code,terms in TARGETS.items():
        matches={q:t for q,t in maps[qdim].items() if all(term in norm(t) for term in terms)}
        # Broader diagnostic search, for revised wording or split questions.
        broad={q:t for q,t in maps[qdim].items() if any(term in norm(t) for term in terms)}
        print("CITIZEN TARGET",code,json.dumps({"strict":matches,"broad":broad},ensure_ascii=False),flush=True)
        for q,t in matches.items(): candidates.setdefault(q,set()).add(code)
    candidates["1240"]={"control_6.4"}
    if "1240" not in maps[qdim] or "rekommendera" not in norm(maps[qdim]["1240"]): raise ValueError("Control question not found")
    for q,codes in candidates.items():
        if q not in maps[qdim]: raise ValueError("Unknown question")
        values={}
        for content in ("000005EG","000005EH"):
            sels={"Region":["2580","25","00"],"Tid":years,"MedBakgrund":backgrounds,qdim:[q],"ContentsCode":[content]}
            query=[{"code":k,"selection":{"filter":"item","values":v}} for k,v in sels.items()]
            axes=[k for k in sels if k!="ContentsCode"]
            result=retry_json(tid,lambda:data_v2(tid,query))
            seen=set()
            for row in result["data"]:
                key=tuple(row["key"])
                if key in seen: raise ValueError("Duplicate cell")
                seen.add(key)
                rec=dict(zip(axes,key))
                raw=row["values"][0]
                if raw=="..": continue
                v=float(raw)
                if not math.isfinite(v) or not 0<=v<=100: raise ValueError("Invalid percentage")
                values.setdefault((rec["Region"],rec["Tid"],rec["MedBakgrund"]),{})[content]=v
            if len(seen)!=3*len(years)*len(backgrounds): raise ValueError("Incomplete cell grid")
        print("CITIZEN QUESTION",q,maps[qdim][q],sorted(codes),flush=True)
        for key,v in sorted(values.items()): print("CITIZEN OBS",json.dumps([q,*key,v.get("000005EG"),v.get("000005EH")],ensure_ascii=False),flush=True)
        print("CITIZEN COVERAGE",q,json.dumps({r:{"estimate":sum(k[0]==r and "000005EG" in v for k,v in values.items()),"matched":sum(k[0]==r and {"000005EG","000005EH"}<=v.keys() for k,v in values.items())} for r in ("2580","25","00")}),flush=True)
        if q=="1240":
            expected={"2580":74.2,"25":60.5,"00":63.9}
            for r,v in expected.items():
                actual=values.get((r,"2025","000"),{}).get("000005EG")
                if actual is None: raise ValueError("Missing control")
                print("CITIZEN CONTROL",r,actual,v,"MATCH" if abs(actual-v)<.051 else "REVISED",flush=True)
    print("Audit only: candidate labels are not automatic equivalence; pre-2021 series are not spliced.",flush=True)
if __name__=="__main__": main()
