"""Read-only numerical audit. No production writes."""
import json, statistics, re
from update_population import TABLES, metadata_v2, data_v2
from enterprises import read, retry_json

REFS=["2580","25","00"]
GENDER={"1":"M","2":"K","1+2":"T","4":"T"}
def emit(kind, **kw):
    print(kind,json.dumps(kw,ensure_ascii=False),flush=True)

def fetch(tid, selections, years, regions=None):
    TABLES[tid]=tid
    meta={v["code"]:dict(zip(v["values"],v["valueTexts"])) for v in metadata_v2(tid)["variables"]}
    municipalities=[k for k in meta["Region"] if re.fullmatch(r"[0-9]{4}",k) and not k.endswith("00")]
    if len(municipalities)!=290:
        raise ValueError(f"{tid}: expected 290 municipalities, got {len(municipalities)}")
    regions=regions or municipalities+["25","00"]
    sel={"Region":regions,**selections,"Tid":[str(y) for y in years]}
    if set(sel)!=set(meta): raise ValueError(f"{tid}: unexpected axes")
    for k,v in sel.items():
        if not set(v)<=meta[k].keys(): raise ValueError(f"{tid}: invalid {k}")
    emit("SELECTION",table=tid,dimensions={k:{x:meta[k][x] for x in v} for k,v in sel.items() if k!="Region"})
    # Bound URL length and response size; preserve original region order.
    rows=[]
    for start in range(0,len(regions),50):
        batch={**sel,"Region":regions[start:start+50]}
        query=[{"code":k,"selection":{"filter":"item","values":v}} for k,v in batch.items()]
        emit("BATCH",table=tid,start=start,regions=len(batch["Region"]))
        rows.extend(retry_json(tid,lambda:data_v2(tid,query))["data"])
    expected=1
    for k,v in sel.items():
        if k!="ContentsCode": expected*=len(v)
    if len(rows)!=expected: raise ValueError(f"{tid}: expected {expected} cells, got {len(rows)}")
    keys=[k for k in sel if k!="ContentsCode"]
    result={}
    for row in rows:
        rec=dict(zip(keys,row["key"]))
        v=row["values"][0]
        key=tuple(rec[k] for k in keys)
        if key in result: raise ValueError("Duplicate cell")
        result[key]=None if v==".." else float(v)
    return result

def kolada(kpi, years):
    result={}
    for y in years:
        for row in read(f"/data/kpi/{kpi}/year/{y}"):
            for v in row["values"]:
                key=(row["municipality"],v["gender"],str(y))
                if key in result: raise ValueError(f"Duplicate {kpi} {key}")
                result[key]=None if v.get("isdeleted") else v.get("value")
    return result

def compare(name,a,b):
    common=[k for k in a.keys() & b.keys() if a[k] is not None and b[k] is not None]
    for year in sorted({k[-1] for k in a}):
        for sex in sorted({k[1] for k in a}):
            pairs=[k for k in common if k[-1]==year and k[1]==sex and len(k[0])==4]
            diffs=[b[k]-a[k] for k in pairs]
            emit("COMPARISON",name=name,year=year,sex=sex,n=len(pairs),mean=statistics.mean(diffs) if diffs else None,mae=statistics.mean(map(abs,diffs)) if diffs else None,max_abs=max(map(abs,diffs),default=None))
            for r in REFS:
                k=(r,sex,year)
                x,y=a.get(k),b.get(k)
                emit("REFERENCE",name=name,region=r,year=year,sex=sex,a=x,b=y,delta=y-x if x is not None and y is not None else None)

def ranking(name,data):
    for year in sorted({k[-1] for k in data}):
        for sex in sorted({k[1] for k in data}):
            vals=[v for (r,g,y),v in data.items() if len(r)==4 and g==sex and y==year and v is not None]
            x=data.get(("2580",sex,year))
            emit("RANK",name=name,year=year,sex=sex,n=len(vals),value=x,rank=1+sum(v>x for v in vals) if x is not None and vals else None,percentile=100*(sum(v<x for v in vals)+0.5*sum(v==x for v in vals))/len(vals) if x is not None and vals else None)

def bas(tid,measure):
    rows=fetch(tid,{"Kon":["1","2","1+2"],"Alder":["20-64"],"Fodelseregion":["tot"],"ContentsCode":[measure]},range(2020,2026))
    return {(r,GENDER[g],y):v for (r,g,age,birth,y),v in rows.items()}

def employment():
    annual=bas("TAB3200","000002NS")
    mean=bas("TAB2921","000001PL")
    rows=fetch("TAB5117",{"InrikesUtrikes":["83"],"Kon":["1","2","4"],"ContentsCode":["000004B8"]},[2020,2021])
    rams={(r,GENDER[g],y):v for (r,b,g,y),v in rows.items()}
    compare("RAMS to BAS register",rams,annual)
    compare("BAS register to annual mean",annual,mean)
    compare("BAS register to Kolada",annual,kolada("N02267",range(2020,2026)))
    ranking("BAS register",annual)

def income():
    years=range(2020,2025)
    rows=fetch("TAB4840",{"Kon":["1","2"],"Alder":["20+"],"ContentsCode":["000001ON"]},years)
    ratios={}
    for (r,g,age,y),v in rows.items():
        if g!="2": continue
        m=rows.get((r,"1",age,y))
        ratios[(r,"T",y)]=100*v/m if v is not None and m is not None and m>0 else None
    compare("SCB median net income ratio 20+ to Kolada",ratios,kolada("N00952",years))
    ranking("SCB income ratio",ratios)

def education():
    # Exact age; direct totals unavailable in this table. Sum disjoint cells,
    # including unknown education in denominator; flag CKM limitations.
    ratios={}
    for year in (2023,2024,2025):
        rows=fetch("TAB3981",{"Alder":[str(a) for a in range(25,65)],"UtbildningsNiva":["1","2","3","4","5","6","7","US"],"Kon":["1","2"],"ContentsCode":["UF0506A1"]},[year])
        groups={}
        for (r,age,level,g,y),v in rows.items():
            for sex in (GENDER[g],"T"):
                groups.setdefault((r,sex,y),[]).append((level,v))
        for key,cells in groups.items():
            expected=640 if key[1]=="T" else 320
            valid=len(cells)==expected and all(v is not None for _,v in cells)
            denominator=sum(v for _,v in cells) if valid else 0
            ratios[key]=100*sum(v for l,v in cells if l in ("5","6","7"))/denominator if denominator>0 else None
    emit("LIMITATION",detail="Education uses sum of disjoint age/level/sex cells; CKM effects cannot be isolated without an exact published aggregate. Do not treat agreement as proof.")
    compare("SCB education 25-64 to Kolada",ratios,kolada("N01982",range(2023,2026)))
    ranking("SCB education",ratios)

if __name__=="__main__":
    errors=[]
    for fn in (employment,income,education):
        try: fn()
        except Exception as exc:
            emit("BLOCKED",section=fn.__name__,error=str(exc))
            errors.append(fn.__name__)
    if errors: raise SystemExit("Unresolved audit sections: "+", ".join(errors))
