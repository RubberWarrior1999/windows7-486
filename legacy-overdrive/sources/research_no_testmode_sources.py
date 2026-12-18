"""Fetch primary source for review only; never execute downloaded code."""
from pathlib import Path
import datetime,hashlib,json,urllib.request
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'work/no-testmode-research';OUT.mkdir(exist_ok=True)
def fetch(url,limit):
    req=urllib.request.Request(url,headers={'User-Agent':'OverDrive-local-research','Accept':'application/vnd.github+json'})
    with urllib.request.urlopen(req,timeout=40) as response:data=response.read(limit+1)
    assert len(data)<=limit
    return data
api='https://api.github.com/repos/wj32/PatchPae2/contents/PatchPae2?ref=master'
rows=json.loads(fetch(api,1024*1024))
assert isinstance(rows,list)
report={'recorded_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'source_api':api,
    'downloaded_code_executed':False,'files':[]}
for row in rows:
    name=row['name']
    if not name.lower().endswith(('.c','.h')):continue
    assert Path(name).name==name and len(name)<100
    url=row['download_url'];assert url.startswith('https://raw.githubusercontent.com/wj32/PatchPae2/')
    data=fetch(url,2*1024*1024)
    path=OUT/('reference-'+name)
    if path.exists():assert path.read_bytes()==data
    else:path.write_bytes(data)
    report['files'].append({'name':name,'url':url,'git_blob_sha':row['sha'],
        'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()})
(OUT/'primary-sources.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
