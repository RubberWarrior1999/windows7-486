"""WSL: extract the existing Win7 loader for static analysis; never run it."""
from pathlib import Path
import hashlib,json,os,subprocess
ROOT=Path('/mnt/c/Users/user/Downloads/windows7-overdrive-acpi')
TOOLS=ROOT.parent/'vista-overdrive-acpi/tools/root/usr'
ENV=dict(os.environ,LD_LIBRARY_PATH=str(TOOLS/'lib/x86_64-linux-gnu'))
OUT=ROOT/'work/no-testmode-research';OUT.mkdir(exist_ok=True)
DEST=ROOT/'work/oobe-diagnosis'
target=DEST/'winload.exe'
assert not target.exists(),'Refuse to overwrite an earlier diagnostic copy'
args=[str(TOOLS/'bin/wimlib-imagex'),'extract',str(ROOT/'work/patched/install.wim'),'1',
    '/Windows/System32/winload.exe','--dest-dir='+str(OUT),'--no-acls','--no-attributes']
subprocess.run(args,env=ENV,check=True,stdout=subprocess.DEVNULL)
source=OUT/'winload.exe'
assert source.read_bytes()[:2]==b'MZ'
target.write_bytes(source.read_bytes())
(OUT/'loader-extraction.json').write_text(json.dumps({'wim':'work/patched/install.wim','index':1,
    'path':'/Windows/System32/winload.exe','source_wim_modified':False,'guest_disk_modified':False,
    'code_executed':False,'sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'bytes':target.stat().st_size},indent=2))
print('Extracted a private loader copy for static analysis only.')
