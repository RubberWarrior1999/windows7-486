"""Clone the same r3 first-stage disk for a Pentium OverDrive control trial.

r95 is a diagnostic workspace, not a patch release or validation on a 486.
The running r4 VM and its disk are never modified here.
"""
from common import *
import configparser,shutil,ctypes as C,msvcrt,uuid
from ctypes import wintypes as W

def digest(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def main():
    work=ROOT/'r95';assert not work.exists();work.mkdir();vm=work/'vm';vm.mkdir()
    parent=ROOT/'r3/vm/disk.img';before=(parent.stat().st_size,parent.stat().st_mtime_ns)
    expected='672daadfb1937c6a562fa00577cf87660cd88806f78fd3c72e340cf1947eeed4'
    old=json.loads((ROOT/'r3/trial-process.json').read_text());stopped=json.loads((ROOT/'r3/trial-stopped.json').read_text())
    assert old['pid']==stopped['pid'] and digest(parent)==expected
    api=C.WinDLL('kernel32',use_last_error=True)
    api.DeviceIoControl.argtypes=[W.HANDLE,W.DWORD,C.c_void_p,W.DWORD,C.c_void_p,W.DWORD,C.POINTER(W.DWORD),C.c_void_p]
    target=vm/'disk.img';print('Cloning the unchanged first-stage disk for the CPU comparison.',flush=True)
    with parent.open('rb') as source,target.open('xb') as dest:
        done=W.DWORD();assert api.DeviceIoControl(msvcrt.get_osfhandle(dest.fileno()),0x900c4,None,0,None,0,C.byref(done),None)
        zeros=bytes(1024*1024)
        while chunk:=source.read(len(zeros)):
            if chunk==zeros[:len(chunk)]:dest.seek(len(chunk),1)
            else:dest.write(chunk)
        dest.truncate(before[0])
    assert digest(target)==expected and before==(parent.stat().st_size,parent.stat().st_mtime_ns)
    shutil.copyfile(ROOT/'r3/vm/swap.img',vm/'swap.img')
    for name in ['components.json','bootstrap.json','ci-policy-correction.json','iso.json']:
        shutil.copyfile(ROOT/'r4'/name,work/name)
    cfg=configparser.ConfigParser(interpolation=None);cfg.read(ROOT/'r4/vm/86box.cfg',encoding='utf-8-sig')
    control=configparser.ConfigParser(interpolation=None);control.read(WORKSPACE/'windows7-overdrive-acpi/vm/overdrive-256/86box.cfg',encoding='utf-8-sig')
    for key in ['cpu_family','cpu_multi','cpu_speed']:cfg['Machine'][key]=control['Machine'][key]
    assert cfg['Machine']['cpu_family']=='pentium_p24t' and cfg['Machine']['cpu_use_dynarec']=='0'
    cfg['General']['uuid']=str(uuid.uuid4())
    with (vm/'86box.cfg').open('x',encoding='utf-8') as f:cfg.write(f)
    shutil.copyfile(ROOT/'r4/vm/86box_global.cfg',vm/'86box_global.cfg')
    shutil.copytree(WORKSPACE/'vista-486-plan-20261026/ejecuciones/20261128-I486-advanced-first/nvr',vm/'nvr')
    proof=json.loads((ROOT/'r4/trial-prepared.json').read_text())
    proof.update(vm=str(vm),cpu='Pentium OverDrive 83 MHz (CPU comparison)',cpu_changed_for_comparison=True,
        parent_disk=str(parent),parent_disk_sha256=expected,clone_before_patch_sha256=expected)
    (work/'trial-prepared.json').write_text(json.dumps(proof,indent=2)+'\n',encoding='utf-8')
    clone={'generated_utc':now(),'target_sha256':expected,'bytes':before[0],'target_mtime_ns':target.stat().st_mtime_ns,
        'cpu':'pentium_p24t','interpreter':True,'not_486_validation':True,'r4_disk_modified':False}
    (work/'pristine-retry-prepared.json').write_text(json.dumps(clone,indent=2)+'\n',encoding='utf-8')
    plan=json.loads((ROOT/'r4/offline-install-plan-pristine.json').read_text());plan['disk']=str(target)
    for row in plan['writes']:assert digest(row['path'])==row['sha256']
    (work/'offline-install-plan-pristine.json').write_text(json.dumps(plan,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(clone),flush=True)

if __name__=='__main__':main()
