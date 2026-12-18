"""WSL: read-only NTFS preflight and a separate helper BCD copy, never host BCD."""
from pathlib import Path
import ctypes as C,datetime,hashlib,json,os,subprocess
from prepare_hives import Hive,lib
ROOT=Path('/mnt/c/Users/user/Downloads/windows7-overdrive-acpi');OUT=ROOT/'work/no-testmode-installed'
TOOLS=ROOT.parent/'vista-overdrive-acpi/tools/root/usr';ENV=dict(os.environ,LD_LIBRARY_PATH=str(TOOLS/'lib/x86_64-linux-gnu'))
pre=json.loads((OUT/'preflight.json').read_text());disk=ROOT/'vm/overdrive-256/disk.img'
assert disk.stat().st_size==pre['os_disk_bytes'] and disk.stat().st_mtime_ns==pre['os_disk_mtime_ns']
loop=subprocess.check_output(['/usr/sbin/losetup','--find','--show','--read-only','--offset','1048576','--sizelimit','21471690752',str(disk)],text=True).strip()
try:
    info=json.loads(subprocess.check_output(['/usr/sbin/losetup','--json','--list',loop]))['loopdevices']
    assert len(info)==1 and info[0]['ro'] and info[0]['offset']==1048576
    assert info[0]['back-file'] in (str(disk),str(disk).removeprefix('/mnt/c'))
    result=subprocess.run([str(TOOLS/'bin/ntfscat'),loop,'/Windows/System32/winload.exe'],env=ENV,capture_output=True,check=True)
    assert hashlib.sha256(result.stdout).hexdigest()=='1a516bc932b16ae132cc8a59791abd28b3b343f94b522e2491409dc689c4c8d4'
    extracted=OUT/'installed-winload.exe'
    if extracted.exists():assert extracted.read_bytes()==result.stdout
    else:
        with extracted.open('xb') as stream:stream.write(result.stdout)
finally:subprocess.run(['/usr/sbin/losetup','--detach',loop],check=True)
class Reader(Hive):
    def __init__(self,path):
        self.h=lib.hivex_open(str(path).encode(),0);assert self.h
def elements(h,guid):
    path='Objects\\'+guid+'\\Elements'
    return {e:h.get(path+'\\'+e,'Element') for e in h.children(path)}
source=OUT/'BCD-original';reader=Reader(source)
try:
    bootmgr='{9dea862c-5cdd-4e70-acc1-f32b344d4795}'
    before={g:elements(reader,g) for g in reader.children('Objects') if reader.node('Objects\\'+g+'\\Elements')}
    original=before[bootmgr]['23000003'][1].decode('utf-16le').rstrip('\0');new=pre['trial_guid']
    assert original=='{13dfe081-c264-11f1-8231-a6b04a391022}' and new not in before
    description=reader.get('Objects\\'+original+'\\Description','Type');assert description
    old=before[original];assert old['16000049']==(3,b'\1') and old['16000048']==(3,b'\0')
    assert old['22000012']==(1,'halacpi-tsc.dll\0'.encode('utf-16le'))
finally:lib.hivex_close(reader.h)
target=OUT/'BCD-trial';h=Hive(source,target)
h.set('Objects\\'+new+'\\Description','Type',*description)
changes={'11000001':before[bootmgr]['11000001'], # app device is helper; osdevice stays the original NTFS partition
    '12000002':(1,'\\odload.exe\0'.encode('utf-16le')),
    '12000004':(1,'Windows 7 OverDrive - no Test Mode trial\0'.encode('utf-16le')),
    '16000049':(3,b'\0'),'16000048':(3,b'\1'),'16000009':(3,b'\0')}
trial=dict(old);trial.update(changes)
for element,value in trial.items():h.set('Objects\\'+new+'\\Elements\\'+element,'Element',*value)
manager={'23000003':(1,(new+'\0').encode('utf-16le')),
    '24000001':(7,(new+'\0'+original+'\0\0').encode('utf-16le')),
    '25000004':(3,(5).to_bytes(8,'little'))}
for element,value in manager.items():h.set('Objects\\'+bootmgr+'\\Elements\\'+element,'Element',*value)
updates=h.finish();r=Reader(target)
try:
    after={g:elements(r,g) for g in r.children('Objects') if r.node('Objects\\'+g+'\\Elements')}
    expected={g:dict(values) for g,values in before.items()};expected[new]=dict(old);expected[new].update(changes);expected[bootmgr].update(manager)
    assert after==expected and after[original]==before[original]
    assert after[new]['21000001']==old['21000001'] and after[new]['22000002']==old['22000002']
finally:lib.hivex_close(r.h)
report={'prepared_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
    'output_sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'new_loader_guid':new,'original_loader_guid':original,
    'original_entry_unchanged':True,'only_expected_bcd_elements_changed':True,'testsigning':False,'nointegritychecks':True,
    'recoveryenabled':False,'application_device':'original helper partition','osdevice':'original installed NTFS partition',
    'loader_path':'\\odload.exe','installed_winload_sha256':hashlib.sha256((OUT/'installed-winload.exe').read_bytes()).hexdigest(),
    'installed_disk_written':False,'hive_updates':updates}
(OUT/'bcd-preparation.json').write_text(json.dumps(report,indent=2));print(json.dumps({k:v for k,v in report.items() if k!='hive_updates'},indent=2))
