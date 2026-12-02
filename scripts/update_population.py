import json, urllib.request, pathlib, datetime, re
BASE="https://api.scb.se/OV0104/v1/doris/sv/ssd/BE/BE0101/"
REGIONS={"2580":"Luleå","25":"Norrbotten","00":"Riket","2582":"Boden"}
def request(url, body=None):
    req=urllib.request.Request(url, data=json.dumps(body).encode() if body else None, headers={"Content-Type":"application/json","User-Agent":"Lulea-statistik/1.0"})
    with urllib.request.urlopen(req,timeout=90) as r: return json.load(r)
def fetch(path, measure, first, last):
    url=BASE+path
    meta=request(url)
    query=[]; axes=[]
    for v in meta["variables"]:
        code=v["code"]; labels=v["valueTexts"]; vals=v["values"]
        if code.lower()=="region": chosen=[x for x in REGIONS if x in vals]
        elif code.lower()=="tid": chosen=[x for x in vals if x.isdigit() and first<=int(x)<=last]
        elif code.lower()=="contentscode": chosen=[x for x,t in zip(vals,labels) if t.strip().casefold()==measure.casefold()]
        else:
            chosen=[x for x,t in zip(vals,labels) if t.strip().casefold() in ("totalt","samtliga","alla åldrar","samtliga åldrar","samtliga civilstånd","alla civilstånd","totalt båda könen","båda könen")]
            if not chosen and code.lower() in ("kon","kön") and len(vals)==2 and first<2025: chosen=vals
        print(f"{path}: {code}: {chosen}", flush=True)
        if not chosen: raise ValueError(f"{path}: cannot select {code}: {list(zip(vals,labels))[:15]}")
        query.append({"code":code,"selection":{"filter":"item","values":chosen}})
        if code.lower()!="contentscode": axes.append(code)
    result=request(url,{"query":query,"response":{"format":"json"}})
    columns=axes
    if not result.get("data"): raise ValueError(f"{path}: empty response")
    rows={}
    for row in result["data"]:
        keys=dict(zip(columns,row["key"])); region=keys.get("Region"); year=int(keys["Tid"]); value=row["values"][0]
        if region not in REGIONS or not re.fullmatch(r"-?\d+(\.\d+)?",value): continue
        key=(region,year); rows.setdefault(key,[]).append(float(value))
    return [{"region":r,"year":y,"value":sum(v),"source":path,"ckm":y>=2025} for (r,y),v in sorted(rows.items())]
def main():
    current=datetime.date.today().year-1
    specs={"8.4":[("BE0101C/BefArealTathetKon","Folkmängd",2010,current)],"8.5":[("BE0101J/Flyttningar97","Utflyttningar",2010,2024),("BE0101J/Flyttningar97CKM","Utflyttningar",2025,current)],"8.7":[("BE0101A/FkvotHVD","Försörjningskvot totalt",2010,current)]}
    output={"updated":datetime.datetime.now(datetime.timezone.utc).isoformat(),"regions":REGIONS,"series":{}}
    for code,parts in specs.items():
        rows=[]
        for path,measure,first,last in parts: rows+=fetch(path,measure,first,last)
        if code=="8.7":
            for row in rows: row["value"]/=100
        if not rows or any(r["year"]<2010 for r in rows): raise ValueError(code)
        expected={(r,y) for r in REGIONS for y in range(2010,current+1)}
        actual={(r["region"],r["year"]) for r in rows}
        if expected-actual: raise ValueError(f"{code}: missing region-years {sorted(expected-actual)}")
        if len(actual)!=len(rows): raise ValueError(f"{code}: duplicate region-years")
        print(f"{code}: {len(rows)} annual observations", flush=True)
        output["series"][code]=rows
    pathlib.Path("population-series.json").write_text(json.dumps(output,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
if __name__=="__main__": main()
