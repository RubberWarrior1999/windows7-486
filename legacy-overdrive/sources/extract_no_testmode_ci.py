"""WSL: extract unmodified CI.dll from the verified installed-system WIM."""
from pathlib import Path
import datetime,hashlib,json,os,subprocess
ROOT=Path('/mnt/c/Users/user/Downloads/windows7-overdrive-acpi');TOOLS=ROOT.parent/'vista-overdrive-acpi/tools/root/usr'
env=dict(os.environ,LD_LIBRARY_PATH=str(TOOLS/'lib/x86_64-linux-gnu'))
out=ROOT/'work/oobe-diagnosis/ci.dll';assert not out.exists()
subprocess.run([str(TOOLS/'bin/wimlib-imagex'),'extract',str(ROOT/'work/patched/install.wim'),'1',
    '/Windows/System32/ci.dll','--dest-dir='+str(out.parent),'--no-acls','--no-attributes'],env=env,check=True,stdout=subprocess.DEVNULL)
report={'extracted_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'source_wim':'work/patched/install.wim',
    'index':1,'path':'/Windows/System32/ci.dll','sha256':hashlib.sha256(out.read_bytes()).hexdigest(),
    'guest_disk_written':False,'code_patched':False}
(ROOT/'work/no-testmode-installed/ci-extraction.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
