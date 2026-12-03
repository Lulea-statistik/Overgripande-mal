"""Read-only comparison of current production v1 selections with v2."""
import json, itertools, math, re, tempfile, os, shutil, pathlib, time
from decimal import Decimal
from urllib.parse import urlencode
import update_population as prod

ROOT="https://statistikdatabasen.scb.se/api/v2/tables"
original=prod.request
metadata={}
captures={}
def capture(url,body=None):
    data=original(url,body)
    if "/OV0104/v1/" in url:
        if body is None:
            metadata[url]=data
        else:
            captures[url]=(body,data)
    return data

def normalize(s):
    return " ".join(re.sub(r"[^\w]+"," ",s.casefold()).split())
def stem(s):
    return normalize(re.split(r"\b(?:År|Månad|Kvartal|Period)\s+\d{4}",s,flags=re.I)[0])
def get(url):
    time.sleep(.4)
    return original(url)
CATALOGUE=None
def catalogue():
    global CATALOGUE
    if CATALOGUE is not None: return CATALOGUE
    seen={}
    for page in range(1,201):
        result=get(ROOT+"?"+urlencode({"lang":"sv","includeDiscontinued":"true","pageSize":100,"pageNumber":page}))
        tables=result.get("tables") if isinstance(result,dict) else result
        if not isinstance(tables,list): raise ValueError(f"Unexpected catalogue response: {str(result)[:1000]}")
        print("CATALOGUE PAGE",page,len(tables),flush=True)
        if not tables: break
        new={t["id"]:t for t in tables}
        if not set(new)-set(seen): raise ValueError("Repeated catalogue page")
        seen.update(new)
        if len(tables)<100: break
    else: raise ValueError("Catalogue pagination limit exceeded")
    if not seen: raise ValueError("Empty catalogue")
    CATALOGUE=list(seen.values())
    print("CATALOGUE TOTAL",len(CATALOGUE),flush=True)
    return CATALOGUE

def compare(url,body,v1):
    meta=metadata[url]
    title=meta["title"]
    selections={q["code"]:q["selection"]["values"] for q in body["query"]}
    if any(q["selection"]["filter"]!="item" for q in body["query"]):
        raise ValueError("Non-item selection")
    query=stem(title)
    print("SOURCE",url,title,"SELECTION",json.dumps(selections,ensure_ascii=False),flush=True)
    found={}
    # Read the complete catalogue once; avoid relying on search tokenization.
    for t in catalogue():
        paths=t.get("paths",[])
        ids={p.get("id") for group in paths for p in group if isinstance(p,dict)}
        parent=url.rsplit("/",2)[-2]
        if parent in ids or stem(t.get("label",""))==query:
            found[t["id"]]=t
    print("CANDIDATES",parent,len(found),[(k,t.get("label")) for k,t in found.items()],flush=True)
    matches=[]
    v1vars={v["code"]:dict(zip(v["values"],v["valueTexts"])) for v in meta["variables"]}
    for tid,t in found.items():
        if stem(t.get("label",""))!=query and not set(t.get("variableNames",[])): continue
        try:
            m=get(ROOT+"/"+tid+"/metadata?lang=sv")
        except Exception as exc:
            print("CANDIDATE METADATA ERROR",tid,str(exc),flush=True)
            continue
        if set(m["id"])!=set(selections): continue
        if all(all(code in m["dimension"][k]["category"]["label"] and normalize(v1vars[k][code])==normalize(m["dimension"][k]["category"]["label"][code]) for code in codes) for k,codes in selections.items()):
            print("METADATA MATCH",tid,t.get("label"),flush=True)
            if stem(t.get("label",""))==query: matches.append(tid)
            else: print("TITLE DIFFERENCE",title,t.get("label"),flush=True)
    print("MATCHES",url,matches,flush=True)
    if len(matches)!=1: raise ValueError(f"Expected unique table, got {matches}; candidates {list(found)}")
    tid=matches[0]
    params={"lang":"sv","outputFormat":"json-stat2"}
    params.update({f"valueCodes[{k}]":",".join(v) for k,v in selections.items()})
    d=get(ROOT+"/"+tid+"/data?"+urlencode(params))
    dims=d["id"]
    if set(dims)!=set(selections): raise ValueError("Unexpected v2 dimensions")
    axes=[]
    for k in dims:
        idx=d["dimension"][k]["category"]["index"]
        codes=sorted(idx,key=idx.get) if isinstance(idx,dict) else idx
        if len(codes)!=len(selections[k]) or set(codes)!=set(selections[k]): raise ValueError("Unexpected returned codes")
        axes.append(codes)
    if d["size"]!=[len(a) for a in axes]: raise ValueError("Unexpected size")
    values=d["value"]
    n=math.prod(map(len,axes))
    if isinstance(values,list) and len(values)!=n: raise ValueError("Unexpected value count")
    keys=[k for k in selections if k!="ContentsCode"]
    if len(selections.get("ContentsCode",[]))!=1: raise ValueError("Expected one content code")
    def numeric(v):
        if v is None or str(v) in (".","..","...","-",":"): return None
        return Decimal(str(v))
    new={}
    for i,coords in enumerate(itertools.product(*axes)):
        record=dict(zip(dims,coords))
        key=tuple(record[k] for k in keys)
        new[key]=numeric(values.get(str(i)) if isinstance(values,dict) else values[i])
    old={}
    for row in v1["data"]:
        key=tuple(row["key"])
        if key in old or len(key)!=len(keys) or len(row["values"])!=1: raise ValueError("Unexpected v1 keys")
        old[key]=numeric(row["values"][0])
    diff=[(k,old.get(k),new.get(k)) for k in sorted(set(old)|set(new)) if k not in old or k not in new or old[k]!=new[k]]
    print("PARITY",url,tid,"v1",len(old),"v2",len(new),"differences",len(diff),"examples",diff[:10],flush=True)
    if diff: raise ValueError("Cell differences")
    return tid

def main():
    source=pathlib.Path("population-series.json").resolve()
    baseline=json.loads(source.read_text())
    cwd=os.getcwd()
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copyfile(source,pathlib.Path(tmp)/source.name)
        os.chdir(tmp)
        prod.request=capture
        try:
            prod.main()
            fresh=json.loads(pathlib.Path(source.name).read_text())
        finally:
            os.chdir(cwd)
            prod.request=original
    failed=[]
    for code in ("6.7","8.4","8.5","8.7"):
        old={(r["region"],r["year"]):r["value"] for r in baseline["series"][code]}
        new={(r["region"],r["year"]):r["value"] for r in fresh["series"][code]}
        if not fresh["status"][code]["ok"] or old!=new:
            failed.append("baseline "+code)
        print("BASELINE",code,len(old),len(new),"equal",old==new,flush=True)
    expected={"LghReHustypAr","BefArealTathetKon","BefforandrKvRLK","BefforandrKvRLKCKM","FkvotHVD","BefolkManad","FolkmangdDecCKM"}
    missing=expected-{u.rsplit("/",1)[-1] for u in captures}
    if missing: failed.append("missing sources "+str(missing))
    mapping={}
    for url,(body,data) in captures.items():
        try:
            mapping[url]=compare(url,body,data)
        except Exception as exc:
            failed.append(url+": "+str(exc))
            print("FAILED",failed[-1],flush=True)
    print("VERIFIED MAPPING",json.dumps(mapping,ensure_ascii=False),flush=True)
    print("AUDIT FAILURES",json.dumps(failed,ensure_ascii=False),flush=True)
    if failed: raise SystemExit(1)
if __name__=="__main__": main()
