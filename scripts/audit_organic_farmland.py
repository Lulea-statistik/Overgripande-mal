import json, urllib.request, urllib.parse, itertools, math
ROOT="https://statistik.jordbruksverket.se/PXWeb/api/v1/sv/"
DB="Jordbruksverkets statistikdatabas"
ECO="Ekologisk produktion/1 Ekologiskt odlad jordbruksmark"
def read(path,body=None):
    url=ROOT+urllib.parse.quote(DB+"/"+path,safe="/")
    req=urllib.request.Request(url,data=json.dumps(body).encode() if body else None,headers={"Content-Type":"application/json","User-Agent":"Lulea-statistik audit"})
    with urllib.request.urlopen(req,timeout=90) as r: return json.load(r)
def query(path,selector):
    meta=read(path)
    print("METADATA",path,json.dumps(meta,ensure_ascii=False),flush=True)
    selections=[]
    for v in meta["variables"]:
        pairs=list(zip(v["values"],v["valueTexts"]))
        chosen=selector(v,pairs)
        if not chosen: raise ValueError("No matching values: "+v["code"])
        selections.append({"code":v["code"],"selection":{"filter":"item","values":chosen}})
    print("SELECTION",json.dumps(selections,ensure_ascii=False),flush=True)
    d=read(path,{"query":selections,"response":{"format":"json-stat2"}})
    if set(d["id"])!={s["code"] for s in selections}: raise ValueError("Unexpected dimensions")
    def codes(k):
        idx=d["dimension"][k]["category"]["index"]
        return sorted(idx,key=idx.get) if isinstance(idx,dict) else idx
    for s in selections:
        if set(codes(s["code"]))!=set(s["selection"]["values"]): raise ValueError("Unexpected categories")
    keys=list(itertools.product(*(codes(k) for k in d["id"])))
    if len(keys)!=math.prod(d["size"]): raise ValueError("Unexpected cell count")
    observations=[]
    for i,key in enumerate(keys):
        val=d["value"][i] if isinstance(d["value"],list) else d["value"].get(str(i))
        status=d.get("status",{})
        flag=(status[i] if isinstance(status,list) and i<len(status) else status.get(str(i)) if isinstance(status,dict) else None)
        if val is not None and (not isinstance(val,(int,float)) or not math.isfinite(val) or val<0): raise ValueError("Invalid value")
        labels={k:d["dimension"][k]["category"]["label"][c] for k,c in zip(d["id"],key)}
        print("OBS",path,json.dumps(labels,ensure_ascii=False),val,"STATUS",flag,flush=True)
        observations.append((labels,val,flag))
    return observations
def select(v,pairs):
    label=v["text"].casefold()
    if "kommun" in label:
        chosen=[c for c,t in pairs if t.strip().casefold()=="2580 luleå"]
        if len(chosen)!=1: raise ValueError("Luleå label missing or ambiguous")
        print("VERIFIED REGION",chosen[0],"2580 LULEÅ",flush=True)
        return chosen
    if "län" in label or "region" in label:
        chosen=[c for c,t in pairs if "riket" in t.casefold() or "norrbotten" in t.casefold()]
        if len(chosen)!=2: raise ValueError("Expected Norrbotten and riket: "+str(chosen))
        return chosen
    if "år" in label or label=="tid": return [c for c,t in pairs if t.isdigit() and 2010<=int(t)<=2025]
    return [c for c,t in pairs]
eco={}
for table in ("JO0104C3.px","JO0104C06.px"):
    for labels,val,flag in query(ECO+"/"+table,select):
        region=(labels.get("Kommun") or labels.get("Län")).split()[0]
        measure=labels.get("Variabel","Areal, hektar")
        eco[region,int(labels["År"]),labels["Ägoslag"],labels["Omställd/under omställning"],measure]=val
AREA="Arealer/1 Riket län kommun"
den={}
for table,land in (("JO0104B1.px","Åkermark"),("JO0104B2.px","Åkermark"),("JO0104B6.px","Betesmark"),("JO0104B7.px","Betesmark")):
    def area_select(v,pairs):
        label=v["text"].casefold()
        if "gröda" in label or "gröds" in label:
            def norm(s):
                return " ".join(s.casefold().replace(","," ").split())
            target={"Åkermark":{"total åkermark","åkermark totalt","summa åkermark","åker totalt","totalt åkermark","totalt"},"Betesmark":{"total betesmark","betesmark totalt","summa betesmark","totalt betesmark","betesmark och slåtteräng totalt","total betesmark och slåtteräng","totalt"}}[land]
            chosen=[c for c,t in pairs if norm(t) in target]
            if len(chosen)!=1: raise ValueError("Ambiguous total category "+str(pairs))
            return chosen
        if "variabel" in label or "tabellinnehåll" in label:
            chosen=[c for c,t in pairs if "hektar" in t.casefold() and "areal" in t.casefold()]
            if len(chosen)!=1: raise ValueError("Ambiguous area unit "+str(pairs))
            return chosen
        return select(v,pairs)
    for labels,val,flag in query(AREA+"/"+table,area_select):
        region=(labels.get("Kommun") or labels.get("Län") or labels.get("Region")).split()[0]
        key=(region,int(labels["År"]),land)
        if key in den: raise ValueError("Duplicate denominator "+str(key))
        den[key]=val
for region in ("2580","25","00"):
    for y in range(2010,2026):
        a,b=[den.get((region,y,l)) for l in ("Åkermark","Betesmark")]
        den[region,y,"Total jordbruksmark"]=a+b if a is not None and b is not None else None
        for land in ("Total jordbruksmark","Åkermark","Betesmark"):
            d=den.get((region,y,land))
            for status in ("Totalt omställd/under omställning","Omställd mark","Mark under omställning"):
                e=eco.get((region,y,land,status,"Areal, hektar"))
                p=100*e/d if e is not None and d is not None and d>0 else None
                published=eco.get((region,y,land,status,"Andel ekologisk areal, procent"))
                diff=p-published if p is not None and published is not None else None
                if p is not None and p>100: print("QUALITY WARNING share above 100",region,y,land,status,flush=True)
                print("SHARE",json.dumps({"region":region,"year":y,"land":land,"status":status,"numerator":e,"denominator":d,"calculated":p,"published":published,"difference_pp":diff},ensure_ascii=False),flush=True)
                if region=="2580" and y==2025 and land=="Total jordbruksmark":
                    print("CONTROL 9 percent",status,p,"MATCH" if p is not None and 8.5<=p<9.5 else "NO MATCH",flush=True)
print("Audit only. No production changes.",flush=True)
