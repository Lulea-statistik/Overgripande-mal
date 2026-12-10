import ssl
import json, urllib.request, urllib.error, urllib.parse, pathlib, datetime, re, itertools, math
from organic_farmland import organic_farmland
from business_service import business_service
from enterprises import enterprises
from public_health import public_health
from citizen_indicators import citizen_indicators
from labour_indicators import labour_indicator
REGIONS={"2580":"Luleå","25":"Norrbotten","00":"Riket"}
def request(url, body=None):
    req=urllib.request.Request(url, data=json.dumps(body).encode() if body else None, headers={"Content-Type":"application/json","User-Agent":"Lulea-statistik/1.0"})
    try:
        with urllib.request.urlopen(req,timeout=90) as r: return json.load(r)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:1000]
        raise ValueError(f"{req.get_method()} {url}: HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        # Retry only certificate errors for the official energy host, using a
        # maintained public CA bundle, never an unverified SSL context.
        if urllib.parse.urlsplit(url).hostname!="pxexternal.energimyndigheten.se" or not isinstance(exc.reason,ssl.SSLCertVerificationError):
            raise
        import certifi
        print("Energy TLS: system trust failed; retry with certifi CA bundle",flush=True)
        context=ssl.create_default_context(cafile=certifi.where())
        with urllib.request.urlopen(req,timeout=90,context=context) as r: return json.load(r)
TABLES={"life_expectancy":"TAB4394","BO/BO0101/BO0101A/LghReHustypAr":"TAB2538","BE0101C/BefArealTathetKon":"TAB628","BE0101G/BefforandrKvRLK":"TAB5169","BE0101G/BefforandrKvRLKCKM":"TAB6481","BE0101A/FkvotHVD":"TAB4642","BE0101A/BefolkManad":"TAB5444","BE0101A/FolkmangdDecCKM":"TAB6776"}
ROOT="https://statistikdatabasen.scb.se/api/v2/tables"
def category_codes(d):
    idx=d["category"]["index"]
    return sorted(idx,key=idx.get) if isinstance(idx,dict) else idx
def metadata_v2(path):
    tid=TABLES[path]
    m=request(f"{ROOT}/{tid}/metadata?lang=sv")
    variables=[]
    for k in m["id"]:
        d=m["dimension"][k]
        codes=category_codes(d)
        variables.append({"code":k,"values":codes,"valueTexts":[d["category"]["label"][x] for x in codes]})
    return {"variables":variables}
def data_v2(path,query):
    tid=TABLES[path]
    selections={q["code"]:q["selection"]["values"] for q in query}
    if len(selections.get("ContentsCode",[]))!=1: raise ValueError("Expected one content code")
    params={"lang":"sv","outputFormat":"json-stat2"}
    params.update({f"valueCodes[{k}]":",".join(v) for k,v in selections.items()})
    d=request(f"{ROOT}/{tid}/data?"+urllib.parse.urlencode(params))
    dims=d["id"]
    if set(dims)!=set(selections): raise ValueError(f"{tid}: unexpected dimensions")
    axes=[category_codes(d["dimension"][k]) for k in dims]
    for k,codes in zip(dims,axes):
        if len(codes)!=len(selections[k]) or set(codes)!=set(selections[k]): raise ValueError(f"{tid}: unexpected codes {k}")
    if d["size"]!=[len(a) for a in axes]: raise ValueError("Unexpected dimension sizes")
    n=math.prod(map(len,axes))
    values=d["value"]
    if not isinstance(values,(list,dict)) or (isinstance(values,list) and len(values)!=n): raise ValueError("Unexpected value count")
    keys=[k for k in selections if k!="ContentsCode"]
    rows=[]
    for i,coords in enumerate(itertools.product(*axes)):
        record=dict(zip(dims,coords))
        v=values.get(str(i)) if isinstance(values,dict) else values[i]
        if v is not None and (isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v)): raise ValueError(f"{tid}: invalid numeric cell")
        value=".." if v is None else str(int(v)) if int(v)==v else str(v)
        rows.append({"key":[record[k] for k in keys],"values":[value]})
    print(f"{tid}: {n} cells via API v2",flush=True)
    return {"data":rows}

def fetch(path, measure, first, last):
    regions=[r for r in REGIONS if not (measure=="Utflyttningar" and r=="00")]
    meta=metadata_v2(path)
    query=[]; axes=[]
    for v in meta["variables"]:
        code=v["code"]; labels=v["valueTexts"]; vals=v["values"]
        if code.lower()=="region": chosen=[x for x in regions if x in vals]
        elif code.lower()=="tid": chosen=[x for x in vals if x.isdigit() and first<=int(x)<=last]
        elif code.lower() in ("forandringar","förändringar") and measure=="Utflyttningar": chosen=[x for x,t in zip(vals,labels) if x=="150" and t.strip().casefold()=="samtliga utflyttningar"]
        elif code.lower() in ("contentscode","forandringar","förändringar") and (code.lower()!="contentscode" or not path.startswith("BE0101G/")): chosen=[x for x,t in zip(vals,labels) if t.strip().casefold()==measure.casefold()]
        elif code.lower()=="contentscode" and len(vals)==1: chosen=vals
        elif code.lower()=="hustyp" and path.startswith("BO/BO0104/"):
            types={t.strip().casefold():x for x,t in zip(vals,labels)}
            required={"småhus","flerbostadshus","specialbostäder","övriga hus"}
            if not required<=types.keys(): raise ValueError(f"Missing stock categories: {list(zip(vals,labels))}")
            chosen=[types[t] for t in sorted(required)]
            housing_types=chosen
        elif code.lower()=="hustyp" and path.startswith("BO/"):
            print(f"Housing types: {list(zip(vals,labels))}",flush=True)
            chosen=[x for x,t in zip(vals,labels) if t.strip().casefold() in ("totalt","samtliga","samtliga hustyper","alla hustyper","småhus och flerbostadshus","totalt småhus och flerbostadshus")]
            if len(chosen)>1: raise ValueError("Ambiguous housing total")
            if not chosen:
                types={t.strip().casefold():x for x,t in zip(vals,labels)}
                if {"småhus","flerbostadshus"}<=types.keys(): chosen=[types["småhus"],types["flerbostadshus"]]
            housing_types=chosen
        elif code.lower()=="period": chosen=[x for x,t in zip(vals,labels) if t.strip().casefold() in ("helår","hela året","januari–december","januari-december","jan-dec","jan–dec")]
        elif code.lower() in ("kon","kön") and "TotSa" in vals: chosen=["TotSa"]
        elif code.lower() in ("kon","kön") and "1+2" in vals: chosen=["1+2"]
        else:
            chosen=[x for x,t in zip(vals,labels) if t.strip().casefold() in ("totalt","samtliga","alla åldrar","samtliga åldrar","samtliga civilstånd","alla civilstånd","totalt båda könen","båda könen")]
            if not chosen and code.lower() in ("kon","kön") and len(vals)==2 and last<2025: chosen=vals
        print(f"{path}: {code}: {chosen}", flush=True)
        if not chosen: raise ValueError(f"{path}: cannot select {code}: {list(zip(vals,labels))[:15]}")
        query.append({"code":code,"selection":{"filter":"item","values":chosen}})
        if code.lower()!="contentscode": axes.append(code)
    result=data_v2(path,query)
    columns=axes
    if not result.get("data"): raise ValueError(f"{path}: empty response")
    rows={}
    for row in result["data"]:
        keys=dict(zip(columns,row["key"])); region=keys.get("Region"); year=int(keys["Tid"]); value=row["values"][0]
        if region not in regions or not re.fullmatch(r"-?\d+(\.\d+)?",value): continue
        key=(region,year); rows.setdefault(key,[]).append(float(value))
    if path.startswith("BO/"):
        expected={(r,y) for r in regions for y in range(first,last+1)}
        if set(rows)!=expected or any(len(v)!=len(housing_types) or any(x<0 or not x.is_integer() for x in v) for v in rows.values()):
            raise ValueError("Incomplete housing observations or invalid counts")
    return [{"region":r,"year":y,"value":sum(v),"source":TABLES[path]+" (PxWeb API v2)","ckm":y>=2025 if not path.startswith("BO/") else None} for (r,y),v in sorted(rows.items())]
def stock_v2(first,last):
    url="https://statistikdatabasen.scb.se/api/v2/tables/TAB824"
    meta=request(url+"/metadata?lang=sv")
    selections={"Region":list(REGIONS),"Hustyp":["SMÅHUS","FLERBOST","ÖVRHUS","SPEC"],"Upplatelseform":["1","2","3","ÖVRIGT"],"ContentsCode":["BO0104AH"],"Tid":[str(y) for y in range(first,last+1)]}
    if set(meta["id"])!=set(selections): raise ValueError("Unexpected TAB824 dimensions")
    for k,codes in selections.items():
        labels=meta["dimension"][k]["category"]["label"]
        if not set(codes)<=set(labels): raise ValueError(f"TAB824 missing codes in {k}")
    params={"lang":"sv","outputFormat":"json-stat2"}
    params.update({f"valueCodes[{k}]":",".join(v) for k,v in selections.items()})
    result=request(url+"/data?"+urllib.parse.urlencode(params))
    dims=result["id"]
    if set(dims)!=set(selections): raise ValueError("Unexpected data dimensions")
    axes=[]
    for k in dims:
        idx=result["dimension"][k]["category"]["index"]
        codes=sorted(idx,key=idx.get) if isinstance(idx,dict) else idx
        if set(codes)!=set(selections[k]) or len(codes)!=len(selections[k]): raise ValueError(f"Unexpected data codes: {k}")
        axes.append(codes)
    if result["size"]!=[len(a) for a in axes]: raise ValueError("Unexpected dimension sizes")
    values=result["value"]
    expected=math.prod(map(len,axes))
    if not isinstance(values,(list,dict)) or (isinstance(values,list) and len(values)!=expected): raise ValueError("Unexpected value array")
    totals={}
    for i,coords in enumerate(itertools.product(*axes)):
        v=values.get(str(i)) if isinstance(values,dict) else values[i]
        if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or v<0 or int(v)!=v:
            raise ValueError(f"Missing or invalid TAB824 cell {coords}: {v}")
        key=dict(zip(dims,coords))
        pair=(key["Region"],int(key["Tid"]))
        totals[pair]=totals.get(pair,0)+int(v)
    print(f"TAB824: {expected} cells, {len(totals)} region-years",flush=True)
    return [{"region":r,"year":y,"value":v,"source":"TAB824 (PxWeb API v2)","ckm":None} for (r,y),v in sorted(totals.items())]

def age_ratios(path, first, last):
    if first>last: return []
    meta=metadata_v2(path)
    query=[]; axes=[]; groups={}
    for v in meta["variables"]:
        code=v["code"]; vals=v["values"]; labels=v["valueTexts"]; k=code.lower()
        if k=="region": chosen=[r for r in REGIONS if r in vals]
        elif k=="tid": chosen=[y for y in vals if re.fullmatch(r"\d{4}(?:M12)?",y) and first<=int(y[:4])<=last]
        elif k=="alder":
            # Prefer the exact three official age aggregates, otherwise disjoint single ages.
            for x,t in zip(vals,labels):
                t=t.replace("–","-").replace("−","-").strip().lower()
                t=re.sub(r"\s+"," ",t)
                t=t.replace(" år och uppåt"," år och äldre").replace(" år och över"," år och äldre")
                if re.fullmatch(r"0\s*-\s*19 år",t): groups[x]=0
                elif re.fullmatch(r"20\s*-\s*64 år",t): groups[x]=1
                elif re.fullmatch(r"65\s*(\+\s*(?:år)?|år och äldre|år eller äldre|år och däröver|-\s*(?:år)?| -  högsta ålder)",t): groups[x]=2
            if len(groups)!=3 or set(groups.values())!={0,1,2}:
                if last>=2025:
                    print(f"{path}: age metadata {list(zip(vals,labels))}",flush=True)
                    raise ValueError("CKM: exact broad age aggregates unavailable")
                groups={}
                for x,t in zip(vals,labels):
                    m=re.fullmatch(r"(\d+)\s*(?:\+\s*)?år(?:\s*(?:och äldre|eller äldre|och däröver))?",t.strip().lower())
                    if m:
                        a=int(m[1]); groups[x]=0 if a<20 else 1 if a<65 else 2
                ages=[int(re.match(r"\d+",t.strip())[0]) for x,t in zip(vals,labels) if x in groups]
                if not ages or sorted(ages)!=list(range(max(ages)+1)) or max(ages)<100: raise ValueError(f"{path}: incomplete age partition {ages}")
                if last>=2025: raise ValueError("CKM: exact broad age aggregates unavailable; do not sum single-age cells")
            chosen=list(groups)
        elif k in ("kon","kön"):
            chosen=[x for x,t in zip(vals,labels) if x in ("TotSa","1+2") or t.strip().casefold() in ("totalt","totalt, samtliga män och kvinnor","båda könen")]
            if not chosen and last<2025 and set(vals)=={"1","2"}: chosen=vals
        elif k=="contentscode" and len(vals)==1: chosen=vals
        else: raise ValueError(f"{path}: unexpected dimension {code}")
        if not chosen: raise ValueError(f"{path}: no selection for {code}")
        query.append({"code":code,"selection":{"filter":"item","values":chosen}})
        if k!="contentscode": axes.append(code)
    result=data_v2(path,query)
    totals={}; seen=set()
    for row in result["data"]:
        keys=dict(zip(axes,row["key"])); r=keys["Region"]; y=int(keys["Tid"][:4]); a=keys["Alder"]; value=row["values"][0]
        if tuple(row["key"]) in seen or not re.fullmatch(r"\d+",value): raise ValueError("Invalid age observation")
        seen.add(tuple(row["key"]))
        totals.setdefault((r,y),[0,0,0])[groups[a]]+=int(value)
    expected=1
    for q in query:
        if q["code"].lower()!="contentscode": expected*=len(q["selection"]["values"])
    if len(seen)!=expected: raise ValueError("Incomplete age data")
    return [{"region":r,"year":y,"value":round((v[0]+v[2])/v[1],6),"source":TABLES[path]+" (PxWeb API v2)","ckm":y>=2025,"method":"calculated_age_groups","age_counts":v} for (r,y),v in sorted(totals.items()) if v[1]>0]

def life_expectancy(current):
    path="life_expectancy"
    meta=metadata_v2(path)
    selections={}
    periods={}
    sexes={}
    for v in meta["variables"]:
        k=v["code"]; vals=v["values"]; labels=v["valueTexts"]
        if k=="Region": chosen=list(REGIONS)
        elif k=="Kon":
            sexes={x:t.strip().casefold() for x,t in zip(vals,labels) if t.strip().casefold() in ("män","kvinnor")}
            if set(sexes.values())!={"män","kvinnor"} or len(sexes)!=2: raise ValueError("Unexpected sex categories")
            chosen=list(sexes)
        elif k=="Tid":
            for x,t in zip(vals,labels):
                years=re.findall(r"\d{4}",t)
                if len(years)==2:
                    a,b=map(int,years)
                    if a>=2010 and b<=current and b-a==4: periods[x]=(a,b)
            chosen=list(periods)
            if set(periods.values())!={(y-4,y) for y in range(2014,current+1)} or len(periods)!=current-2013: raise ValueError("Incomplete five-year periods")
        elif k=="ContentsCode":
            chosen=[x for x,t in zip(vals,labels) if t.strip().casefold()=="medellivslängd"]
            if len(chosen)!=1: raise ValueError("Unexpected life expectancy measure")
        else: raise ValueError(f"Unexpected dimension {k}")
        if not chosen or not set(chosen)<=set(vals): raise ValueError(f"Invalid selection {k}")
        selections[k]=chosen
    query=[{"code":k,"selection":{"filter":"item","values":v}} for k,v in selections.items()]
    axes=[k for k in selections if k!="ContentsCode"]
    rows=[]
    for row in data_v2(path,query)["data"]:
        keys=dict(zip(axes,row["key"]))
        a,b=periods[keys["Tid"]]
        value=float(row["values"][0])
        if not math.isfinite(value) or not 0<value<120: raise ValueError("Invalid life expectancy")
        rows.append({"region":keys["Region"],"year":b,"period":f"{a}–{b}","period_start":a,"sex":sexes[keys["Kon"]],"value":value,"source":"TAB4394 (PxWeb API v2)","ckm":None})
    expected={(r,b,s) for r in REGIONS for a,b in periods.values() for s in sexes.values()}
    if len(rows)!=len(expected) or {(r["region"],r["year"],r["sex"]) for r in rows}!=expected: raise ValueError("Incomplete life expectancy cells")
    if current==2025:
        checks={("25","män"):80.22,("25","kvinnor"):83.73,("00","män"):81.79,("00","kvinnor"):85.07}
        for r in rows:
            k=(r["region"],r["sex"])
            if r["year"]==2025 and k in checks and abs(r["value"]-checks[k])>0.005: raise ValueError(f"Published control differs: {k}")
    return rows

def low_economic_standard():
    # SCB published income series starts 2011. Select the exact age and
    # national-median threshold, never combine rounded subgroup percentages.
    failures=[]
    for tid in ("TAB1123","TAB6685"):
        try:
            path="low_economic_standard"
            TABLES[path]=tid
            meta=metadata_v2(path)
            selections={}
            for v in meta["variables"]:
                k=v["code"]; vals=v["values"]; labels=v["valueTexts"]
                norm=lambda t: re.sub(r"\s+"," ",t.strip().casefold().replace("–","-").replace("−","-"))
                if k=="Region": chosen=list(REGIONS)
                elif k=="Tid":
                    chosen=[x for x in vals if x.isdigit() and 2011<=int(x)<=datetime.date.today().year-1]
                    if not chosen or set(map(int,chosen))!=set(range(2011,max(map(int,chosen))+1)) or max(map(int,chosen))<2024: raise ValueError("Incomplete income years")
                elif k=="Alder": chosen=[x for x,t in zip(vals,labels) if norm(t) in ("0-19 år","0-19")]
                elif k=="ContentsCode":
                    chosen=[x for x,t in zip(vals,labels) if norm(t) in ("inkomst < 60 procent","låg ekonomisk standard, procent","låg ekonomisk standard, andel","låg ekonomisk standard (%)")]
                elif k.lower() in ("inkomstslag","inkomsttyp","inkomst","inkomstbegrepp"):
                    chosen=[x for x,t in zip(vals,labels) if norm(t)=="disponibel inkomst per k.e. inkl. kapitalvinst"]
                elif k.lower() in ("hushallstyp","hushållstyp","hushall","hushåll"):
                    chosen=[x for x,t in zip(vals,labels) if norm(t) in ("samtliga personer","samtliga hushåll","samtliga","totalt")]
                else: raise ValueError(f"Unverified dimension {k}: {list(zip(vals,labels))[:15]}")
                if not chosen or not set(chosen)<=set(vals) or (k not in ("Region","Tid") and len(chosen)!=1):
                    raise ValueError(f"Cannot select {k}: {list(zip(vals,labels))[:20]}")
                selections[k]=chosen
                print(tid,k,chosen,flush=True)
            query=[{"code":k,"selection":{"filter":"item","values":v}} for k,v in selections.items()]
            axes=[k for k in selections if k!="ContentsCode"]
            rows=[]
            for row in data_v2(path,query)["data"]:
                keys=dict(zip(axes,row["key"]))
                value=float(row["values"][0])
                if not math.isfinite(value) or not 0<=value<=100: raise ValueError("Invalid percentage")
                rows.append({"region":keys["Region"],"year":int(keys["Tid"]),"value":value,"source":tid+" (PxWeb API v2)","ckm":None})
            expected={(r,int(y)) for r in REGIONS for y in selections["Tid"]}
            if len(rows)!=len(expected) or {(r["region"],r["year"]) for r in rows}!=expected: raise ValueError("Incomplete income observations")
            # Independent published SCB national series, 2011–2024.
            controls=[16.6,16.7,17.0,17.4,17.4,17.1,17.7,17.8,18.3,18.2,17.9,17.1,17.0,17.1]
            lookup={(r["region"],r["year"]):r["value"] for r in rows}
            if any(abs(lookup[("00",y)]-v)>0.051 for y,v in enumerate(controls,2011)):
                raise ValueError("National control series differs; inspect definition/revisions")
            if not 11.5<=lookup[("2580",2023)]<12.5: raise ValueError("Luleå 2023 differs from rounded report value; investigate")
            print(tid,"national controls and Luleå 2023 passed",flush=True)
            return sorted(rows,key=lambda r:(r["region"],r["year"]))
        except Exception as exc:
            failures.append(f"{tid}: {exc}")
            print(f"Candidate {tid} rejected: {exc}",flush=True)
    raise ValueError("; ".join(failures))

COUNTY_MUNICIPALITIES=["2505","2506","2510","2513","2514","2518","2521","2523","2560","2580","2581","2582","2583","2584"]

def election_counts(years):
    tid="TAB2685"
    TABLES[tid]=tid
    meta=metadata_v2(tid)
    selections={}
    category=None
    for v in meta["variables"]:
        k=v["code"]; vals=v["values"]; labels=v["valueTexts"]
        norm=lambda t:t.strip().casefold()
        print(tid,"METADATA",k,list(zip(vals,labels)) if k!="Region" else len(vals),flush=True)
        if k=="Region": chosen=COUNTY_MUNICIPALITIES
        elif k=="Tid": chosen=years
        elif k=="ContentsCode":
            allowed={"antal röster"}
            chosen=[x for x,t in zip(vals,labels) if norm(t) in allowed]
            if len(chosen)!=1: raise ValueError(f"{tid}: ambiguous count measure")
        elif k.lower() in ("parti","partier","partimm"):
            category=k
            # All ballots and nonvoters must form disjoint categories.
            allowed={"moderaterna","centerpartiet","folkpartiet","folkpartiet liberalerna","liberalerna","kristdemokraterna","miljöpartiet","socialdemokraterna","vänsterpartiet","sverigedemokraterna","övriga partier","ogiltiga valsedlar","ej röstande"}
            selected={x:norm(t) for x,t in zip(vals,labels) if norm(t) in allowed}
            required={"moderaterna","centerpartiet","kristdemokraterna","miljöpartiet","socialdemokraterna","vänsterpartiet","sverigedemokraterna","övriga partier","ogiltiga valsedlar","ej röstande"}
            if not required<=set(selected.values()) or len(selected)!=11 or len(vals)!=11 or len(set(selected.values())&{"folkpartiet","folkpartiet liberalerna","liberalerna"})!=1: raise ValueError("Unexpected party partition")
            chosen=list(selected)
        else: raise ValueError(f"{tid}: unexpected dimension {k}")
        if not chosen or not set(chosen)<=set(vals): raise ValueError(f"{tid}: missing selection {k}")
        selections[k]=chosen
    if category is None: raise ValueError("Missing partition dimension")
    query=[{"code":k,"selection":{"filter":"item","values":v}} for k,v in selections.items()]
    axes=[k for k in selections if k!="ContentsCode"]
    totals={}
    nonvoters={}
    seen=set()
    for row in data_v2(tid,query)["data"]:
        keys=dict(zip(axes,row["key"]))
        v=float(row["values"][0])
        if not math.isfinite(v) or v<0 or int(v)!=v: raise ValueError("Invalid election count")
        key=(keys["Region"],int(keys["Tid"]))
        cell=(*key,keys[category])
        if cell in seen: raise ValueError(f"Duplicate election count {cell}")
        seen.add(cell)
        totals[key]=totals.get(key,0)+int(v)
        if selected[keys[category]]=="ej röstande": nonvoters[key]=int(v)
    expected={(r,int(y)) for r in COUNTY_MUNICIPALITIES for y in years}
    if set(totals)!=expected or set(nonvoters)!=expected or seen!={(r,y,k) for r,y in expected for k in selections[category]}: raise ValueError("Incomplete election counts")
    return totals,nonvoters

def election_turnout():
    path="election_turnout"
    TABLES[path]="TAB2707"
    meta=metadata_v2(path)
    selections={}
    current=datetime.date.today().year
    for v in meta["variables"]:
        k=v["code"]; vals=v["values"]; labels=v["valueTexts"]
        if k=="Region": chosen=["00"]+COUNTY_MUNICIPALITIES
        elif k=="Tid":
            chosen=[x for x in vals if x.isdigit() and 2010<=int(x)<=current and (int(x)-2010)%4==0]
            if not chosen or set(map(int,chosen))!=set(range(2010,max(map(int,chosen))+1,4)) or max(map(int,chosen))<2026: raise ValueError("Incomplete election years")
        elif k=="ContentsCode":
            chosen=[x for x,t in zip(vals,labels) if x=="ME0104C6" and t.strip().casefold()=="valdeltagande i kommunfullmäktigval, procent"]
        else: raise ValueError(f"Unexpected election dimension {k}")
        if not chosen or not set(chosen)<=set(vals): raise ValueError(f"Missing selection {k}")
        selections[k]=chosen
    query=[{"code":k,"selection":{"filter":"item","values":v}} for k,v in selections.items()]
    axes=[k for k in selections if k!="ContentsCode"]
    lookup={}
    for row in data_v2(path,query)["data"]:
        keys=dict(zip(axes,row["key"]))
        value=float(row["values"][0])
        if not math.isfinite(value) or not 0<=value<=100: raise ValueError("Invalid turnout")
        lookup[(keys["Region"],int(keys["Tid"]))]=value
    years=selections["Tid"]
    expected={(r,int(y)) for r in selections["Region"] for y in years}
    if set(lookup)!=expected: raise ValueError("Incomplete direct turnout")
    # SCB statistical news 2022-11-21 (corrected 2022-11-23): national municipal turnout 80.5%.
    # Keep historical municipal report values unchanged; SKR reports 80.4%.
    for r,v in (("2580",83.42),("00",80.5)):
        if abs(lookup[(r,2022)]-v)>0.051: raise ValueError(f"2022 report control differs: {r} {lookup[(r,2022)]}")
    rows=[{"region":r,"year":int(y),"value":lookup[(r,int(y))],"source":"TAB2707 (PxWeb API v2)","ckm":None} for r in ("2580","00") for y in years]
    try:
        eligible,nonvoters=election_counts(years)
        deviations=[]
        for key,n in eligible.items():
            if n<=0 or nonvoters[key]>n: raise ValueError(f"Ballot reconciliation failed {key}")
            delta=abs(100*(n-nonvoters[key])/n-lookup[key])
            deviations.append(delta)
            if delta>0.051: raise ValueError(f"Municipal turnout control failed {key}: calculated {100*(n-nonvoters[key])/n}, published {lookup[key]}")
        county=[]
        for y in map(int,years):
            n=sum(eligible[(r,y)] for r in COUNTY_MUNICIPALITIES)
            votes=sum(eligible[(r,y)]-nonvoters[(r,y)] for r in COUNTY_MUNICIPALITIES)
            county.append({"region":"25","year":y,"value":100*votes/n,"source":"TAB2685 (PxWeb API v2), validated against TAB2707","ckm":None,"method":"weighted_election_turnout","votes":votes,"eligible":n})
        rows.extend(county)
        print(f"County turnout: {len(deviations)} municipal controls passed; max deviation {max(deviations):.6f} percentage points",flush=True)
    except Exception as exc:
        print(f"::warning::2.1 county unavailable: {exc}",flush=True)
    return sorted(rows,key=lambda r:(r["region"],r["year"]))

def chairwomen():
    root="https://api.kolada.se/v3"
    kpi="N05816"
    def read(path):
        url=root+path
        result=[]
        for _ in range(20):
            d=request(url)
            result.extend(d["values"])
            nxt=d.get("next_page")
            if not nxt: return result
            url=urllib.parse.urljoin(url,nxt)
            if not url.startswith(root+"/"): raise ValueError("Unexpected pagination URL")
        raise ValueError("Too many Kolada pages")
    meta=read("/kpi/"+kpi)
    if len(meta)!=1 or meta[0].get("id")!=kpi: raise ValueError("Unexpected KPI metadata")
    m=meta[0]
    print("Kolada metadata",m,flush=True)
    title=m.get("title","").casefold()
    desc=m.get("description","").casefold()
    if not all(x in title for x in ("kvinnor","ordförandeposter")) or not all(x in desc for x in ("kommunfullmäktige","scb")): raise ValueError("Unexpected indicator definition")
    years=list(range(2010,datetime.date.today().year+1,4))
    region_codes={"2580":"2580"}
    try:
        national=read("/municipality?title=Riket")
        exact=[x for x in national if x.get("title","").strip().casefold()=="riket"]
        print("Kolada national metadata",exact,flush=True)
        if len(exact)==1: region_codes["00"]=exact[0]["id"]
    except Exception as exc:
        print(f"::warning::2.6 national metadata: {exc}",flush=True)
    rows=[]
    for region,code in region_codes.items():
        try:
            data=read("/data/municipality/"+str(code)+"/kpi/"+kpi)
            local={}
            for item in data:
                if item.get("kpi")!=kpi or str(item.get("municipality"))!=str(code): raise ValueError("Unexpected data identity")
                year=int(item["period"])
                if year not in years: continue
                totals=[v.get("value") for v in item["values"] if v.get("gender")=="T"]
                if len(totals)!=1: raise ValueError(f"Expected single total for {year}")
                if totals[0] is None: continue
                v=float(totals[0])
                if not math.isfinite(v) or not 0<=v<=100 or year in local: raise ValueError(f"Invalid or duplicate observation {year}")
                local[year]=v
            if region=="2580":
                if 2022 not in local: raise ValueError("Missing 2022 local control")
                # Website reports 60.0; report text says 58. Preserve both as separate source statements.
                if abs(local[2022]-60)>0.051 and abs(local[2022]-58)>0.051: raise ValueError(f"2022 Luleå differs from both municipal sources: {local[2022]}")
            for y,v in sorted(local.items()):
                rows.append({"region":region,"year":y,"value":v,"source":"Kolada N05816 (SCB), API v3","ckm":None})
            print("2.6",region,"valår",local,flush=True)
        except Exception as exc:
            if region=="2580": raise
            print(f"::warning::2.6 national: {exc}",flush=True)
    if not any(r["region"]=="2580" for r in rows): raise ValueError("No Luleå observations")
    return rows

def protected_nature():
    path="protected_nature"
    TABLES[path]="TAB6828"
    meta=metadata_v2(path)
    selections={}
    norm=lambda t: re.sub(r"\s+"," ",t.strip().casefold())
    for v in meta["variables"]:
        k=v["code"]; vals=v["values"]; labels=v["valueTexts"]
        print("TAB6828 METADATA",k,list(zip(vals,labels)) if k!="Region" else [(x,t) for x,t in zip(vals,labels) if x in REGIONS],flush=True)
        if k=="Region": chosen=list(REGIONS)
        elif k=="Tid":
            chosen=[x for x in vals if x.isdigit() and 2010<=int(x)<=datetime.date.today().year-1]
            if not chosen or set(map(int,chosen))!=set(range(2010,max(map(int,chosen))+1)) or max(map(int,chosen))<2025: raise ValueError("Incomplete protected nature years")
        elif k=="ContentsCode":
            chosen=[x for x,t in zip(vals,labels) if norm(t)=="andel"]
        else:
            # The two remaining axes must select the published overlap-free
            # aggregate and the total environment, never sum individual forms.
            overlap=[x for x,t in zip(vals,labels) if norm(t) in ("totalt (överlapp borträknat)","total (överlapp borträknat)","summa utan överlapp","totalt, utan överlapp","totalt utan överlapp","samtliga skyddsformer, utan överlapp")]
            total=[x for x,t in zip(vals,labels) if norm(t) in ("totalt","total","totalareal","total areal","land och vatten","land- och vattenareal","land och allt vatten")]
            chosen=overlap or total
            if len(vals)==6 and not overlap: raise ValueError("Cannot verify overlap-free protection aggregate")
        if not chosen or not set(chosen)<=set(vals) or (k not in ("Region","Tid") and len(chosen)!=1): raise ValueError(f"TAB6828 ambiguous or missing selection {k}")
        selections[k]=chosen
        print("TAB6828 selection",k,chosen,flush=True)
    if len(selections)!=5: raise ValueError("Unexpected protected nature dimensions")
    query=[{"code":k,"selection":{"filter":"item","values":v}} for k,v in selections.items()]
    axes=[k for k in selections if k!="ContentsCode"]
    rows=[]
    seen=set()
    missing={}
    for row in data_v2(path,query)["data"]:
        keys=dict(zip(axes,row["key"]))
        key=(keys["Region"],int(keys["Tid"]))
        if key in seen: raise ValueError(f"Duplicate protected nature cell {key}")
        seen.add(key)
        raw=row["values"][0]
        if raw=="..":
            missing.setdefault(key[0],[]).append(key[1])
            print("TAB6828 missing source value",key,repr(raw),flush=True)
            continue
        v=float(raw)
        if not math.isfinite(v) or not 0<=v<=100: raise ValueError("Invalid protected nature share")
        # The county zeros in 2010–2013 are inconsistent with historical protection.
        # Keep the raw value in the audit log; do not generalize to other zero cells.
        if key[0]=="25" and key[1] in range(2010,2014) and v==0:
            missing.setdefault(key[0],[]).append(key[1])
            print("TAB6828 rejected implausible historical county value",key,repr(raw),flush=True)
            continue
        rows.append({"region":keys["Region"],"year":int(keys["Tid"]),"value":v,"source":"TAB6828 (PxWeb API v2)","ckm":None})
    expected={(r,int(y)) for r in REGIONS for y in selections["Tid"]}
    if seen!=expected: raise ValueError("Incomplete protected nature response grid")
    if not any(r["region"]=="2580" for r in rows): raise ValueError("No usable protected nature observations for Luleå")
    print("TAB6828 missing years",missing,flush=True)
    lookup={(r["region"],r["year"]):r["value"] for r in rows}
    # Independent comparison to municipal goal website; allow documented
    # historical revisions but do not silently substitute the website series.
    controls={"2580":[4.5,4.5,4.6,4.6,5.6,5.7,5.7,5.7,5.8,5.8,5.8,5.8],"00":[10.3,10.4,10.4,10.6,10.8,10.9,11.2,11.3,11.5,11.6,12.0,12.1]}
    for r,values in controls.items():
        diffs=[(y,lookup[(r,y)],v) for y,v in zip(range(2014,2026),values) if (r,y) in lookup and abs(lookup[(r,y)]-v)>0.051]
        unavailable=[y for y in range(2014,2026) if (r,y) not in lookup]
        print("TAB6828 municipal website differences",r,diffs,"unavailable controls",unavailable,flush=True)
    for r,control in (("2580",5.8),("00",12.1)):
        if (r,2025) in lookup and abs(lookup[(r,2025)]-control)>0.151:
            raise ValueError(f"Latest protected nature control differs: {r} {lookup[(r,2025)]}; verify definition")
        if (r,2025) not in lookup: print(f"::warning::4.3 latest control unavailable: {r} 2025",flush=True)
    return sorted(rows,key=lambda r:(r["region"],r["year"])),{r:sorted(ys) for r,ys in missing.items()}

def nature_distance():
    path="nature_distance"
    TABLES[path]="TAB4422"
    meta=metadata_v2(path)
    variables={v["code"]:v for v in meta["variables"]}
    if set(variables)!={"Region","Tid","ContentsCode"}: raise ValueError("Unexpected TAB4422 dimensions")
    if not set(REGIONS)<=set(variables["Region"]["values"]): raise ValueError("Missing regions")
    years=sorted(x for x in variables["Tid"]["values"] if x.isdigit() and int(x)>=2013)
    if not years: raise ValueError("No years")
    labels={"mean":"Medelavstånd, meter i jämna 100-tal","300":"Inom 300 meter, andel i procent","1000":"Inom 1 kilometer, andel i procent","3000":"Inom 3 kilometer, andel i procent","5000":"Inom 5 kilometer, andel i procent","10000":"Inom 10 kilometer, andel i procent"}
    contents=variables["ContentsCode"]
    codes=dict(zip(contents["valueTexts"],contents["values"]))
    print("TAB4422 content metadata",codes,flush=True)
    rows=[]; missing={}
    for measure,label in labels.items():
        if label not in codes: raise ValueError(f"TAB4422 missing measure {label}")
        query=[{"code":k,"selection":{"filter":"item","values":v}} for k,v in (("Region",list(REGIONS)),("Tid",years),("ContentsCode",[codes[label]]))]
        seen=set()
        for cell in data_v2(path,query)["data"]:
            r,y=cell["key"]; y=int(y)
            if (r,y) in seen: raise ValueError("Duplicate TAB4422 cell")
            seen.add((r,y))
            raw=cell["values"][0]
            if raw=="..":
                missing.setdefault(measure,{}).setdefault(r,[]).append(y)
                continue
            v=float(raw)
            if not math.isfinite(v) or v<0 or (measure!="mean" and v>100) or (measure=="mean" and v%100!=0): raise ValueError(f"Invalid TAB4422 {measure} value {v}")
            rows.append({"region":r,"year":y,"measure":measure,"value":v/1000 if measure=="mean" else v,"source":"TAB4422 (PxWeb API v2)","ckm":None})
        if seen!={(r,int(y)) for r in REGIONS for y in years}: raise ValueError("Incomplete TAB4422 grid")
    lookup={(r["region"],r["year"],r["measure"]):r["value"] for r in rows}
    if lookup.get(("2580",2025,"mean"))!=1.8: raise ValueError("Luleå 2025 mean distance differs from SCB published table (1800 m)")
    for r in REGIONS:
        for y in map(int,years):
            vals=[lookup[(r,y,m)] for m in ("300","1000","3000","5000","10000") if (r,y,m) in lookup]
            if vals!=sorted(vals): raise ValueError(f"Nonmonotonic cumulative distance shares {r} {y}")
    print("TAB4422 missing",missing,flush=True)
    print("TAB4422 mean observations",[(r["region"],r["year"],r["value"]) for r in rows if r["measure"]=="mean"],flush=True)
    return rows,missing

def energy_per_capita(population):
    path="energy_per_capita"
    TABLES[path]="TAB3654"
    variables={v["code"]:v for v in metadata_v2(path)["variables"]}
    for k,v in variables.items():
        print("TAB3654 metadata",k,[(x,t) for x,t in zip(v["values"],v["valueTexts"]) if k!="Region" or x in REGIONS],flush=True)
    if not {"Region","Tid","ContentsCode"}<=variables.keys() or len(variables)!=5: raise ValueError("Unexpected energy dimensions")
    other=[k for k in variables if k not in ("Region","Tid","ContentsCode")]
    def axis(fragment):
        matches=[k for k in other if fragment in k.casefold()]
        if len(matches)!=1: raise ValueError(f"Unrecognized energy axis {fragment}")
        return matches[0]
    sector=axis("forbruk"); fuel=axis("bransle")
    def select(k,predicate):
        v=variables[k]
        matches=[x for x,t in zip(v["values"],v["valueTexts"]) if predicate(t.strip().casefold())]
        if len(matches)!=1: raise ValueError(f"Ambiguous selection {k}: {matches}")
        return matches[0]
    total=lambda t: t in ("totalt","total","summa","samtliga","slutanvändning totalt","slutanv. totalt","totalt alla bränslen","totalt samtliga bränslen","totalt alla förbrukarkategorier") or t.startswith("totalt ")
    allsector=select(sector,total)
    industry=select(sector,lambda t:"industri" in t and "bygg" in t)
    allfuel=select(fuel,total)
    content=select("ContentsCode",lambda t:"slutanvändning" in t)
    years=sorted(x for x in variables["Tid"]["values"] if x.isdigit() and int(x)>=2010 and int(x)<datetime.date.today().year)
    if not years: raise ValueError("No energy years")
    lookup={}
    for s in (allsector,industry):
        selections={"Region":list(REGIONS),sector:[s],fuel:[allfuel],"Tid":years,"ContentsCode":[content]}
        query=[{"code":k,"selection":{"filter":"item","values":v}} for k,v in selections.items()]
        seen=set()
        for cell in data_v2(path,query)["data"]:
            r,ss,ff,y=cell["key"]; y=int(y)
            if (r,y) in seen: raise ValueError("Duplicate energy cell")
            seen.add((r,y))
            raw=cell["values"][0]
            if raw=="..": continue
            value=float(raw)
            if not math.isfinite(value) or value<0: raise ValueError("Invalid energy value")
            lookup[r,y,s]=value
        if seen!={(r,int(y)) for r in REGIONS for y in years}: raise ValueError("Incomplete energy grid")
    pops={(r["region"],r["year"]):r["value"] for r in population}
    rows=[]; missing={}
    for r in REGIONS:
        for y in map(int,years):
            p=pops.get((r,y)); t=lookup.get((r,y,allsector)); i=lookup.get((r,y,industry))
            if t is not None and i is not None and i>t: raise ValueError(f"Industry exceeds total {r} {y}")
            for m,v in (("total",t),("excluding_industry",t-i if t is not None and i is not None else None)):
                if v is None or not p or p<=0:
                    missing.setdefault(m,{}).setdefault(r,[]).append(y)
                    continue
                rows.append({"region":r,"year":y,"measure":m,"value":v/p,"energy_mwh":v,"population":p,"source":"TAB3654 and SCB population (PxWeb API v2)","ckm":y>=2025,"method":"energy_per_capita"})
    actual={(r["region"],r["year"]):r["value"] for r in rows if r["measure"]=="total"}
    controls={"2580":{2014:171,2015:110,2017:170,2018:158,2019:161,2020:160,2021:164,2022:161,2023:163,2024:152},"00":dict(zip(range(2014,2025),[40,39,40,39,38,38,35,38,37,36,34]))}
    for r,ys in controls.items():
        print("TAB3654 municipal controls",r,[(y,actual.get((r,y)),v) for y,v in ys.items()],flush=True)
        if abs(actual.get((r,2024),-999)-ys[2024])>1: raise ValueError(f"2024 energy control differs {r}")
    print("TAB3654 missing",missing,flush=True)
    return rows,missing

def fossil_independent_cars():
    root="https://api.kolada.se/v3"
    def read(path):
        url=root+path
        result=[]
        for _ in range(100):
            d=request(url)
            result.extend(d["values"])
            nxt=d.get("next_page")
            if not nxt: return result
            url=urllib.parse.urljoin(url,nxt)
            if not url.startswith(root+"/"): raise ValueError("Unexpected pagination URL")
        raise ValueError("Too many Kolada pages")
    # Discover current ID by definition, since historical U00501 may have been replaced.
    candidates=read("/kpi?title="+urllib.parse.quote("Fossiloberoende personbilar"))
    matches=[]
    for m in candidates:
        title=m.get("title","").casefold()
        desc=m.get("description","").casefold()
        if all(x in title for x in ("fossiloberoende personbilar","geografiska")) and all(x in desc for x in ("hvo100","miljöfordon sverige","personbilar")) and "(-" not in title:
            matches.append(m)
    print("5.5 Kolada candidates",candidates,flush=True)
    if len(matches)!=1: raise ValueError("No unique matching current fossil-independent car KPI")
    kpi=matches[0]["id"]
    print("5.5 selected KPI",kpi,flush=True)
    controls={"2580":[8.5,13.2,15.8,18.0,20.0,22.4],"00":[12.2,16.5,19.3,21.7,23.7,26.0]}
    areas={"2580":"2580"}
    national=[x for x in read("/municipality?title=Riket") if x.get("title","").strip().casefold()=="riket"]
    if len(national)==1: areas["00"]=national[0]["id"]
    rows=[]
    for r,code in areas.items():
        seen=set(); local={}
        for item in read("/data/municipality/"+str(code)+"/kpi/"+kpi):
            if item.get("kpi")!=kpi or str(item.get("municipality"))!=str(code): raise ValueError("Unexpected KPI identity")
            y=int(item["period"])
            if y<2020: continue
            if y in seen: raise ValueError("Duplicate KPI year")
            seen.add(y)
            totals=[v.get("value") for v in item["values"] if v.get("gender")=="T"]
            if len(totals)!=1: raise ValueError("Expected one total")
            if totals[0] is None: continue
            v=float(totals[0])
            if not math.isfinite(v) or not 0<=v<=100: raise ValueError("Invalid vehicle share")
            local[y]=v
        for y,expected in zip(range(2020,2026),controls[r]):
            if y not in local or abs(local[y]-expected)>0.051: raise ValueError(f"5.5 control mismatch {r} {y}: {local.get(y)} vs {expected}")
        print("5.5 verified controls",r,local,flush=True)
        for y,v in sorted(local.items()):
            rows.append({"region":r,"year":y,"value":v,"source":f"Kolada {kpi} (Miljöfordon Sverige), API v3","ckm":None})
    # No unweighted county average and no mixed vehicle types.
    years=sorted({r["year"] for r in rows})
    present={(r["region"],r["year"]) for r in rows}
    return rows,{r:[y for y in years if (r,y) not in present] for r in REGIONS if any((r,y) not in present for y in years)}

def solar_capacity(population):
    root="https://api.kolada.se/v3"
    codes={"mw":"N45970","mw_small":"N45971","mw_medium":"N45972","mw_large":"N45973","count":"N45974","count_small":"N45975","count_medium":"N45976","count_large":"N45977"}
    areas={"2580":"2580","25":"0025","00":"0000"}
    def read(path):
        url=root+path
        rows=[]
        for _ in range(100):
            d=request(url)
            rows.extend(d["values"])
            nxt=d.get("next_page")
            if not nxt: return rows
            url=urllib.parse.urljoin(url,nxt)
            if not url.startswith(root+"/"): raise ValueError("Unexpected pagination URL")
        raise ValueError("Too many Kolada pages")
    pops={(r["region"],r["year"]):r["value"] for r in population}
    rows=[]; missing={}; observed={}
    for measure,kpi in codes.items():
        meta=read("/kpi/"+kpi)
        if len(meta)!=1 or meta[0].get("id")!=kpi: raise ValueError("Unexpected solar KPI metadata")
        title=meta[0]["title"].casefold()
        desc=meta[0]["description"].casefold()
        if "solcellsanläggningar" not in title or "energimyndigheten" not in desc or ("mw" not in title if measure.startswith("mw") else "antal" not in title): raise ValueError("Solar KPI definition changed")
        print("Solar metadata",kpi,meta[0]["title"],flush=True)
        for region,area in areas.items():
            seen=set()
            for item in read("/data/municipality/"+area+"/kpi/"+kpi):
                if item.get("kpi")!=kpi or str(item.get("municipality"))!=area: raise ValueError("Unexpected solar identity")
                y=int(item["period"])
                if y<2016 or y>=datetime.date.today().year: continue
                if y in seen: raise ValueError("Duplicate solar year")
                seen.add(y)
                totals=[v for v in item["values"] if v.get("gender")=="T"]
                if len(totals)!=1: raise ValueError("Expected one solar total")
                v=totals[0]
                if v.get("isdeleted") or v.get("value") is None or v.get("status") in ("Privacy","Missing"):
                    continue
                val=float(v["value"])
                if not math.isfinite(val) or val<0 or (measure.startswith("count") and not val.is_integer()): raise ValueError("Invalid solar value")
                observed[region,y,measure]=val
                rows.append({"region":region,"year":y,"measure":measure,"value":val,"source":f"Kolada {kpi} (Energimyndigheten)","ckm":None})
                if measure=="mw":
                    p=pops.get((region,y))
                    if p and p>0:
                        observed[region,y,"per_capita"]=val*1000000/p
                        rows.append({"region":region,"year":y,"measure":"per_capita","value":val*1000000/p,"population":p,"capacity_mw":val,"source":f"Kolada {kpi} (Energimyndigheten) / SCB folkmängd","ckm":y>=2025})
    if abs(observed.get(("2580",2024,"mw"),-999)-9.8)>0.051: raise ValueError("Solar report control differs")
    for region in areas:
        for y in range(2016,2026):
            for m in ("mw","count","per_capita"):
                if (region,y,m) not in observed: raise ValueError(f"Missing verified baseline {region} {y} {m}")
    years=range(2016,max(y for r,y,m in observed)+1)
    for m in list(codes)+["per_capita"]:
        for r in areas:
            gaps=[y for y in years if (r,y,m) not in observed]
            if gaps: missing.setdefault(m,{})[r]=gaps
    # Compare complete class breakdowns without reconstructing suppressed values.
    for r in areas:
        for y in years:
            for m in ("mw","count"):
                keys=[(r,y,m+s) for s in ("_small","_medium","_large")]
                if (r,y,m) in observed and all(k in observed for k in keys):
                    diff=sum(observed[k] for k in keys)-observed[r,y,m]
                    if abs(diff)>(0.021 if m=="mw" else 0):
                        print("Solar class discrepancy",r,y,m,diff,flush=True)
    print("Solar missing",missing,flush=True)
    print("Solar counts",{m:sum(x["measure"]==m for x in rows) for m in list(codes)+["per_capita"]},flush=True)
    return rows,missing

def transport_emissions():
    root="https://api.kolada.se/v3"
    kpi="N85073"
    areas={"2580":"2580","25":"0025","00":"0000"}
    def read(path):
        url=root+path
        rows=[]
        for _ in range(100):
            d=request(url)
            rows.extend(d["values"])
            nxt=d.get("next_page")
            if not nxt: return rows
            url=urllib.parse.urljoin(url,nxt)
            if not url.startswith(root+"/"): raise ValueError("Unexpected pagination URL")
        raise ValueError("Too many Kolada pages")
    meta=read("/kpi/"+kpi)
    if len(meta)!=1 or meta[0].get("id")!=kpi: raise ValueError("Unexpected transport KPI metadata")
    title=meta[0]["title"].casefold()
    desc=meta[0]["description"].casefold()
    if not all(t in title for t in ("växthusgaser","transporter","ton co2e/inv")) or not all(t in desc for t in ("nationella emissionsdatabasen","scb","geografiska området","per invånare")):
        raise ValueError("Transport indicator definition changed")
    print("Transport metadata",meta[0]["title"],flush=True)
    controls={"2580":[2.51,2.44,2.27,2.07,2.05,1.86,1.79,1.59,1.76,2.30],"00":[1.91,1.81,1.75,1.66,1.64,1.49,1.48,1.33,1.32,1.59]}
    rows=[]; observed={}; missing={}
    for region,area in areas.items():
        seen=set(); local={}
        for item in read("/data/municipality/"+area+"/kpi/"+kpi):
            if item.get("kpi")!=kpi or str(item.get("municipality"))!=area: raise ValueError("Unexpected transport identity")
            y=int(item["period"])
            if y<2010 or y>=datetime.date.today().year: continue
            if y in seen: raise ValueError("Duplicate transport year")
            seen.add(y)
            totals=[v for v in item["values"] if v.get("gender")=="T"]
            if len(totals)!=1: raise ValueError("Expected one transport total")
            v=totals[0]
            if v.get("isdeleted") or v.get("value") is None or v.get("status") in ("Privacy","Missing"): continue
            val=float(v["value"])
            if not math.isfinite(val) or val<0: raise ValueError("Invalid transport value")
            local[y]=val
            observed[region,y]=val
            rows.append({"region":region,"year":y,"value":val,"source":"Kolada N85073 (Nationella emissionsdatabasen och SCB)","ckm":None})
        baseline=[2010]+list(range(2015,2025))
        if any(y not in local for y in baseline): raise ValueError(f"Missing verified transport baseline {region}")
        # Historical emissions are revised by the source: log revisions rather than silently forcing old values.
        if region in controls:
            diffs={y:round(local[y]-v,8) for y,v in zip(range(2015,2025),controls[region]) if abs(local[y]-v)>0.005001}
            print("Transport control differences",region,diffs,flush=True)
        print("Transport series",region,local,flush=True)
    years=range(2010,max(y for r,y in observed)+1)
    for region in areas:
        gaps=[y for y in years if (region,y) not in observed]
        if gaps: missing[region]=gaps
    return rows,missing

def fear_going_out():
    root="https://api.kolada.se/v3"
    areas={"2580":"2580","25":"0025","00":"0000"}
    genders={"T":"totalt","M":"män","K":"kvinnor"}
    def read(path):
        url=root+path
        rows=[]
        for _ in range(100):
            d=request(url)
            rows.extend(d["values"])
            nxt=d.get("next_page")
            if not nxt: return rows
            url=urllib.parse.urljoin(url,nxt)
            if not url.startswith(root+"/"): raise ValueError("Unexpected pagination URL")
        raise ValueError("Too many Kolada pages")
    for k in ("U01420","U01532"):
        meta=read("/kpi/"+k)
        if len(meta)!=1 or meta[0].get("id")!=k: raise ValueError("Unexpected fear KPI metadata")
        title=meta[0]["title"].casefold()
        desc=meta[0]["description"].casefold()
        if not all(t in title for t in ("16-84","gå ut ensam")) or "folkhälsomyndigheten" not in desc: raise ValueError("Fear KPI definition changed")
        if k=="U01420" and ("ofta eller ibland" not in desc or "t-3 till t" not in desc): raise ValueError("Fear period definition changed")
        if k=="U01532" and "osäkerhetstal" not in title: raise ValueError("Wrong uncertainty KPI")
        print("Fear metadata",k,meta[0]["title"],flush=True)
    def series(k):
        values={}
        for region,area in areas.items():
            seen=set()
            for item in read("/data/municipality/"+area+"/kpi/"+k):
                if item.get("kpi")!=k or str(item.get("municipality"))!=area: raise ValueError("Unexpected fear identity")
                y=int(item["period"])
                if y<2010 or y>=datetime.date.today().year: continue
                for v in item["values"]:
                    g=v.get("gender")
                    if g not in genders: continue
                    key=(region,y,g)
                    if key in seen: raise ValueError("Duplicate fear observation")
                    seen.add(key)
                    if v.get("isdeleted") or v.get("value") is None or v.get("status") in ("Privacy","Missing"): continue
                    val=float(v["value"])
                    if not math.isfinite(val) or not 0<=val<=100: raise ValueError("Invalid fear value")
                    values[key]=val
        return values
    estimates=series("U01420")
    try:
        errors=series("U01532")
    except Exception as exc:
        print("::warning::Fear uncertainty unavailable: "+str(exc),flush=True)
        errors={}
    baseline={"2580":[2014,2016,2018,2020,2021,2022,2024],"25":[2010,2011,2012,2013,2014,2015,2016,2018,2020,2021,2022,2024],"00":[2016,2018,2020,2021,2022,2024]}
    for r,ys in baseline.items():
        if any((r,y,g) not in estimates for y in ys for g in genders): raise ValueError("Missing verified fear baseline "+r)
    controls={("2580",2024,"T"):22,("2580",2024,"M"):7,("2580",2024,"K"):38,("00",2024,"T"):28}
    print("Fear report controls",{str(k):round(estimates[k]-v,3) for k,v in controls.items()},flush=True)
    rows=[]
    for (r,y,g),v in sorted(estimates.items()):
        row={"region":r,"year":y,"sex":genders[g],"value":v,"source":"Kolada U01420 (Folkhälsomyndigheten)","ckm":None,"uncertainty":errors.get((r,y,g))}
        if r!="00": row.update({"period_start":y-3,"period":f"{y-3}–{y}"})
        else: row["period"]=f"{y} (referensår)"
        rows.append(row)
    years=range(2010,max(y for r,y,g in estimates)+1)
    missing={r:[y for y in years if (r,y,"T") not in estimates] for r in areas}
    print("Fear counts",len(rows),"matched uncertainty",sum(x["uncertainty"] is not None for x in rows),flush=True)
    return rows,missing

def violent_crime():
    root="https://api.kolada.se/v3"
    kpi="N07403"
    areas={"2580":"2580","25":"0025","00":"0000"}
    def read(path):
        url=root+path
        rows=[]
        for _ in range(100):
            d=request(url)
            rows.extend(d["values"])
            nxt=d.get("next_page")
            if not nxt: return rows
            url=urllib.parse.urljoin(url,nxt)
            if not url.startswith(root+"/"): raise ValueError("Unexpected pagination URL")
        raise ValueError("Too many Kolada pages")
    meta=read("/kpi/"+kpi)
    if len(meta)!=1 or meta[0].get("id")!=kpi: raise ValueError("Unexpected violent crime KPI metadata")
    title=meta[0]["title"].casefold()
    desc=meta[0]["description"].casefold()
    if not all(t in title for t in ("anmälda våldsbrott","100 000 inv")) or not all(t in desc for t in ("brå","scb","misshandel","våldtäkt","rån","brottsplats","100 000")):
        raise ValueError("Violent crime indicator definition changed")
    print("Violent crime metadata",meta[0]["title"],flush=True)
    controls={"2580":[786,707,874,843,944,827,780,855,827,847,1025,973],"00":[1102,1098,1129,1074,1057,1069,1049,1017,1020,1037,1050,1067]}
    rows=[]; observed={}; missing={}
    for region,area in areas.items():
        seen=set(); local={}
        for item in read("/data/municipality/"+area+"/kpi/"+kpi):
            if item.get("kpi")!=kpi or str(item.get("municipality"))!=area: raise ValueError("Unexpected violent crime identity")
            y=int(item["period"])
            if y<2010 or y>=datetime.date.today().year: continue
            if y in seen: raise ValueError("Duplicate violent crime year")
            seen.add(y)
            totals=[v for v in item["values"] if v.get("gender")=="T"]
            if len(totals)!=1: raise ValueError("Expected one violent crime total")
            v=totals[0]
            if v.get("isdeleted") or v.get("value") is None or v.get("status") in ("Privacy","Missing"): continue
            val=float(v["value"])
            if not math.isfinite(val) or val<0: raise ValueError("Invalid violent crime value")
            local[y]=val
            observed[region,y]=val
            rows.append({"region":region,"year":y,"value":val,"source":"Kolada N07403 (Brå och SCB)","ckm":None})
        baseline=[y for y in range(2010,2026) if not (region=='2580' and y==2013)]
        if any(y not in local for y in baseline): raise ValueError(f"Missing verified violent crime baseline {region}")
        # Log differences from the previously recorded municipal controls; cause not established.
        if region in controls:
            diffs={y:round(local[y]-v,8) for y,v in zip(range(2014,2026),controls[region]) if abs(local[y]-v)>0.500001}
            print("Violent crime control differences",region,diffs,flush=True)
        print("Violent crime series",region,local,flush=True)
    years=range(2010,max(y for r,y in observed)+1)
    for region in areas:
        gaps=[y for y in years if (region,y) not in observed]
        if gaps: missing[region]=gaps
    return rows,missing

def citizen_recommendation():
    tid="TAB5878"
    TABLES[tid]=tid
    meta=metadata_v2(tid)
    selections={}
    for v in meta["variables"]:
        k=v["code"]; vals=v["values"]; labels=v["valueTexts"]
        if k=="Region": chosen=list(REGIONS)
        elif k=="Tid": chosen=[x for x in vals if x.isdigit() and 2021<=int(x)<=datetime.date.today().year]
        elif k=="MedBakgrund": 
            chosen=["000"]
            if "000" not in vals or labels[vals.index("000")].strip().casefold()!="samtliga": raise ValueError("Unexpected background definition")
        elif k=="ContentsCode":
            chosen=["000005EG"]
            for code,expected in [("000005EG","andel höga betyg (mycket och ganska bra)"),("000005EH","andel höga betyg (mycket och ganska bra) - osäkerhetstal")]:
                if code not in vals or labels[vals.index(code)].strip().casefold()!=expected: raise ValueError("Unexpected recommendation content definition")
        else:
            chosen=["1240"]
            if "1240" not in vals or "rekommendera andra som inte bor här i kommunen att flytta hit" not in labels[vals.index("1240")].casefold(): raise ValueError("Unexpected recommendation question "+k)
        if not chosen or not set(chosen)<=set(vals): raise ValueError("Missing recommendation selection "+k)
        selections[k]=chosen
        print(tid,k,chosen,flush=True)
    if len(selections)!=5 or not {"Region","Tid","MedBakgrund","ContentsCode"}<=set(selections): raise ValueError("Unexpected recommendation dimensions")
    def fetch_cells(code):
        sel={**selections,"ContentsCode":[code]}
        query=[{"code":k,"selection":{"filter":"item","values":v}} for k,v in sel.items()]
        axes=[k for k in sel if k!="ContentsCode"]
        out={}
        for row in data_v2(tid,query)["data"]:
            keys=dict(zip(axes,row["key"]))
            raw=row["values"][0]
            if raw=="..": continue
            v=float(raw)
            if not math.isfinite(v) or not 0<=v<=100: raise ValueError("Invalid recommendation percentage")
            key=(keys["Region"],int(keys["Tid"]))
            if key in out: raise ValueError("Duplicate recommendation cell")
            out[key]=v
        return out
    estimates=fetch_cells("000005EG")
    try:
        errors=fetch_cells("000005EH")
    except Exception as exc:
        print("::warning::Recommendation uncertainty unavailable: "+str(exc),flush=True)
        errors={}
    controls={"2580":[68,70.5,77.1,69.4,74.2],"25":[63.6,65.9,66.9,62.7,60.5],"00":[62.3,62.6,62.3,63.2,63.9]}
    for r,vals in controls.items():
        for y,v in enumerate(vals,2021):
            if (r,y) not in estimates: raise ValueError("Missing verified recommendation baseline")
            if abs(estimates[r,y]-v)>0.051: print("Recommendation control difference",r,y,estimates[r,y]-v,flush=True)
    rows=[{"region":r,"year":y,"value":v,"source":"SCB TAB5878 (PxWeb API v2)","ckm":None,"uncertainty":errors.get((r,y))} for (r,y),v in sorted(estimates.items())]
    missing={r:[int(y) for y in selections["Tid"] if (r,int(y)) not in estimates] for r in REGIONS}
    missing={r:ys for r,ys in missing.items() if ys}
    print("Recommendation counts",len(rows),"matched uncertainty",sum(x["uncertainty"] is not None for x in rows),flush=True)
    return rows,missing

def plan_readiness():
    root="https://api.kolada.se/v3"
    kpi="N07923"
    def read(path):
        url=root+path
        rows=[]
        for _ in range(100):
            d=request(url)
            rows.extend(d["values"])
            nxt=d.get("next_page")
            if not nxt: return rows
            url=urllib.parse.urljoin(url,nxt)
            if not url.startswith(root+"/"): raise ValueError("Unexpected pagination URL")
        raise ValueError("Too many Kolada pages")
    meta=read("/kpi/"+kpi)
    if len(meta)!=1 or meta[0].get("id")!=kpi: raise ValueError("Wrong plan readiness metadata")
    title=meta[0]["title"].casefold()
    desc=meta[0]["description"].casefold()
    if not all(t in title for t in ("planberedskap","detaljplaner","31/12","1000 inv")) or not all(t in desc for t in ("skr","laga kraft","31 december")): raise ValueError("Plan readiness definition changed")
    areas=read("/municipality")
    municipalities={str(a["id"]) for a in areas if a.get("type")=="K"}
    county=set(COUNTY_MUNICIPALITIES)
    if len(municipalities)!=290 or not county<=municipalities or len(county)!=14: raise ValueError("Unexpected municipality roster")
    def extract(items,year=None):
        vals={}
        seen=set()
        for item in items:
            if item.get("kpi")!=kpi: raise ValueError("Wrong plan readiness KPI")
            a=str(item["municipality"]); y=int(item["period"])
            if year is not None and y!=year: raise ValueError("Wrong plan readiness year")
            if a not in municipalities: continue
            key=(a,y)
            if key in seen: raise ValueError("Duplicate plan readiness observation")
            seen.add(key)
            totals=[v for v in item["values"] if v.get("gender")=="T"]
            if len(totals)!=1: continue
            v=totals[0]
            if v.get("isdeleted") or v.get("value") is None or v.get("status") in ("Privacy","Missing"): continue
            val=float(v["value"])
            if not math.isfinite(val) or val<0: raise ValueError("Invalid plan readiness value")
            vals[key]=val
        return vals
    # Discover future survey years without inventing annual observations.
    local=extract(read("/data/municipality/2580/kpi/"+kpi))
    years=sorted(set(range(2015,2026,2))|{y for a,y in local if 2015<=y<=datetime.date.today().year})
    controls={2017:51.6328902,2019:58.89507714,2021:38.0,2023:3.27654,2025:26.524208}
    rows=[]
    for y in years:
        values=extract(read("/data/kpi/"+kpi+"/year/"+str(y)),y)
        lv=values.get(("2580",y))
        if lv!=local.get(("2580",y)): raise ValueError("Local and cross-sectional plan readiness values differ")
        if y in controls and lv is None: raise ValueError("Missing verified Lulea baseline")
        if y in controls and abs(lv-controls[y])>0.00001: print("Plan readiness revised local control",y,lv,controls[y],flush=True)
        if lv is not None:
            rows.append({"region":"2580","year":y,"value":lv,"source":"Kolada N07923 (SKR)","ckm":None,"quality_flag":"questioned_2023" if y==2023 else None})
        for r,roster in (("25",county),("00",municipalities)):
            vals=[v for (a,t),v in values.items() if a in roster]
            if not vals:
                if y<=2025: raise ValueError("Missing verified plan readiness comparison")
                continue
            rows.append({"region":r,"year":y,"value":sum(vals)/len(vals),"source":"Kolada N07923 (SKR)","ckm":None,"method":"unweighted_municipality_mean","reporting_count":len(vals),"municipality_count":len(roster),"quality_flag":"includes_questioned_2023" if y==2023 and lv is not None else None})
            print("Plan readiness",r,y,len(vals),len(roster),sum(vals)/len(vals),flush=True)
    missing={r:[y for y in years if not any(x["region"]==r and x["year"]==y for x in rows)] for r in REGIONS}
    return rows,{r:ys for r,ys in missing.items() if ys}

def grocery_access():
    root="https://api.kolada.se/v3"
    kpi="N07530"
    areas={"2580":"2580","25":"0025","00":"0000"}
    def read(path):
        url=root+path
        rows=[]
        for _ in range(100):
            d=request(url)
            rows.extend(d["values"])
            nxt=d.get("next_page")
            if not nxt: return rows
            url=urllib.parse.urljoin(url,nxt)
            if not url.startswith(root+"/"): raise ValueError("Unexpected pagination URL")
        raise ValueError("Too many Kolada pages")
    meta=read("/kpi/"+kpi)
    if len(meta)!=1 or meta[0].get("id")!=kpi: raise ValueError("Unexpected grocery access metadata")
    title=meta[0]["title"].casefold()
    desc=meta[0]["description"].casefold()
    if not all(t in title for t in ("dagligvarubutik","2 km","andel")) or not all(t in desc for t in ("kortare än 2 kilometer","närmaste dagligvarubutik","folkbokförda","tillväxtverket","pipos")):
        raise ValueError("Grocery access definition changed")
    controls={"2580":{2017:73.67992977,2018:73.59569329,2019:74.23702298,2022:73.60921803,2023:73.54319992,2024:73.97821877,2025:73.22285814},"25":{2017:68.32118938,2018:68.33774456,2019:68.48211821,2022:68.85361694,2023:69.4204765,2024:69.67260288,2025:69.80488158},"00":{2017:78.32858764,2018:78.34654017,2019:78.87650876,2022:78.32263172,2023:78.31444713,2024:78.73803743,2025:78.08601393}}
    rows=[]; observed={}
    for region,area in areas.items():
        local={}; seen=set()
        for item in read("/data/municipality/"+area+"/kpi/"+kpi):
            if item.get("kpi")!=kpi or str(item.get("municipality"))!=area: raise ValueError("Unexpected grocery access identity")
            y=int(item["period"])
            if y<2010 or y>datetime.date.today().year: continue
            if y in seen: raise ValueError("Duplicate grocery access year")
            seen.add(y)
            totals=[v for v in item["values"] if v.get("gender")=="T"]
            if len(totals)!=1: continue
            v=totals[0]
            if v.get("isdeleted") or v.get("value") is None or v.get("status") in ("Privacy","Missing"): continue
            val=float(v["value"])
            if not math.isfinite(val) or not 0<=val<=100: raise ValueError("Invalid grocery access value")
            local[y]=val
            observed[region,y]=val
            rows.append({"region":region,"year":y,"value":val,"source":"Kolada N07530 (Tillväxtverket/Pipos)","ckm":None})
        if any(y not in local for y in controls[region]): raise ValueError(f"Missing verified grocery access baseline {region}")
        diffs={y:round(local[y]-v,8) for y,v in controls[region].items() if abs(local[y]-v)>0.00001}
        print("Grocery access revised controls",region,diffs,flush=True)
        print("Grocery access series",region,local,flush=True)
    years=range(min(y for r,y in observed),max(y for r,y in observed)+1)
    missing={r:[y for y in years if (r,y) not in observed] for r in areas}
    return rows,{r:ys for r,ys in missing.items() if ys}

def waste_indicator():
    import statistics, re
    ROOT="https://api.kolada.se/v3"
    KPI="U07801"
    def read(path):
        url=ROOT+path
        rows=[]
        for _ in range(100):
            d=request(url)
            rows.extend(d["values"])
            nxt=d.get("next_page")
            if not nxt: return rows
            url=urllib.parse.urljoin(url,nxt)
            if not url.startswith(ROOT+"/"): raise ValueError("Unexpected pagination URL")
        raise ValueError("Too many pages")
    meta=read("/kpi/"+KPI)
    if len(meta)!=1 or meta[0].get("id")!=KPI: raise ValueError("Wrong metadata")
    print("METADATA",json.dumps(meta[0],ensure_ascii=False),flush=True)
    desc=(meta[0]["title"]+" "+meta[0]["description"]).casefold()
    if not all(t in desc for t in ("avfall","justerat","producentansvar","avfall sverige")): raise ValueError("Definition mismatch")
    municipalities={str(x["id"]):x for x in read("/municipality") if str(x.get("type","")).upper()=="K" and re.fullmatch(r"[0-9]{4}",str(x["id"]))}
    if len(municipalities)!=290: raise ValueError(f"Unexpected municipality universe: {len(municipalities)}")
    county={a for a in municipalities if a.startswith("25")}
    if len(county)!=14 or "2580" not in county: raise ValueError("County identity mismatch")
    local=dict(zip(range(2014,2025),[564,577,540,511,508,499,525,492,462,434,462]))
    national=dict(zip(range(2014,2024),[520.264,527.267,517.619,514.885,498.924,502.942,516.866,495.55,466.211,450.277]))
    rows=[]; checks=[]
    for year in range(2011,datetime.date.today().year+1):
        vals={}
        for item in read(f"/data/kpi/{KPI}/year/{year}"):
            if item.get("kpi")!=KPI or int(item["period"])!=year: raise ValueError("Wrong identity")
            a=str(item["municipality"])
            if a not in municipalities: continue
            totals=[v for v in item["values"] if v.get("gender")=="T"]
            if len(totals)>1: raise ValueError("Duplicate total")
            if not totals: continue
            v=totals[0]
            if v.get("isdeleted") or v.get("value") is None or v.get("status") in ("Privacy","Missing"): continue
            n=float(v["value"])
            if not math.isfinite(n) or n<0 or a in vals: raise ValueError("Invalid or duplicate observation")
            vals[a]=n
        cv=[v for a,v in vals.items() if a in county]
        lv=vals.get("2580")
        nm=statistics.mean(vals.values()) if vals else None
        cm=statistics.mean(cv) if cv else None
        if year<=2025 and (lv is None or cm is None or nm is None): raise ValueError("Missing verified waste baseline")
        for region,value,count,total in (("2580",lv,1,1),("25",cm,len(cv),14),("00",nm,len(vals),290)):
            if value is None: continue
            rows.append({"region":region,"year":year,"value":value,"source":"Kolada U07801 (Avfall Sverige)","ckm":None,"method":"unweighted_municipality_mean" if region!="2580" else "published","reporting_count":count,"municipality_count":total,"quality_flag":"low_coverage" if count/total<0.8 else None})
        print("YEAR",year,"LULEA",lv,"COUNTY_MEAN",cm,"COUNTY_N",len(cv),"NATIONAL_MEAN",nm,"NATIONAL_N",len(vals),"COUNTY_MISSING",sorted(county-vals.keys()),flush=True)
        for name,value,control,tolerance in [("LULEA",lv,local.get(year),0.500001),("NATIONAL",nm,national.get(year),0.000501)]:
            if control is None: continue
            ok=value is not None and abs(value-control)<tolerance
            checks.append(ok)
            print("CONTROL",name,year,value,control,"MATCH" if ok else "DIFFERENCE",flush=True)
    print("SUMMARY",sum(checks),"of",len(checks),"controls match; revisions logged",flush=True)
    return rows,{}

def transit_access():
    import itertools
    url="https://statistikdatabasen.scb.se/api/v2/tables/TAB4948"
    meta=request(url+"/metadata?lang=sv")
    dims=meta["dimension"]
    years=[y for y in category_codes(dims["Tid"]) if y.isdigit() and int(y)>=2014]
    sel={"Region":["2580","25","00"],"AvstandKoll":["400","500","1000","2000"],"InomUtanforTatort":["100","200","300"],"Kon":["SAM","2","1"],"ContentsCode":["00000250","00000251"],"Tid":years}
    if set(meta["id"])!=set(sel) or not set(map(str,range(2014,2025)))<=set(years): raise ValueError("Unexpected transit dimensions or historical years")
    expected={"Region":{"2580":"Luleå","25":"Norrbottens län","00":"Riket"},"AvstandKoll":{"400":"inom 400 meter från hållplats","500":"inom 500 meter från hållplats","1000":"inom 1 000 meter från hållplats","2000":"inom 2 000 meter från hållplats"},"InomUtanforTatort":{"100":"inom tätort","200":"utanför tätort","300":"totalt"},"Kon":{"SAM":"samtliga","2":"kvinnor","1":"män"},"ContentsCode":{"00000250":"antal","00000251":"andel"}}
    for k,m in expected.items():
        if any(dims[k]["category"]["label"].get(code)!=label for code,label in m.items()): raise ValueError("Changed transit metadata: "+k)
    notes=" ".join(meta.get("note",[])+dims["AvstandKoll"].get("note",[])).casefold()
    if not all(t in notes for t in ("2024","ckm","fågelavstånd","minst en avgång i timmen")): raise ValueError("Transit methodology changed")
    params={"lang":"sv","outputFormat":"json-stat2"}
    params.update({f"valueCodes[{k}]":",".join(v) for k,v in sel.items()})
    d=request(url+"/data?"+urllib.parse.urlencode(params))
    if set(d["id"])!=set(sel): raise ValueError("Unexpected transit result dimensions")
    for k in d["id"]:
        if set(category_codes(d["dimension"][k]))!=set(sel[k]): raise ValueError("Unexpected transit categories "+k)
    keys=list(itertools.product(*(category_codes(d["dimension"][k]) for k in d["id"])))
    if len(keys)!=math.prod(d["size"]) or len(set(keys))!=len(keys): raise ValueError("Invalid transit grid")
    values=d["value"]
    if isinstance(values,list) and len(values)!=len(keys): raise ValueError("Wrong transit value length")
    rows=[]; missing=[]; main={}
    for i,key in enumerate(keys):
        x=dict(zip(d["id"],key)); y=int(x["Tid"]); r=x["Region"]
        measure="share" if x["ContentsCode"]=="00000251" else "count"
        v=values[i] if isinstance(values,list) else values.get(str(i))
        primary=x["AvstandKoll"]=="500" and x["InomUtanforTatort"]=="300" and x["Kon"]=="SAM" and measure=="share"
        if v is None:
            missing.append(x)
            if primary and y<=2024: raise ValueError("Missing historical transit indicator")
            continue
        if not isinstance(v,(int,float)) or not math.isfinite(v) or v<0 or (measure=="share" and v>100) or (measure=="count" and v!=int(v)): raise ValueError("Invalid transit value")
        rows.append({"region":r,"year":y,"value":v,"measure":measure,"distance":x["AvstandKoll"],"urban":x["InomUtanforTatort"],"sex":x["Kon"],"source":"SCB TAB4948 (PxWeb API v2)","ckm":y>=2024})
        if primary: main[r,y]=v
    controls={"2580":[85.1,85.7,86.4,86.5,87.9,88,87.8,87.6,87.7,87.3,87.4],"25":[60.8,61.2,65.3,65.4,70.5,71.3,70.7,71.2,71.8,72.9,73.1],"00":[78.7,79.4,79.4,79.6,81.1,81.4,81.1,80.9,80.8,81,80.9]}
    for r,series in controls.items():
        for y,c in enumerate(series,2014):
            if (r,y) not in main: raise ValueError("Missing historical transit control")
            if abs(main[r,y]-c)>0.050001: print("Transit revised control",r,y,main[r,y],c,flush=True)
    print("Transit observations",len(rows),"missing",len(missing),"primary",main,flush=True)
    return rows,{"cells":missing} if missing else {}

def driving_distance():
    import statistics
    root="https://api.kolada.se/v3"
    def read(path):
        url=root+path; rows=[]
        for _ in range(100):
            d=request(url); rows.extend(d["values"])
            nxt=d.get("next_page")
            if not nxt: return rows
            url=urllib.parse.urljoin(url,nxt)
            if not url.startswith(root+"/"): raise ValueError("Unexpected pagination")
        raise ValueError("Too many pages")
    areas={str(a["id"]) for a in read("/municipality") if a.get("type")=="K"}
    county={a for a in areas if a.startswith("25")}
    if len(areas)!=290 or len(county)!=14: raise ValueError("Unexpected municipality roster")
    oldyears=[1999,2000,2005]+list(range(2008,2025))
    controls={"2580":[682,689,697,692,676,659,609,621,630,623,641],"25":[813,821,826,823,817,793,726,736,743,747,757],"00":[655,663,673,673,670,651,605,611,617,616,625]}
    rows=[]; missing={}; checked=0; matches=0
    for k,years,model in [("U07917",oldyears,"old"),("N07934",range(2025,datetime.date.today().year+1),"new")]:
        meta=read("/kpi/"+k)
        if len(meta)!=1 or meta[0].get("id")!=k: raise ValueError("KPI identity")
        desc=(meta[0]["title"]+" "+meta[0]["description"]).casefold()
        if not all(t in desc for t in ("körsträcka","personbil","mil/inv","registrerade","juridiska")): raise ValueError("KPI definition changed")
        if model=="new" and not all(t in desc for t in ("u07917","ny modell")): raise ValueError("Method description changed")
        def extract(items,y):
            vals={}
            for item in items:
                if item.get("kpi")!=k or int(item["period"])!=y: raise ValueError("Wrong observation identity")
                a=str(item["municipality"])
                if a not in areas and a!="0000": continue
                totals=[v for v in item["values"] if v.get("gender")=="T"]
                if len(totals)>1: raise ValueError("Duplicate total")
                if not totals: continue
                v=totals[0]
                if v.get("isdeleted") or v.get("value") is None or v.get("status") in ("Privacy","Missing"): continue
                n=float(v["value"])
                if not math.isfinite(n) or n<0 or a in vals: raise ValueError("Invalid driving value")
                vals[a]=n
            return vals
        for y in years:
            vals=extract(read(f"/data/kpi/{k}/year/{y}"),y)
            national=extract([item for item in read("/data/municipality/0000/kpi/"+k) if int(item["period"])==y],y)
            cv=[v for a,v in vals.items() if a in county]
            lv=vals.get("2580"); nv=national.get("0000"); cm=statistics.mean(cv) if len(cv)==14 else None
            if y<=2025 and (lv is None or nv is None or cm is None): raise ValueError(f"Missing audited driving baseline {k} {y}")
            if not vals and nv is None: continue
            for r,v in (("2580",lv),("25",cm),("00",nv)):
                if v is None:
                    missing.setdefault(r,[]).append(y); continue
                rows.append({"region":r,"year":y,"value":v,"source":"Kolada "+k+(" (Trafikanalys)" if model=="old" else " (Länsstyrelserna)"),"method":"unweighted_municipality_mean" if r=="25" else "published","model":model,"ckm":None})
                if model=="old" and 2014<=y<=2024:
                    checked+=1
                    ok=abs(v-controls[r][y-2014])<=0.500001
                    matches+=int(ok)
                    if not ok: print("Driving revised control",r,y,v,flush=True)
            print("DRIVING",k,y,lv,cm,nv,"county coverage",len(cv),flush=True)
    print("DRIVING SUMMARY",matches,"of",checked,"controls match",len(rows),"observations",flush=True)
    return rows,missing

def cycleways(population):
    root="https://api.kolada.se/v3"
    def read(path):
        url=root+path; rows=[]
        for _ in range(100):
            d=request(url); rows.extend(d["values"])
            nxt=d.get("next_page")
            if not nxt: return rows
            url=urllib.parse.urljoin(url,nxt)
            if not url.startswith(root+"/"): raise ValueError("Unexpected pagination")
        raise ValueError("Too many pages")
    areas={str(a["id"]) for a in read("/municipality") if a.get("type")=="K"}
    county={a for a in areas if a.startswith("25")}
    if len(areas)!=290 or len(county)!=14: raise ValueError("Unexpected municipality roster")
    pop={r["year"]:r for r in population if r["region"]=="25"}
    specs=[("N07806","total","ratio","total",2017),("N07803","municipal","ratio","kommunal",2017),("N07817","state","ratio","statlig",2020),("N07818","private","ratio","enskild",2020),("N07822","total","km","total",2020),("N07812","municipal","km","kommunal",2017),("N07819","state","km","statlig",2020),("N07820","private","km","enskild",2020)]
    rows=[]; missing=[]; lengths={}
    for k,owner,measure,label,start in specs:
        meta=read("/kpi/"+k)
        if len(meta)!=1 or meta[0].get("id")!=k: raise ValueError("KPI identity")
        title=meta[0]["title"].casefold()
        if not title.startswith("cykelväg i kommunen, "+label+", ") or not title.endswith("meter/inv" if measure=="ratio" else "meter"): raise ValueError("KPI definition changed "+k)
        def extract(items):
            vals={}
            for item in items:
                if item["kpi"]!=k: raise ValueError("Wrong KPI")
                a=str(item["municipality"]); y=int(item["period"])
                totals=[v for v in item["values"] if v.get("gender")=="T"]
                if len(totals)>1: raise ValueError("Duplicate total")
                if not totals: continue
                v=totals[0]
                if v.get("isdeleted") or v.get("value") is None or v.get("status") in ("Privacy","Missing"): continue
                n=float(v["value"])
                if not math.isfinite(n) or n<0 or (a,y) in vals: raise ValueError("Invalid cycleway value")
                vals[a,y]=n
            return vals
        local=extract(read("/data/municipality/2580/kpi/"+k))
        national=extract(read("/data/municipality/0000/kpi/"+k))
        for y in range(start,2026):
            vals=extract(read(f"/data/kpi/{k}/year/{y}"))
            if any(t!=y for a,t in vals): raise ValueError("Wrong year")
            lv=local.get(("2580",y)); nv=national.get(("0000",y))
            if lv is None or nv is None or vals.get(("2580",y))!=lv: raise ValueError("Missing or inconsistent verified cycleway baseline")
            cv=[v for (a,t),v in vals.items() if a in county]
            if measure=="km" and len(cv)==14: lengths[owner,y]=sum(cv)
            for r,v in (("2580",lv),("00",nv)):
                rows.append({"region":r,"year":y,"owner":owner,"measure":measure,"value":v/1000 if measure=="km" else v,"source":"Kolada "+k+" (NVDB/SCB)","method":"published","ckm":None})
            if len(cv)==14:
                if measure=="km": rows.append({"region":"25","year":y,"owner":owner,"measure":measure,"value":sum(cv)/1000,"source":"Kolada "+k+" (NVDB/SCB)","method":"sum_14_municipalities","ckm":None})
            else: missing.append({"region":"25","year":y,"owner":owner,"measure":measure,"reporting_count":len(cv)})
            print("CYCLE",k,y,lv,nv,"county coverage",len(cv),flush=True)
    for k,owner,measure,label,start in specs:
        if measure!="ratio": continue
        for y in range(start,2026):
            p=pop.get(y); v=lengths.get((owner,y))
            if p is None or p["value"]<=0 or v is None:
                missing.append({"region":"25","year":y,"owner":owner,"measure":"ratio","reason":"Complete absolute length or population unavailable"})
                continue
            rows.append({"region":"25","year":y,"owner":owner,"measure":"ratio","value":v/p["value"],"source":"Kolada NVDB length / SCB population 31 Dec","method":"weighted_county_ratio","ckm":p.get("ckm"),"population":p["value"]})
    lookup={(r["region"],r["year"],r["owner"],r["measure"]):r["value"] for r in rows}
    for y in (2024,2025):
        if abs(lookup["2580",y,"total","ratio"]-3.0)>0.050001: print("CYCLE revised control",y,flush=True)
    for r in ("2580","25","00"):
        for y in range(2020,2026):
            keys=[(r,y,o,"km") for o in ("total","municipal","state","private")]
            if all(k in lookup for k in keys):
                diff=sum(lookup[k] for k in keys[1:])-lookup[keys[0]]
                print("CYCLE PARTS",r,y,"difference km",diff,flush=True)
    if len(lookup)!=len(rows): raise ValueError("Duplicate cycleway observation")
    print("CYCLE SUMMARY",len(rows),"observations",len(missing),"missing selections",flush=True)
    return rows,{"cells":missing} if missing else {}

def main():
    current=datetime.date.today().year-1
    specs={"6.7":[("BO/BO0101/BO0101A/LghReHustypAr","Färdigställda lägenheter i nybyggda hus",2010,current)],"8.4":[("BE0101C/BefArealTathetKon","Folkmängd",2010,current)],"8.5":[("BE0101G/BefforandrKvRLK","Utflyttningar",2010,2024),("BE0101G/BefforandrKvRLKCKM","Utflyttningar",2025,current)],"8.7":[("BE0101A/FkvotHVD","Försörjningskvot totalt",2010,current)]}
    specs["6.6"]=[("TAB824","Antal",2013,current)]
    target=pathlib.Path("population-series.json")
    output=json.loads(target.read_text(encoding="utf-8")) if target.exists() else {"regions":REGIONS,"series":{}}
    output["regions"]=REGIONS
    for code, rows in output["series"].items():
        output["series"][code]=[r for r in rows if r["region"] in REGIONS and not (code=="8.5" and r["region"]=="00")]
    output["status"]={}
    output["updated"]=datetime.datetime.now(datetime.timezone.utc).isoformat()
    for code,parts in specs.items():
        try:
            rows=[]
            for path,measure,first,last in parts:
                rows+=stock_v2(first,last) if path=="TAB824" else fetch(path,measure,first,last)
            if code=="6.6":
                national_2025=next((r["value"] for r in rows if r["region"]=="00" and r["year"]==2025),None)
                if national_2025 is None: raise ValueError("Missing national 2025 stock control")
                if national_2025!=5291493: raise ValueError(f"National 2025 stock differs from SCB publication: {national_2025} (published 5291493; check possible revisions)")
                print(f"Housing stock national 2025 control: {national_2025:.0f}",flush=True)
                if not output["status"].get("8.4",{}).get("ok"): raise ValueError("Current population data unavailable")
                population={(r["region"],r["year"]):r["value"] for r in output["series"]["8.4"]}
                for row in rows:
                    p=population.get((row["region"],row["year"]))
                    if not p or p<=0: raise ValueError("Missing population denominator")
                    row["housing_count"]=row["value"]
                    row["population"]=p
                    row["value"]=1000*row["housing_count"]/p
                    row["method"]="housing_per_1000"
                    row["ckm"]=row["year"]>=2025
            if code=="8.7":
                for row in rows: row["value"]/=100
                official={(r["region"],r["year"]):r["value"] for r in rows}
                for path,first,last in [("BE0101A/BefolkManad",2010,2024),("BE0101A/FolkmangdDecCKM",2025,current)]:
                    try:
                        derived=age_ratios(path,first,last)
                        diffs=[abs(r["value"]-official[(r["region"],r["year"])]) for r in derived if (r["region"],r["year"]) in official]
                        print(f"{path}: ratio comparison max difference {max(diffs) if diffs else None}",flush=True)
                        if not diffs or max(diffs)>0.002: raise ValueError("Ratio check failed")
                        rows.extend(r for r in derived if r["region"]=="25")
                    except Exception as exc:
                        raise ValueError(f"County ratio {path}: {exc}") from exc
                existing={(r["region"],r["year"]) for r in rows}
                if any(("25",y) not in existing for y in range(2010,current+1)): raise ValueError("Incomplete county ratio")
            if not rows or any(r["year"]<2010 for r in rows): raise ValueError(code)
            start=min(part[2] for part in parts)
            expected={("2580",y) for y in range(start,current+1)}
            actual={(r["region"],r["year"]) for r in rows}
            if expected-actual: raise ValueError(f"{code}: missing region-years {sorted(expected-actual)}")
            if len(actual)!=len(rows): raise ValueError(f"{code}: duplicate region-years")
            print(f"{code}: {len(rows)} annual observations", flush=True)
            output["series"][code]=rows
            missing={r:[y for y in range(start,current+1) if (r,y) not in actual] for r in REGIONS if not (code=="8.5" and r=="00")}
            output["status"][code]={"ok":True,"updated":output["updated"],"missing":{r:ys for r,ys in missing.items() if ys}}
            print(f"{code}: reference gaps {output['status'][code]['missing']}",flush=True)
        except Exception as exc:
            output["status"][code]={"ok":False,"error":str(exc),"retained":code in output["series"]}
            print(f"::warning::{code}: {exc}",flush=True)
    try:
        rows=life_expectancy(current)
        output["series"]["1.3"]=rows
        output["status"]["1.3"]={"ok":True,"updated":output["updated"],"missing":{}}
        print(f"1.3: {len(rows)} five-year observations",flush=True)
    except Exception as exc:
        output["status"]["1.3"]={"ok":False,"error":str(exc),"retained":"1.3" in output["series"]}
        print(f"::warning::1.3: {exc}",flush=True)
    try:
        rows=low_economic_standard()
        output["series"]["1.5"]=rows
        output["status"]["1.5"]={"ok":True,"updated":output["updated"],"missing":{}}
        print(f"1.5: {len(rows)} annual observations",flush=True)
    except Exception as exc:
        output["status"]["1.5"]={"ok":False,"error":str(exc),"retained":"1.5" in output["series"]}
        print(f"::warning::1.5: {exc}",flush=True)
    try:
        rows=election_turnout()
        output["series"]["2.1"]=rows
        output["status"]["2.1"]={"ok":True,"updated":output["updated"],"missing":{"25":[r["year"] for r in rows if r["region"]=="2580"]} if not any(r["region"]=="25" for r in rows) else {}}
        print(f"2.1: {len(rows)} election-year observations",flush=True)
    except Exception as exc:
        output["status"]["2.1"]={"ok":False,"error":str(exc),"retained":"2.1" in output["series"]}
        print(f"::warning::2.1: {exc}",flush=True)
    try:
        rows=chairwomen()
        output["series"]["2.6"]=rows
        years=list(range(2010,2023,4))
        actual={(r["region"],r["year"]) for r in rows}
        missing={r:[y for y in years if (r,y) not in actual] for r in REGIONS}
        output["status"]["2.6"]={"ok":True,"updated":output["updated"],"missing":{r:ys for r,ys in missing.items() if ys}}
        print(f"2.6: {len(rows)} election-year observations",flush=True)
    except Exception as exc:
        output["status"]["2.6"]={"ok":False,"error":str(exc),"retained":"2.6" in output["series"]}
        print(f"::warning::2.6: {exc}",flush=True)
    try:
        rows,missing=protected_nature()
        output["series"]["4.3"]=rows
        output["status"]["4.3"]={"ok":True,"updated":output["updated"],"missing":missing}
        print(f"4.3: {len(rows)} annual observations",flush=True)
    except Exception as exc:
        output["status"]["4.3"]={"ok":False,"error":str(exc),"retained":"4.3" in output["series"]}
        print(f"::warning::4.3: {exc}",flush=True)
    try:
        rows,missing=nature_distance()
        output["series"]["4.7"]=rows
        output["status"]["4.7"]={"ok":True,"updated":output["updated"],"missing":missing.get("mean",{}),"missing_by_measure":missing}
        print(f"4.7: {len(rows)} observations across six measures",flush=True)
    except Exception as exc:
        output["status"]["4.7"]={"ok":False,"error":str(exc),"retained":"4.7" in output["series"]}
        print(f"::warning::4.7: {exc}",flush=True)
    # Published municipal indicator snapshot, not an automatically refreshed SCB series.
    output["series"]["5.2"]=[{"region":"2580","year":y,"value":v,"source":"Luleå kommuns målwebb","source_url":"https://mal2040.lulea.se/klimat/energianvandning-i-bostader/table/","method":"reported_urban_small_houses","ckm":None} for y,v in [(2019,273),(2020,251),(2021,281),(2022,234)]]
    output["status"]["5.2"]={"ok":True,"updated":"2026-12-04","mode":"manual_snapshot","missing":{}}
    print("5.2: 4 published municipal snapshot observations; no automatic source refresh",flush=True)
    try:
        if not output["status"].get("8.4",{}).get("ok"): raise ValueError("Current population retrieval failed")
        rows,missing=energy_per_capita(output["series"]["8.4"])
        output["series"]["5.3"]=rows
        output["status"]["5.3"]={"ok":True,"updated":output["updated"],"missing":missing.get("total",{}),"missing_by_measure":missing}
        print(f"5.3: {len(rows)} observations across two measures",flush=True)
    except Exception as exc:
        output["status"]["5.3"]={"ok":False,"error":str(exc),"retained":"5.3" in output["series"]}
        print(f"::warning::5.3: {exc}",flush=True)
    try:
        rows,missing=fossil_independent_cars()
        output["series"]["5.5"]=rows
        output["status"]["5.5"]={"ok":True,"updated":output["updated"],"missing":missing}
        print(f"5.5: {len(rows)} annual observations",flush=True)
    except Exception as exc:
        output["status"]["5.5"]={"ok":False,"error":str(exc),"retained":"5.5" in output["series"]}
        print(f"::warning::5.5: {exc}",flush=True)
    try:
        if not output["status"].get("8.4",{}).get("ok"): raise ValueError("Current population retrieval failed")
        rows,missing=solar_capacity(output["series"]["8.4"])
        output["series"]["5.6"]=rows
        output["status"]["5.6"]={"ok":True,"updated":output["updated"],"missing":missing.get("mw",{}),"missing_by_measure":missing}
        print(f"5.6: {len(rows)} observations across nine measures",flush=True)
    except Exception as exc:
        output["status"]["5.6"]={"ok":False,"error":str(exc),"retained":"5.6" in output["series"]}
        print(f"::warning::5.6: {exc}",flush=True)
    try:
        rows,missing=transport_emissions()
        output["series"]["5.7"]=rows
        output["status"]["5.7"]={"ok":True,"updated":output["updated"],"missing":missing}
        print(f"5.7: {len(rows)} annual observations; missing {missing}",flush=True)
    except Exception as exc:
        output["status"]["5.7"]={"ok":False,"error":str(exc),"retained":"5.7" in output["series"]}
        print(f"::warning::5.7: {exc}",flush=True)
    # Municipal official indicator table, published 2026-07-08. Nobil historical register coverage is not stable.
    output["series"]["5.8"]=[{"region":"2580","year":y,"value":v,"source":"Energimyndigheten via Luleå kommuns målwebb","source_url":"https://mal2040.lulea.se/klimat/laddplatser-for-elbilar/table/","method":"manual_snapshot","ckm":None} for y,v in [(2023,87),(2024,95),(2025,388)]]
    output["status"]["5.8"]={"ok":True,"updated":"2026-12-07","mode":"manual_snapshot","missing":{"25":[2023,2024,2025],"00":[2023,2024,2025]}}
    print("5.8: 3 verified municipal snapshot observations; no automatic source refresh",flush=True)
    # Use the municipality's recalculated problem index, not a mixture of old and new models.
    output["series"]["6.1"]=[{"region":"2580","year":y,"value":v,"source":"Luleå kommun och Polisen, generellt problemindex","source_url":"https://www.lulea.se/kommun--politik/fakta-och-statistik/enkater-och-undersokningar/trygghetsmatningar.html" if y<2025 else "https://www.lulea.se/download/18.30d19a8a19c4bf113482c79/1771256204592/Trygghetsunders%25C3%25B6kning%2520-%2520Lule%25C3%25A5%2520Kommun%2520-%25202025%2520v2.pdf","method":"manual_snapshot","ckm":None} for y,v in [(2012,1.52),(2016,1.43),(2019,1.40),(2023,1.38),(2025,1.05)]]
    output["status"]["6.1"]={"ok":True,"updated":"2026-12-07","mode":"manual_snapshot","missing":{"25":[2012,2016,2019,2023,2025],"00":[2012,2016,2019,2023,2025]}}
    print("6.1: 5 published municipal problem index observations; manual snapshot",flush=True)
    try:
        rows,missing=fear_going_out()
        output["series"]["6.2"]=rows
        output["status"]["6.2"]={"ok":True,"updated":output["updated"],"missing":missing}
        print(f"6.2: {len(rows)} observations; missing {missing}",flush=True)
    except Exception as exc:
        output["status"]["6.2"]={"ok":False,"error":str(exc),"retained":"6.2" in output["series"]}
        print(f"::warning::6.2: {exc}",flush=True)
    try:
        rows,missing=violent_crime()
        output["series"]["6.3"]=rows
        output["status"]["6.3"]={"ok":True,"updated":output["updated"],"missing":missing}
        print(f"6.3: {len(rows)} observations; missing {missing}",flush=True)
    except Exception as exc:
        output["status"]["6.3"]={"ok":False,"error":str(exc),"retained":"6.3" in output["series"]}
        print(f"::warning::6.3: {exc}",flush=True)
    try:
        rows,missing=citizen_recommendation()
        output["series"]["6.4"]=rows
        output["status"]["6.4"]={"ok":True,"updated":output["updated"],"missing":missing}
        print(f"6.4: {len(rows)} observations; missing {missing}",flush=True)
    except Exception as exc:
        output["status"]["6.4"]={"ok":False,"error":str(exc),"retained":"6.4" in output["series"]}
        print(f"::warning::6.4: {exc}",flush=True)
    try:
        rows,missing=plan_readiness()
        output["series"]["6.8"]=rows
        output["status"]["6.8"]={"ok":True,"updated":output["updated"],"missing":missing}
        print(f"6.8: {len(rows)} observations; missing {missing}",flush=True)
    except Exception as exc:
        output["status"]["6.8"]={"ok":False,"error":str(exc),"retained":"6.8" in output["series"]}
        print(f"::warning::6.8: {exc}",flush=True)
    try:
        rows,missing=grocery_access()
        output["series"]["6.9"]=rows
        output["status"]["6.9"]={"ok":True,"updated":output["updated"],"missing":missing}
        print(f"6.9: {len(rows)} observations; missing {missing}",flush=True)
    except Exception as exc:
        output["status"]["6.9"]={"ok":False,"error":str(exc),"retained":"6.9" in output["series"]}
        print(f"::warning::6.9: {exc}",flush=True)
    try:
        rows,missing=waste_indicator()
        output["series"]["7.3"]=rows
        output["status"]["7.3"]={"ok":True,"updated":output["updated"],"missing":missing}
        print(f"7.3: {len(rows)} observations",flush=True)
    except Exception as exc:
        output["status"]["7.3"]={"ok":False,"error":str(exc),"retained":"7.3" in output["series"]}
        print(f"::warning::7.3: {exc}",flush=True)
    try:
        rows,missing=transit_access()
        output["series"]["7.6"]=rows
        output["status"]["7.6"]={"ok":True,"updated":output["updated"],"missing":missing}
        print(f"7.6: {len(rows)} observations",flush=True)
    except Exception as exc:
        output["status"]["7.6"]={"ok":False,"error":str(exc),"retained":"7.6" in output["series"]}
        print(f"::warning::7.6: {exc}",flush=True)
    try:
        rows,missing=driving_distance()
        output["series"]["7.7"]=rows
        output["status"]["7.7"]={"ok":True,"updated":output["updated"],"missing":missing}
        print(f"7.7: {len(rows)} observations",flush=True)
    except Exception as exc:
        output["status"]["7.7"]={"ok":False,"error":str(exc),"retained":"7.7" in output["series"]}
        print(f"::warning::7.7: {exc}",flush=True)
    try:
        if not output["status"].get("8.4",{}).get("ok"): raise ValueError("Population update failed")
        rows,missing=cycleways(output["series"]["8.4"])
        output["series"]["7.8"]=rows
        output["status"]["7.8"]={"ok":True,"updated":output["updated"],"missing":missing}
        print(f"7.8: {len(rows)} observations",flush=True)
    except Exception as exc:
        output["status"]["7.8"]={"ok":False,"error":str(exc),"retained":"7.8" in output["series"]}
        print(f"::warning::7.8: {exc}",flush=True)
    try:
        rows,missing=organic_farmland()
        output["series"]["7.9"]=rows
        output["status"]["7.9"]={"ok":True,"updated":output["updated"],"missing":missing}
        print(f"7.9: {len(rows)} observations",flush=True)
    except Exception as exc:
        output["status"]["7.9"]={"ok":False,"error":str(exc),"retained":"7.9" in output["series"]}
        print(f"::warning::7.9: {exc}",flush=True)
    try:
        rows,details=business_service()
        output["series"]["8.2"]=rows
        output["status"]["8.2"]={"ok":True,"updated":output["updated"],**details}
    except Exception as exc:
        output["status"]["8.2"]={"ok":False,"error":str(exc),"retained":"8.2" in output["series"],"overlap":output["status"].get("8.2",{}).get("overlap",[])}
        print(f"::warning::8.2: {exc}",flush=True)
    try:
        rows,details=enterprises()
        output["series"]["8.3"]=rows
        output["status"]["8.3"]={"ok":True,"updated":output["updated"],**details}
    except Exception as exc:
        output["status"]["8.3"]={"ok":False,"error":str(exc),"retained":"8.3" in output["series"]}
        print(f"::warning::8.3: {exc}",flush=True)
    for code in ("1.1","1.9","2.3","3.4","3.6"):
        try:
            rows,details=public_health(code)
            if code=="3.6":
                try:
                    extra,info=public_health("overweight")
                    rows.extend(extra)
                    details["overweight"]=info
                except Exception as exc:
                    rows.extend(r for r in output["series"].get(code,[]) if r.get("measure")=="overweight")
                    details["overweight"]={"ok":False,"error":str(exc)}
                    print(f"::warning::overweight: {exc}",flush=True)
            output["series"][code]=rows
            output["status"][code]={"ok":True,"updated":output["updated"],**details}
        except Exception as exc:
            output["status"][code]={"ok":False,"error":str(exc),"retained":code in output["series"]}
            print(f"::warning::{code}: {exc}",flush=True)
    for code in ("2.4","2.5","3.5","3.8"):
        try:
            rows,details=citizen_indicators(code,TABLES,metadata_v2,data_v2)
            output["series"][code]=rows
            output["status"][code]={"ok":True,"updated":output["updated"],**details}
        except Exception as exc:
            previous=output["status"].get(code,{})
            output["status"][code]={**previous,"ok":False,"error":str(exc),"retained":code in output["series"]}
            print(f"::warning::{code}: {exc}",flush=True)
    for code in ("9.1","9.2","9.9"):
        try:
            rows,details=labour_indicator(code,TABLES,metadata_v2,data_v2)
            output["series"][code]=rows
            output["status"][code]={"ok":True,"updated":output["updated"],**details}
        except Exception as exc:
            output["status"][code]={**output["status"].get(code,{}),"ok":False,"error":str(exc),"retained":code in output["series"]}
            print(f"::warning::{code}: {exc}",flush=True)
    if not output["series"]: raise RuntimeError("No usable series")
    pathlib.Path("population-series.json").write_text(json.dumps(output,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
if __name__=="__main__": main()
