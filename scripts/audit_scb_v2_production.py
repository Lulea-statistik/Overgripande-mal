"""Verify fresh v2 production output against all existing observations without modifying repository data."""
import json, tempfile, pathlib, os, shutil
import update_population as prod
def main():
    source=pathlib.Path("population-series.json").resolve()
    old=json.loads(source.read_text())
    cwd=os.getcwd()
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copyfile(source,pathlib.Path(tmp)/source.name)
        os.chdir(tmp)
        try:
            prod.main()
            new=json.loads(pathlib.Path(source.name).read_text())
        finally:
            os.chdir(cwd)
    failures=[]
    for code in ("6.6","6.7","8.4","8.5","8.7"):
        a={(r["region"],r["year"]):r["value"] for r in old["series"][code]}
        b={(r["region"],r["year"]):r["value"] for r in new["series"][code]}
        differences=[k for k in a if k not in b or a[k]!=b[k]]
        ok=new["status"][code]["ok"] and not new["status"][code].get("missing") and all("PxWeb API v2" in r["source"] for r in new["series"][code]) and not differences
        print(code,"baseline",len(a),"fresh",len(b),"differences",len(differences),"passed",ok,flush=True)
        if not ok: failures.append(code)
    if failures: raise SystemExit("V2 verification failed: "+str(failures))
if __name__=="__main__": main()
