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
    for i,key in enumerate(keys):
        val=d["value"][i] if isinstance(d["value"],list) else d["value"].get(str(i))
        status=d.get("status",{})
        flag=(status[i] if isinstance(status,list) and i<len(status) else status.get(str(i)) if isinstance(status,dict) else None)
        if val is not None and (not isinstance(val,(int,float)) or not math.isfinite(val) or val<0): raise ValueError("Invalid value")
        labels={k:d["dimension"][k]["category"]["label"][c] for k,c in zip(d["id"],key)}
        print("OBS",path,json.dumps(labels,ensure_ascii=False),val,"STATUS",flag,flush=True)
    return meta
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
for table in ("JO0104C3.px","JO0104C06.px"):
    query(ECO+"/"+table,select)
# Discover the exact denominator tables without guessing identifiers.
def walk(path,depth=0):
    for item in read(path):
        title=item.get("text","")
        print("CATALOG",path,item.get("id"),title,item.get("type"),flush=True)
        if item.get("type")=="l" and depth<2 and (depth>0 or any(w in title.casefold() for w in ("kommun","riket","län"))):
            walk(path+"/"+item["id"],depth+1)
walk("Arealer")
print("Controls: municipal target 2025 rounds to 9 percent; national 2025 converted 15.0, combined 15.9; 2024 combined 16.6. Compare after denominator validation.",flush=True)
print("Audit only. No production changes.",flush=True)
