import io, urllib.request, hashlib
from openpyxl import load_workbook
url="https://www.energimyndigheten.se/49661f/globalassets/statistik/officiell-statistik/statistikprodukter/natanslutna-solceller/en0123_1_2023.xlsx"
with urllib.request.urlopen(url,timeout=90) as response:
    raw=response.read(30*1024*1024+1)
    print("Final URL",response.geturl(),"Content-Type",response.headers.get("Content-Type"),flush=True)
if len(raw)>30*1024*1024: raise ValueError("Workbook too large")
print("Workbook bytes",len(raw),"SHA256",hashlib.sha256(raw).hexdigest(),flush=True)
book=load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
for sheet in book:
    print("SHEET",sheet.title,sheet.max_row,sheet.max_column,flush=True)
    for i,row in enumerate(sheet.iter_rows(values_only=True),1):
        cells=[(j+1,v) for j,v in enumerate(row) if v is not None]
        if i<=18 or any(str(v).strip().casefold() in ("luleå","2580","25","00","riket","norrbotten","norrbottens län","hela riket","sverige") for j,v in cells):
            print("ROW",i,repr(cells),flush=True)
book.close()
