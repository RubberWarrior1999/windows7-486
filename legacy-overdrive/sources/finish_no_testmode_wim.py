"""WSL: update only the isolated WinPE copy and its private DVD BCD."""
from pathlib import Path
import hashlib,json,os,subprocess
from prepare_hives import Hive,lib
ROOT=Path('/mnt/c/Users/user/Downloads/windows7-overdrive-acpi')
OUT=ROOT/'work/no-testmode-trial'
TOOLS=ROOT.parent/'vista-overdrive-acpi/tools/root/usr'
ENV=dict(os.environ,LD_LIBRARY_PATH=str(TOOLS/'lib/x86_64-linux-gnu'))
WIM=TOOLS/'bin/wimlib-imagex'
patch=json.loads((OUT/'loader-patch.json').read_text())
assert patch['checksum_valid'] and len(patch['isolated_execution_tests'])==24 and patch['negative_source_tests']==2
assert hashlib.sha256((OUT/'odload.exe').read_bytes()).hexdigest()==patch['output_sha256']
source=ROOT/'work/patched/boot/bcd';target=OUT/'BCD'
assert hashlib.sha256(source.read_bytes()).hexdigest()=='094e3764284a48e8671e128fd642be3fd7354422086b7504410a547c5ca1a10c'
h=Hive(source,target)
prefix='Objects\\{7619dcc9-fafe-11d9-b411-000476eba25f}\\Elements\\'
changes={'12000002':(1,'\\windows\\system32\\boot\\odload.exe\0'.encode('utf-16le')),
    '12000004':(1,'OverDrive isolated WinPE - TESTSIGNING OFF\0'.encode('utf-16le')),
    '16000049':(3,b'\0'),'16000048':(3,b'\1'),'16000009':(3,b'\0')}
assert h.get(prefix+'22000012','Element')==(1,'halacpi-tsc.dll\0'.encode('utf-16le'))
for element,(kind,data) in changes.items():h.set(prefix+element,'Element',kind,data)
updates=h.finish()
ini=OUT/'winpeshl.ini';ini.write_bytes(b'[LaunchApp]\r\nAppPath = %SYSTEMROOT%\\System32\\odprobe.exe\r\n')
commands='\n'.join([
    'add "'+str(OUT/'odload.exe')+'" /Windows/System32/Boot/odload.exe',
    'add "'+str(OUT/'odprobe.exe')+'" /Windows/System32/odprobe.exe',
    'add "'+str(ini)+'" /Windows/System32/winpeshl.ini'])+'\n'
subprocess.run([str(WIM),'update',str(OUT/'boot.wim'),'1'],input=commands.encode(),env=ENV,check=True,stdout=subprocess.DEVNULL)
subprocess.run([str(WIM),'info',str(OUT/'boot.wim'),'1','--boot'],env=ENV,check=True,stdout=subprocess.DEVNULL)
subprocess.run([str(WIM),'verify',str(OUT/'boot.wim')],env=ENV,check=True,stdout=subprocess.DEVNULL)
readback=OUT/'readback';readback.mkdir(exist_ok=True)
subprocess.run([str(WIM),'extract',str(OUT/'boot.wim'),'1','/Windows/System32/Boot/odload.exe',
    '/Windows/System32/Boot/winload.exe','/Windows/System32/odprobe.exe','/Windows/System32/winpeshl.ini',
    '--dest-dir='+str(readback),'--no-acls','--no-attributes'],env=ENV,check=True,stdout=subprocess.DEVNULL)
for name in ('odload.exe','odprobe.exe','winpeshl.ini'):assert (readback/name).read_bytes()==(OUT/name).read_bytes()
assert hashlib.sha256((readback/'winload.exe').read_bytes()).hexdigest()==patch['source_sha256']
report={'bcd_changes':updates,'testsigning':False,'nointegritychecks':True,'recoveryenabled':False,
    'original_winload_preserved':True,'alternate_path':'/Windows/System32/Boot/odload.exe',
    'wim_verified':True,'readback_verified':True,'installed_disk_modified':False,
    'probe_sha256':hashlib.sha256((OUT/'odprobe.exe').read_bytes()).hexdigest(),
    'bcd_sha256':hashlib.sha256(target.read_bytes()).hexdigest()}
(OUT/'wim-build.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
