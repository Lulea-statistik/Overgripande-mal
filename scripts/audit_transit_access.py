import itertools, json, math, urllib.request, urllib.parse
URL="https://statistikdatabasen.scb.se/api/v2/tables/TAB4948"
def get(url):
    with urllib.request.urlopen(url,timeout=90) as r: return json.load(r)
def codes(d):
    i=d["category"]["index"]
    return sorted(i,key=i.get) if isinstance(i,dict) else i
meta=get(URL+"/metadata?lang=sv")
print("METADATA",json.dumps(meta,ensure_ascii=False),flush=True)
dims=meta["dimension"]
def unique(items,what):
    if len(items)!=1: raise ValueError(f"{what}: expected one match, got {items}")
    return items[0]
regions=["2580","25","00"]
sel={}
for k in meta["id"]:
    d=dims[k]; labels=d["category"]["label"]; name=d.get("label","").casefold()
    if k=="Region":
        if not set(regions)<=set(labels): raise ValueError("Missing regions")
        sel[k]=regions
    elif k=="Tid":
        sel[k]=[x for x in codes(d) if x.isdigit() and int(x)>=2014]
    elif k=="ContentsCode":
        sel[k]=[unique([x for x,t in labels.items() if t.strip().casefold()=="andel"],k)]
    elif "avstånd" in name:
        sel[k]=[unique([x for x,t in labels.items() if "500" in t and "1500" not in t and "1 500" not in t],k)]
    elif "tätort" in name or "kön" in name:
        sel[k]=[unique([x for x,t in labels.items() if t.strip().casefold() in ("totalt","samtliga","båda könen","män och kvinnor","kvinnor och män")],k)]
    else: raise ValueError(f"Unknown dimension {k}: {name}")
print("SELECTION",json.dumps(sel,ensure_ascii=False),flush=True)
params={"lang":"sv","outputFormat":"json-stat2"}
params.update({f"valueCodes[{k}]":",".join(v) for k,v in sel.items()})
d=get(URL+"/data?"+urllib.parse.urlencode(params))
if set(d["id"])!=set(sel): raise ValueError("Unexpected result dimensions")
for k in d["id"]:
    if set(codes(d["dimension"][k]))!=set(sel[k]): raise ValueError("Unexpected result categories "+k)
keys=list(itertools.product(*(codes(d["dimension"][k]) for k in d["id"])))
if len(keys)!=math.prod(d["size"]): raise ValueError("Unexpected result size")
values=d["value"]
if isinstance(values,list) and len(values)!=len(keys): raise ValueError("Wrong value length")
rows={}
for i,key in enumerate(keys):
    item=dict(zip(d["id"],key)); r=item["Region"]; y=int(item["Tid"])
    v=values[i] if isinstance(values,list) else values.get(str(i))
    if (r,y) in rows: raise ValueError("Duplicate observation")
    if v is not None and (not isinstance(v,(int,float)) or not math.isfinite(v) or not 0<=v<=100): raise ValueError("Invalid percentage")
    rows[r,y]=v
    print("OBS",r,y,v,flush=True)
controls={"2580":[85.1,85.7,86.4,86.5,87.9,88,87.8,87.6,87.7,87.3,87.4],"00":[78.7,79.4,79.4,79.6,81.1,81.4,81.1,80.9,80.8,81,80.9]}
checks=[]
for r,series in controls.items():
    for y,c in enumerate(series,2014):
        v=rows.get((r,y)); ok=v is not None and abs(v-c)<0.050001
        checks.append(ok); print("CONTROL",r,y,v,c,"MATCH" if ok else "DIFFERENCE",flush=True)
print("SUMMARY",sum(checks),"of",len(checks),"controls match;",sum(v is not None for v in rows.values()),"observations",flush=True)
print("Audit only; no production publication.",flush=True)
