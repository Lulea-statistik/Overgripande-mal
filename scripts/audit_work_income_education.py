"""Read-only discovery of employment, net income and education indicators."""
import json, urllib.parse, re
from enterprises import read, retry_json
from update_population import request, ROOT, TABLES, metadata_v2, data_v2
SEARCH={"9.1":["förvärvsarbetande","sysselsättningsgrad"],"9.2":["mediannettoinkomst","nettoinkomst"],"9.9":["eftergymnasial utbildning"]}
QUERIES={"9.1":["Förvärvsintensitet","arbetsmarknadsstatus","sysselsättningsgrad"],"9.2":["Nettoinkomst"],"9.9":["Befolkningens utbildning","utbildningsnivå"]}
def norm(s): return " ".join(s.casefold().replace("–","-").split())
def get(url): return retry_json(url,lambda:request(url))
def main():
    candidates={}
    for code,terms in SEARCH.items():
        seen=set()
        for term in terms:
            for k in read("/kpi?"+urllib.parse.urlencode({"title":term})):
                kid=k.get("id")
                if not kid or kid in seen: continue
                seen.add(kid)
                title=norm(k.get("title",""))
                if code=="9.1" and not ("20-64" in title or "20-65" in title): continue
                if code=="9.9" and not ("25-64" in title or "25-65" in title): continue
                print("LABOUR KOLADA CANDIDATE",code,json.dumps(k,ensure_ascii=False),flush=True)
                # Compare source-published values, never equate a proxy automatically.
                for region in ("2580","0025","0000"):
                    try:
                        obs=list(read(f"/data/municipality/{region}/kpi/{kid}"))
                        print("LABOUR KOLADA OBS",code,kid,region,json.dumps(obs,ensure_ascii=False),flush=True)
                    except Exception as exc:
                        print("LABOUR KOLADA UNAVAILABLE",kid,region,str(exc),flush=True)
        for term in QUERIES[code]:
            url=ROOT+"?"+urllib.parse.urlencode({"lang":"sv","query":term,"pageSize":100})
            d=get(url)
            tables=d.get("tables",[]) if isinstance(d,dict) else d
            print("LABOUR SCB SEARCH",code,term,len(tables),flush=True)
            for t in tables:
                tid=t.get("id"); label=t.get("label",t.get("title",""))
                if not tid: continue
                print("LABOUR SCB TABLE",code,tid,label,flush=True)
                l=norm(label)
                if code=="9.1" and not ("förvärvsintensitet" in l or "arbetsmarknadsstatus" in l or "sysselsättningsgrad" in l): continue
                if code=="9.2" and "nettoinkomst" not in l: continue
                if code=="9.9" and "utbildningsnivå" not in l: continue
                if "region" not in l and "kommun" not in l: continue
                candidates.setdefault(tid,set()).add(code)
    for tid in ("TAB4356","TAB5117","TAB6367"): candidates.setdefault(tid,set()).add("9.1")
    for tid,codes in sorted(candidates.items()):
        TABLES[tid]=tid
        try:
            raw=get(ROOT+"/"+tid+"/metadata?lang=sv")
            meta=metadata_v2(tid)
            print("LABOUR SCB META",tid,sorted(codes),json.dumps({k:v for k,v in raw.items() if k not in ("dimension","value","status")},ensure_ascii=False),flush=True)
            for v in meta["variables"]:
                pairs=dict(zip(v["values"],v["valueTexts"]))
                if v["code"]=="Region": pairs={k:pairs.get(k) for k in ("2580","25","00")}
                print("LABOUR SCB DIM",tid,v["code"],json.dumps(pairs,ensure_ascii=False),flush=True)
            # Direct reference extracts only for known exact historical RAMS tables.
            if tid not in ("TAB4356","TAB5117"): continue
            sel={}
            for v in meta["variables"]:
                k=v["code"]; pairs=dict(zip(v["values"],v["valueTexts"]))
                if k=="Region": chosen=["2580","25","00"]
                elif k=="Tid": chosen=[x for x in pairs if x.isdigit() and int(x)>=2010]
                elif k=="ContentsCode" and len(pairs)==1: chosen=list(pairs)
                elif k.lower() in ("kon","kön"): chosen=list(pairs)
                else: chosen=[x for x,t in pairs.items() if norm(t) in ("totalt","samtliga","samtliga födelseländer","inrikes och utrikes födda","båda","inrikes och utrikes födda totalt")]
                if not chosen or not set(chosen)<=pairs.keys(): raise ValueError("Unresolved selection "+k)
                sel[k]=chosen
            query=[{"code":k,"selection":{"filter":"item","values":v}} for k,v in sel.items()]
            data=retry_json(tid,lambda:data_v2(tid,query))
            print("LABOUR RAMS AXES",tid,json.dumps(sel,ensure_ascii=False),flush=True)
            for row in data["data"]: print("LABOUR RAMS OBS",tid,json.dumps(row,ensure_ascii=False),flush=True)
        except Exception as exc:
            print("LABOUR SCB UNRESOLVED",tid,str(exc),flush=True)
    print("LABOUR AUDIT SUMMARY",len(candidates),"candidate tables; definitions require review",flush=True)
if __name__=="__main__": main()
