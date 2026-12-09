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
from update_population import request as scb_request, category_codes, ROOT
municipalities={m["id"] for m in read("/municipality") if m.get("type")=="K"}
county={r for r in municipalities if r.startswith("25")}
if len(municipalities)!=290 or len(county)!=14: raise ValueError("Unexpected geography")
regions=sorted(municipalities|{"25","00"})
annual={}
for k in ("N01003","N00999"):
    meta=list(read("/kpi/"+k))
    print("META",json.dumps(meta,ensure_ascii=False),flush=True)
    a={}
    for y in range(2010,2026):
        page=records("/data/kpi/"+k+"/year/"+str(y),k)
        if any(t!=y for r,t in page): raise ValueError("Unexpected year")
        a.update({(r,t):v for (r,t),v in page.items() if r in municipalities or r=="0000"})
    annual[k]=a
    print("ANNUAL COVERAGE",k,[(y,sum((r,y) in a for r in municipalities)) for y in range(2010,2026)],flush=True)
# Query verified SCB total population table with all requested geographies, batched by year.
def population(tid,kind,years):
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
            print("SCB BATCH",tid,y,offset,len(batch),"query_length",len(query),flush=True)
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
        print("SCB YEAR",tid,y,len(parts),sum((r,y) in out for r in regions),flush=True)
    return out
pop=population("TAB628","total",range(2009,2025))
# TAB638 is the historical population stock by age, sex and civil status, through 2024.
age=population("TAB638","16-64",range(2009,2025))
if len(age)!=len(regions)*16: raise ValueError(f"Incomplete age denominator: {len(age)}")
if not pop or not age: print("DENOMINATOR GAP",bool(pop),bool(age),flush=True)
counts,rates=annual["N01003"],annual["N00999"]
# Direct annual county candidates, if the source publishes one; never use partial sums as totals.
for k in ("N01003","N00999"):
    for r in ("25","2500"):
        try:
            a=records("/data/municipality/"+r+"/kpi/"+k,k)
        except urllib.error.HTTPError as e:
            if e.code!=404: raise
            print("COUNTY ENDPOINT UNAVAILABLE",r,k,flush=True)
            continue
        print("COUNTY CANDIDATE",r,k,sorted(a.items()),flush=True)
missing=[r for r in sorted(municipalities) if (r,2024) not in counts]
print("MISSING 2024",missing,"county",sorted(set(missing)&county),flush=True)
for y in range(2010,2026):
    vals={r:counts[r,y] for r in municipalities if (r,y) in counts}
    rel={r:rates[r,y] for r in municipalities if (r,y) in rates}
    allpop={r:1000*v/pop[r,y-1] for r,v in vals.items() if pop.get((r,y-1),0)>0}
    matched={r:1000*v/age[r,y-1]-rel[r] for r,v in vals.items() if r in rel and age.get((r,y-1),0)>0}
    county_age=sum(age[r,y-1] for r in county)
    county_count=sum(vals[r] for r in county) if county<=vals.keys() else None
    direct_age=age["25",y-1]
    print("AGE AGGREGATE",y,"county_direct",direct_age,"county_sum",county_age,"county_rate",1000*county_count/direct_age if county_count is not None else None,"national_difference",1000*counts["0000",y]/age["00",y-1]-rates["0000",y],flush=True)
    print("AGE DEVIATIONS",y,sorted(matched.items(),key=lambda x:abs(x[1]),reverse=True)[:5],flush=True)
    def rank(a): return 1+sum(v>a["2580"] for v in a.values()) if "2580" in a else None
    def aggregate(group):
        if not all(r in vals for r in group): return None
        return sum(vals[r] for r in group)
    print("YEAR AUDIT",json.dumps(dict(year=y,lulea=vals.get("2580"),county=aggregate(county),national_published=counts.get(("0000",y)),national_sum=aggregate(municipalities),rate_lulea=rel.get("2580"),rate_national=rates.get(("0000",y)),rank_count=rank(vals),rank_rate=rank(rel),rank_total_population=rank(allpop),n_count=len(vals),n_rate=len(rel),n_total_population=len(allpop),lulea_per_1000=allpop.get("2580"),lulea_age_difference=matched.get("2580"),age_controls=len(matched),age_match_rounding=sum(abs(v)<=0.051 for v in matched.values()),max_age_difference=max(map(abs,matched.values()),default=None)),ensure_ascii=False),flush=True)
# Independent direct county quarterly table; explicitly not equivalent to revised annual totals.
url="https://statistik.tillvaxtanalys.se/PxWeb/api/v1/sv/"+urllib.parse.quote("Tillväxtanalys statistikdatabas")+"/"+urllib.parse.quote("Nystartade företag")+"/nystartade_foretag_kvartal_lan.px"
m=request(url)
q=[]
for v in m["variables"]:
    if v["code"]=="Tid": chosen=[x for x in v["values"] if re.fullmatch(r"2024Q[1-4]",x)]
    elif v["code"]=="Län": chosen=[x for x,t in zip(v["values"],v["valueTexts"]) if t.startswith("25 ")]
    elif v["code"]=="variabel": chosen=[x for x,t in zip(v["values"],v["valueTexts"]) if x=="0" and t.strip()=="Antal nystartade företag"]
    else: raise ValueError("Unexpected county dimension "+repr(v))
    if len(chosen)!=(4 if v["code"]=="Tid" else 1): raise ValueError("County selection incomplete "+v["code"])
    q.append({"code":v["code"],"selection":{"filter":"item","values":chosen}})
d=request(url,{"query":q,"response":{"format":"json"}})
if len(d["data"])!=4: raise ValueError("Incomplete county quarters")
print("COUNTY 2024 QUARTERS",d["data"],"sum",sum(int(x["values"][0]) for x in d["data"]),flush=True)

print("Audit only; no production changes.",flush=True)
