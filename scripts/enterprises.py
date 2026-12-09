import json, urllib.request, urllib.parse, statistics, math
import time, socket, urllib.error, http.client, ssl
def retry_json(url,operation):
    for attempt in range(1,5):
        try:
            return operation()
        except (OSError, http.client.HTTPException, ValueError) as exc:
            cause=exc
            while cause.__cause__ is not None:
                cause=cause.__cause__
            if isinstance(cause,urllib.error.HTTPError):
                transient=cause.code in (408,429,500,502,503,504)
                retry_after=cause.headers.get("Retry-After","")
            else:
                reason=cause.reason if isinstance(cause,urllib.error.URLError) else cause
                transient=isinstance(reason,(TimeoutError,ConnectionError,socket.gaierror,http.client.RemoteDisconnected,http.client.IncompleteRead)) and not isinstance(reason,ssl.SSLError)
                retry_after=""
            if not transient or attempt==4:
                raise
            delay=max(5*2**(attempt-1),int(retry_after) if retry_after.isdigit() else 0)
            delay=min(delay,120)
            print("NETWORK RETRY",urllib.parse.urlsplit(url).hostname,"attempt",attempt,"delay",delay,type(cause).__name__,flush=True)
            time.sleep(delay)
def kolada_json(url):
    with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"Lulea-statistik audit"}),timeout=90) as r:
        return json.load(r)
def request(url,body=None):
    from update_population import request as scb_request
    return retry_json(url,lambda: scb_request(url,body))

BASE="https://api.kolada.se/v3"
def read(path):
    url=BASE+path
    seen=set()
    while url:
        if not url.startswith(BASE+"/") or url in seen: raise ValueError("Invalid pagination")
        seen.add(url)
        d=retry_json(url,lambda: kolada_json(url))
        yield from d["values"]
        url=urllib.parse.urljoin(url,d["next_page"]) if d.get("next_page") else None
def records(path,kpi):
    result={}
    for x in read(path):
        if x["kpi"]!=kpi: raise ValueError("Unexpected KPI")
        key=(x["municipality"],int(x["period"]))
        for v in x["values"]:
            if v.get("gender")!="T" or v.get("isdeleted") or v.get("value") is None or v.get("status") in ("Privacy","Missing"): continue
            n=v["value"]
            if not isinstance(n,(int,float)) or not math.isfinite(n): raise ValueError("Invalid number")
            if key in result: raise ValueError("Duplicate observation "+str(key))
            result[key]=n
    return result

import re, itertools, urllib.error
from collections import defaultdict

def population(tid,kind,years,regions):
    from update_population import category_codes, ROOT
    url=ROOT+"/"+tid
    m=request(url+"/metadata?lang=sv")
    selections={}
    for k in m["id"]:
        cat=m["dimension"][k]["category"]
        labels=cat["label"]
        if k=="Region": chosen=regions
        elif k=="Tid": chosen=[x for x in labels if re.fullmatch(r"\d{4}(?:M12)?",x) and int(x[:4]) in years]
        elif k.lower() in ("kon","kön"):
            chosen=[x for x,t in labels.items() if x in ("TotSa","1+2") or t.strip().casefold() in ("totalt","båda könen","totalt, samtliga män och kvinnor")]
            if not chosen and set(labels)=={"1","2"} and max(years)<2025: chosen=list(labels)
        elif k.lower() in ("civilstand","civilstånd"):
            chosen=[x for x,t in labels.items() if t.strip().casefold() in ("totalt","samtliga","samtliga civilstånd","alla civilstånd")]
            if not chosen and len(labels)==4 and max(years)<2025: chosen=list(labels)
        elif k.lower()=="alder":
            chosen=[x for x,t in labels.items() if re.fullmatch(r"16\s*[-–−]\s*64 år",t.strip())]
            if not chosen and max(years)<2025:
                chosen=[x for x,t in labels.items() if re.fullmatch(r"\d+ år",t.strip()) and 16<=int(t.split()[0])<=64]
                if len(chosen)!=49: chosen=[]
        elif k=="ContentsCode":
            chosen=[x for x,t in labels.items() if t.strip().casefold()=="folkmängd" or t.strip().casefold()=="folkmängden"]
            if not chosen and len(labels)==1: chosen=list(labels)
        else: raise ValueError("Unexpected dimension "+k)
        if not chosen or not set(chosen)<=set(labels):
            raise ValueError(f"Unresolved SCB {tid} {k}: missing {set(chosen)-set(labels)}; labels {list(labels.items())[:150]}")
        selections[k]=chosen
    print("SCB SELECTION",tid,kind,{k:(len(v) if k=="Region" else v) for k,v in selections.items()},flush=True)
    out={}
    for y in years:
        sels=dict(selections)
        sels["Tid"]=[t for t in sels["Tid"] if int(t[:4])==y]
        if len(sels["Tid"])!=1: raise ValueError("Missing or duplicate year "+str(y))
        parts=defaultdict(list)
        for offset in range(0,len(regions),30):
            batch=regions[offset:offset+30]
            chunk={**sels,"Region":batch}
            params={"lang":"sv","outputFormat":"json-stat2"}
            params.update({f"valueCodes[{k}]":",".join(v) for k,v in chunk.items()})
            query=urllib.parse.urlencode(params)
            
            d=request(url+"/data?"+query)
            dims=d["id"]
            axes=[category_codes(d["dimension"][k]) for k in dims]
            if set(dims)!=set(chunk) or any(set(a)!=set(chunk[k]) or len(a)!=len(chunk[k]) for k,a in zip(dims,axes)): raise ValueError("Unexpected SCB data codes")
            if d["size"]!=[len(a) for a in axes]: raise ValueError("Unexpected SCB dimension sizes")
            vals=d["value"]
            if isinstance(vals,list) and len(vals)!=math.prod(d["size"]): raise ValueError("Unexpected SCB value count")
            for i,coords in enumerate(itertools.product(*axes)):
                v=vals.get(str(i)) if isinstance(vals,dict) else vals[i]
                key=dict(zip(dims,coords))
                parts[key["Region"]].append(v)
        if set(parts)!=set(regions): raise ValueError("Incomplete geographical batches")
        expected=math.prod(len(v) for k,v in sels.items() if k!="Region")
        for r,vs in parts.items():
            if len(vs)!=expected: raise ValueError("Incomplete population cells")
            if all(isinstance(v,(int,float)) and not isinstance(v,bool) and v>=0 and int(v)==v for v in vs): out[r,y]=sum(vs)
        print("ENTERPRISE SCB",tid,y,len(parts),sum((r,y) in out for r in regions),flush=True)
    return out

import datetime
PX="https://statistik.tillvaxtanalys.se/PxWeb/api/v1/sv/"+urllib.parse.quote("Tillväxtanalys statistikdatabas")+"/"+urllib.parse.quote("Nystartade företag")+"/"
def enterprises():
    municipalities={m["id"] for m in read("/municipality") if m.get("type")=="K"}
    county={r for r in municipalities if r.startswith("25")}
    if len(municipalities)!=290 or len(county)!=14: raise ValueError("Unexpected geography")
    regions=sorted(municipalities|{"25","00"})
    annual={}
    for k in ("N01003","N00999"):
        a={}
        for y in range(2010,datetime.date.today().year+1):
            page=records("/data/kpi/"+k+"/year/"+str(y),k)
            if any(t!=y for r,t in page): raise ValueError("Unexpected year")
            a.update({(r,t):v for (r,t),v in page.items() if r in municipalities or r=="0000"})
        if not a: raise ValueError("Empty annual KPI "+k)
        if any(v<0 or (k=="N01003" and v!=int(v)) for v in a.values()): raise ValueError("Invalid annual value")
        annual[k]=a
    counts,rates=annual["N01003"],annual["N00999"]
    years=sorted({y for r,y in counts})
    if not set(range(2010,2026))<=set(years): raise ValueError("Incomplete historical annual series")
    pop=population("TAB628","total",range(2009,max(years)),regions)
    age=population("TAB638","16-64",range(2009,min(2025,max(years))),["25"])
    if len(pop)!=len(regions)*(max(years)-2009): raise ValueError("Incomplete total population denominators")
    if len(age)!=min(2025,max(years))-2009: raise ValueError("Incomplete county age denominators")
    rows=[]
    def add(region,period,measure,value,source,method,**extra):
        if value is not None:
            rows.append(dict(region=region,year=int(str(period)[:4]),period=str(period),measure=measure,value=value,source=source,method=method,ckm=extra.pop("ckm",None),**extra))
    for y in years:
        vals={r:counts[r,y] for r in municipalities if (r,y) in counts}
        rel={r:rates[r,y] for r in municipalities if (r,y) in rates}
        norm={r:1000*v/pop[r,y-1] for r,v in vals.items() if pop.get((r,y-1),0)>0}
        cv=sum(vals[r] for r in county) if county<=vals.keys() else None
        for r,v,n in (("2580",vals.get("2580"),rel.get("2580")),("25",cv,None),("00",counts.get(("0000",y)),rates.get(("0000",y)))):
            method="sum_complete_county" if r=="25" else "direct"
            cov=sum(x in vals for x in county) if r=="25" else None
            add(r,y,"annual",v,"Kolada N01003",method,reporting_count=cov,municipality_count=14 if r=="25" else None)
            p=pop.get((r,y-1))
            if v is not None and p:
                add(r,y,"per1000",1000*v/p,"Kolada N01003 + SCB TAB628","calculated",denominator=p,denominator_year=y-1,ckm=y-1>=2025)
            if r=="25":
                p=age.get((r,y-1))
                if v is not None and p: add(r,y,"age_rate",1000*v/p,"Kolada N01003 + SCB TAB638","calculated",denominator=p,denominator_year=y-1)
            else: add(r,y,"age_rate",n,"Kolada N00999","direct",denominator_year=y-1)
        for name,a in (("rank_count",vals),("rank_pop",norm),("rank_age",rel)):
            if "2580" in a: add("2580",y,name,1+sum(v>a["2580"] for v in a.values()),"Kolada + SCB" if name=="rank_pop" else "Kolada","competition_rank",reporting_count=len(a),municipality_count=290)
    quarters={}
    for name in ("kom","lan","lan_bransch","lan_jurform","tot_bransch","tot_bransch_jurform"):
        url=PX+"nystartade_foretag_kvartal_"+name+".px"
        meta=request(url)
        variables=meta["variables"]
        selections={}
        for v in variables:
            k=v["code"]
            if k=="Kommun": chosen=["2580"]
            elif k=="Län": chosen=["25"]
            elif k=="variabel": chosen=["0"]
            else: chosen=v["values"]
            if not set(chosen)<=set(v["values"]): raise ValueError("Missing PX codes")
            selections[k]=chosen
        query=[{"code":k,"selection":{"filter":"item","values":v}} for k,v in selections.items()]
        result=request(url,{"query":query,"response":{"format":"json"}})
        dims=[x["code"] for x in result["columns"] if x.get("type")!="c"]
        maps={v["code"]:dict(zip(v["values"],v["valueTexts"])) for v in variables}
        if set(dims)!=set(selections): raise ValueError("Unexpected PX dimensions")
        seen=set(); grouped=defaultdict(list); legal=defaultdict(list)
        for item in result["data"]:
            key=tuple(item["key"])
            if key in seen or len(key)!=len(dims) or len(item["values"])!=1: raise ValueError("Invalid PX key")
            seen.add(key)
            codes=dict(zip(dims,key))
            if any(v not in selections[k] for k,v in codes.items()): raise ValueError("Unexpected PX selection")
            q=codes["Tid"]
            if not re.fullmatch(r"\d{4}Q[1-4]",q): raise ValueError("Invalid quarter")
            raw=item["values"][0]
            value=None if raw in ("..",".","-",None,"") else float(raw)
            if value is not None and (value<0 or value!=int(value)): raise ValueError("Invalid quarterly count")
            details={k:maps[k][v] for k,v in codes.items() if k not in ("Tid","Kommun","Län","variabel")}
            grouped[q].append(value)
            if name=="tot_bransch_jurform":
                j=next((v for k,v in details.items() if "jur" in k.casefold()),None)
                if j is None: raise ValueError("Missing legal form dimension")
                legal[q,j].append(value)
            if name in ("lan_bransch","lan_jurform","tot_bransch","tot_bransch_jurform"):
                add("25" if name.startswith("lan") else "00",q,name,value,"Tillväxtanalys "+name,"direct",category=" · ".join(details.values()),categories=details)
        if len(seen)!=math.prod(len(v) for v in selections.values()): raise ValueError("Incomplete PX cells "+name)
        if name in ("kom","lan","tot_bransch"):
            r={"kom":"2580","lan":"25","tot_bransch":"00"}[name]
            quarters[r]={q:sum(vs) if all(v is not None for v in vs) else None for q,vs in grouped.items()}
            for q,v in quarters[r].items(): add(r,q,"quarter",v,"Tillväxtanalys "+name,"sum_branches" if r=="00" else "direct")
        if name=="tot_bransch_jurform":
            for (q,j),vs in legal.items():
                if all(v is not None for v in vs): add("00",q,"national_legal",sum(vs),"Tillväxtanalys tot_bransch_jurform","sum_complete_branches",category=j)
        print("ENTERPRISE PX",name,len(seen),flush=True)
    for r,a in quarters.items():
        for q in sorted(a):
            y=int(q[:4]); n=int(q[-1]); t=y*4+n-1
            prev=[str(i//4)+"Q"+str(i%4+1) for i in range(t-3,t+1)]
            if all(a.get(p) is not None for p in prev): add(r,q,"rolling",sum(a[p] for p in prev),"Tillväxtanalys","rolling_four_complete")
    keys={(r["region"],r["period"],r["measure"],r.get("category","")) for r in rows}
    if len(keys)!=len(rows): raise ValueError("Duplicate enterprise rows")
    for measure,expected in (("annual",484),("age_rate",9.72492917),("rank_count",33),("rank_pop",131),("rank_age",188)):
        found=[r["value"] for r in rows if r["region"]=="2580" and r["period"]=="2025" and r["measure"]==measure]
        if len(found)!=1: raise ValueError("Missing control "+measure)
        print("ENTERPRISE CONTROL",measure,found[0],expected,"MATCH" if abs(found[0]-expected)<1e-8 else "REVISED",flush=True)
    print("ENTERPRISE SUMMARY",len(rows),"observations",flush=True)
    return rows,{"historical_age_end":2024,"missing_county_2024":cv is None if years[-1]==2024 else not any(r["region"]=="25" and r["period"]=="2024" and r["measure"]=="annual" for r in rows)}
