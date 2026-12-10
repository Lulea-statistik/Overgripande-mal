"""Read-only source discovery for ÖM.9.4–9.8."""
import json, urllib.parse
from enterprises import read, retry_json
from update_population import request, ROOT, TABLES, metadata_v2

TERMS={
"9.4":(["varken arbetar","varken arbetar eller studerar","UVAS"],["Unga som varken arbetar eller studerar"]),
"9.5":(["behöriga till yrkesprogram","behöriga till gymnasieskolans yrkesprogram","behöriga till gymnasiet","yrkesprogram"],["behörighet","slutbetyg årskurs 9"]),
"9.6":(["examen inom 4 år","examen inom fyra år","gymnasieexamen","examen inom"],["gymnasieexamen","genomströmning"]),
"9.7":(["sfi","svenska för invandrare"],["svenska för invandrare","SFI"]),
"9.8":(["etableringsuppdrag","etableringsprogram","90 dagar"],["etableringsuppdrag","etableringsprogram"])
}
def emit(tag,*args):
    print(tag,*[json.dumps(a,ensure_ascii=False) for a in args],flush=True)

def main():
    errors=[]
    for code,(kt,st) in TERMS.items():
        seen=set(); tables=set()
        for term in kt:
            try:
                for k in read("/kpi?"+urllib.parse.urlencode({"title":term})):
                    kid=k.get("id")
                    if not kid or kid in seen:continue
                    seen.add(kid)
                    emit("KPI",code,k)
                    title=k.get("title","").casefold()
                    relevant={"9.4":("varken","uvas"),"9.5":("behörig",),"9.6":("examen",),"9.7":("kurs","godkänd","klarat"),"9.8":("etablering",)}[code]
                    if not any(w in title for w in relevant):continue
                    for region in ("2580","0025","0000"):
                        try:
                            obs=list(read(f"/data/municipality/{region}/kpi/{kid}"))
                            emit("OBS",code,kid,region,obs)
                        except Exception as exc:emit("REFERENCE_UNAVAILABLE",code,kid,region,str(exc))
            except Exception as exc:
                emit("SEARCH_ERROR",code,term,str(exc));errors.append((code,term))
        for term in st:
            try:
                url=ROOT+"?"+urllib.parse.urlencode({"lang":"sv","query":term,"pageSize":100})
                d=retry_json(url,lambda:request(url))
                for t in (d.get("tables",[]) if isinstance(d,dict) else d):
                    tid=t.get("id")
                    if not tid or tid in tables:continue
                    tables.add(tid)
                    emit("SCB_TABLE",code,t)
                    title=t.get("label",t.get("title","")).casefold()
                    if not any(w in title for w in ("region","kommun","län","riket")):continue
                    TABLES[tid]=tid
                    raw=retry_json(tid,lambda:request(ROOT+"/"+tid+"/metadata?lang=sv"))
                    emit("SCB_META",code,tid,{k:v for k,v in raw.items() if k not in ("dimension","value","status")})
                    for v in metadata_v2(tid)["variables"]:
                        pairs=dict(zip(v["values"],v["valueTexts"]))
                        if v["code"].casefold()=="region":pairs={k:pairs.get(k) for k in ("2580","25","00")}
                        emit("SCB_DIM",code,tid,v["code"],pairs)
            except Exception as exc:
                emit("SEARCH_ERROR",code,term,str(exc));errors.append((code,term))
        emit("SUMMARY",code,{"kpi_candidates":len(seen),"scb_tables":len(tables),"status":"candidate only"})
    if errors:raise SystemExit("Search errors: "+str(errors))
if __name__=="__main__":main()
