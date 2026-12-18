"""WSL: export an isolated patched WinPE image; preserve all existing WIMs."""
from pathlib import Path
import hashlib,json,os,subprocess
ROOT=Path('/mnt/c/Users/user/Downloads/windows7-overdrive-acpi')
OUT=ROOT/'work/no-testmode-trial';OUT.mkdir(exist_ok=True)
TOOLS=ROOT.parent/'vista-overdrive-acpi/tools/root/usr'
ENV=dict(os.environ,LD_LIBRARY_PATH=str(TOOLS/'lib/x86_64-linux-gnu'))
WIM=TOOLS/'bin/wimlib-imagex'
source=ROOT/'work/patched/boot.wim';target=OUT/'boot.wim'
assert not target.exists()
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
before=digest(source)
subprocess.run([str(WIM),'export',str(source),'2',str(target),'--compress=LZX','--threads=2'],env=ENV,check=True)
subprocess.run([str(WIM),'extract',str(target),'1','/Windows/System32/Boot/winload.exe',
    '--dest-dir='+str(OUT/'original'),'--no-acls','--no-attributes'],env=ENV,check=True)
assert digest(source)==before
(OUT/'preparation.json').write_text(json.dumps({'source':'work/patched/boot.wim','source_index':2,
    'source_sha256':before,'source_preserved':True,'exported_index':1,'target_bytes':target.stat().st_size,
    'loader_sha256':digest(OUT/'original/winload.exe'),'installed_disk_connected':False},indent=2))
