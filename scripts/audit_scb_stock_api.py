import json
import urllib.request
import urllib.error
import urllib.parse

V1="https://api.scb.se/OV0104/v1/doris/sv/ssd/BO/BO0104"
V2="https://statistikdatabasen.scb.se/api/v2"
def get(url):
    print("GET",url,flush=True)
    try:
        with urllib.request.urlopen(url,timeout=45) as r:
            return json.load(r)
    except Exception as e:
        print(type(e).__name__,str(e),flush=True)
        return None

def walk(url,depth=0):
    if depth>3: return
    data=get(url)
    if not isinstance(data,list):
        print(json.dumps(data,ensure_ascii=False)[:2000])
        return
    for item in data:
        print(json.dumps(item,ensure_ascii=False),flush=True)
        if item.get("type")=="l":
            walk(url+"/"+urllib.parse.quote(item["id"]),depth+1)
        elif item.get("type")=="t" and ("lägenheter" in item.get("text","").lower() or item.get("id") in ("BO0104T01","BO0104AG")):
            meta=get(url+"/"+urllib.parse.quote(item["id"]))
            if meta:
                for v in meta.get("variables",[]):
                    print("V1 variable",v["code"],len(v["values"]),list(zip(v["values"],v["valueTexts"]))[:20],flush=True)

walk(V1)
for id in ("TAB821","TAB824"):
    for endpoint in ("","/metadata","/defaultselection"):
        data=get(f"{V2}/tables/{id}{endpoint}?lang=sv")
        if not data: continue
        if endpoint!="/metadata":
            print(json.dumps(data,ensure_ascii=False)[:12000],flush=True)
            continue
        print("Metadata dimensions",data.get("id"),data.get("size"),flush=True)
        for k,d in data.get("dimension",{}).items():
            cat=d.get("category",{})
            print(k,d.get("label"),len(cat.get("index",[])),list(cat.get("label",{}).items())[:30],flush=True)
        if id!="TAB821": continue
        dims=data.get("dimension",{})
        params={"lang":"sv","outputFormat":"json-stat2"}
        valid=True
        for k,d in dims.items():
            labels=d.get("category",{}).get("label",{})
            key=k.lower()
            if key=="region": codes=[x for x in ("2580","25","00") if x in labels]
            elif key=="tid": codes=[x for x in ("2013","2025") if x in labels]
            elif key=="hustyp": codes=[x for x,t in labels.items() if t.strip().casefold() in {"småhus","flerbostadshus","specialbostäder","övriga hus"}]
            elif key=="contentscode" and len(labels)==1: codes=list(labels)
            else: codes=[]
            if not codes: valid=False
            params["valueCodes["+k+"]"]=",".join(codes)
        if valid and dims:
            out=get(f"{V2}/tables/{id}/data?"+urllib.parse.urlencode(params))
            if out: print("V2 SAMPLE",json.dumps(out,ensure_ascii=False)[:20000],flush=True)
