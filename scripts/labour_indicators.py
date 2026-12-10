"""Annual labour indicators, verified against audit #100."""
import datetime, math, statistics
from enterprises import read, retry_json

REFS=["2580","25","00"]
SEX={"1":"män","2":"kvinnor","1+2":"totalt","4":"totalt","M":"män","K":"kvinnor","T":"totalt"}

def labour_indicator(code,TABLES,metadata_v2,data_v2):
    rows=[]
    def fetch(tid,first,last,selection,refs_only=False):
        TABLES[tid]=tid
        meta={v["code"]:dict(zip(v["values"],v["valueTexts"])) for v in retry_json(tid,lambda:metadata_v2(tid))["variables"]}
        mun=[r for r in meta["Region"] if len(r)==4 and r.isdigit() and not r.endswith("00")]
        if len(mun)!=290 or not set(REFS)<=meta["Region"].keys(): raise ValueError("Unexpected geography inventory")
        years=[y for y in meta["Tid"] if y.isdigit() and first<=int(y)<=last]
        if not years: raise ValueError("No years")
        sel={"Region":REFS if refs_only else mun+["25","00"],**selection,"Tid":years}
        if set(sel)!=set(meta) or any(not set(v)<=meta[k].keys() for k,v in sel.items()): raise ValueError("Unexpected SCB dimensions/codes "+tid)
        print("LABOUR SELECTION",tid,{k:[meta[k][x] for x in v] for k,v in sel.items() if k not in ("Region","Tid")},flush=True)
        result={}
        for start in range(0,len(sel["Region"]),50):
            batch={**sel,"Region":sel["Region"][start:start+50]}
            query=[{"code":k,"selection":{"filter":"item","values":v}} for k,v in batch.items()]
            data=retry_json(tid,lambda:data_v2(tid,query))["data"]
            expected=math.prod(len(v) for k,v in batch.items() if k!="ContentsCode")
            if len(data)!=expected: raise ValueError("Incomplete grid "+tid)
            for cell in data:
                key=tuple(cell["key"])
                if key in result: raise ValueError("Duplicate cell "+tid)
                raw=cell["values"][0]
                result[key]=None if raw==".." else float(raw)
        return result,years,mun
    def add(r,y,g,v,source,measure="main",ckm=None):
        if v is None:return
        if not math.isfinite(v) or v<0 or (measure!="median" and code!="9.2" and v>100): raise ValueError("Invalid value")
        rows.append(dict(region=r,year=int(y),sex=SEX[g],value=v,source=source,measure=measure,ckm=ckm))
    now=datetime.date.today().year
    if code=="9.1":
        x,years,mun=fetch("TAB3200",2020,now,{"Kon":["1","2","1+2"],"Alder":["20-64"],"Fodelseregion":["tot"],"ContentsCode":["000002NS"]})
        for (r,g,a,b,y),v in x.items():add(r,y,g,v,"SCB TAB3200 · BAS")
        for tid,first,last,content in [("TAB4356",2004,2018,"000000KX"),("TAB5117",2019,2021,"000004B8")]:
            x,_,_=fetch(tid,first,last,{"InrikesUtrikes":["83"],"Kon":["1","2","4"],"ContentsCode":[content]},True)
            for (r,b,g,y),v in x.items():add(r,y,g,v,"SCB "+tid+" · RAMS","historical")
    elif code=="9.2":
        x,years,mun=fetch("TAB4840",2000,now,{"Kon":["1","2"],"Alder":["20+"],"ContentsCode":["000001ON"]})
        for (r,g,a,y),v in x.items():
            add(r,y,g,v,"SCB TAB4840 · tkr","median")
            if g=="2":
                m=x.get((r,"1",a,y))
                add(r,y,"T",100*v/m if v is not None and m is not None and m>0 else None,"SCB TAB4840 · kvot")
    elif code=="9.9":
        # Kolada is the primary municipality series; SCB reference aggregates
        # are calculated separately from exact ages and disjoint levels.
        TABLES["TAB3981"]="TAB3981"
        meta={v["code"]:v["values"] for v in metadata_v2("TAB3981")["variables"]}
        mun=[r for r in meta["Region"] if len(r)==4 and r.isdigit() and not r.endswith("00")]
        if len(mun)!=290: raise ValueError("Unexpected municipalities")
        years=[y for y in meta["Tid"] if y.isdigit() and 2023<=int(y)<=now]
        for y in years:
            for rec in read(f"/data/kpi/N01982/year/{y}"):
                r=rec["municipality"]
                if r not in mun:continue
                for v in rec["values"]:
                    if v.get("gender") in ("T","K","M") and not v.get("isdeleted") and v.get("status") not in ("Privacy","Missing"):
                        add(r,y,v["gender"],v.get("value"),"Kolada N01982",ckm=None)
            x,_,_=fetch("TAB3981",int(y),int(y),{"Alder":[str(a) for a in range(25,65)],"UtbildningsNiva":["1","2","3","4","5","6","7","US"],"Kon":["1","2"],"ContentsCode":["UF0506A1"]},True)
            groups={}
            for (r,a,l,g,yr),v in x.items():
                if r=="2580":continue
                for sex in (g,"T"):groups.setdefault((r,sex),[]).append((l,v))
            for (r,g),cells in groups.items():
                if len(cells)!=(640 if g=="T" else 320) or any(v is None for l,v in cells):continue
                den=sum(v for l,v in cells)
                add(r,y,g,100*sum(v for l,v in cells if l in ("5","6","7"))/den if den>0 else None,"SCB TAB3981 · summerade delceller",ckm=int(y)>=2025)
    else:raise ValueError(code)
    keys=[(r["region"],r["year"],r["sex"],r["measure"]) for r in rows]
    if len(keys)!=len(set(keys)):raise ValueError("Duplicate production row")
    annual={}
    for y in years:
        obs={r["region"]:r["value"] for r in rows if r["year"]==int(y) and r["sex"]=="totalt" and r["measure"]=="main" and r["region"] in mun}
        # TAB4840 audit: Knivsta (0330) has published data from 2002,
        # before the administrative municipality was established in 2003.
        expected=set(mun)-({"0330"} if code=="9.2" and int(y)<2002 else set())
        missing=sorted(expected-set(obs))
        unexpected=sorted(set(obs)-expected)
        print("LABOUR COVERAGE",code,y,len(obs),"expected",len(expected),"missing",missing,"unexpected",unexpected,flush=True)
        if missing or unexpected:raise ValueError(f"{code} {y}: missing {missing}; unexpected {unexpected}")
        v=obs["2580"]
        annual[y]=dict(n=len(obs),rank=1+sum(x>v for x in obs.values()),percentile=100*(sum(x<v for x in obs.values())+.5*sum(x==v for x in obs.values()))/len(obs))
        if not all((r,int(y),"totalt","main") in keys for r in REFS):raise ValueError("Missing reference "+y)
    print("LABOUR PRODUCTION",code,len(rows),annual,flush=True)
    return rows,dict(annual=annual,years=years)
