"""Clone the stopped first-stage r3 VM; preserve the r3 disk and snapshots."""
from media_common import *
import shutil,configparser,uuid,ctypes as C,msvcrt
from ctypes import wintypes as W

def main():
    assert REVISION=='r4'
    prior=ROOT/'r3';proof=json.loads((prior/'trial-process.json').read_text());stopped=json.loads((prior/'trial-stopped.json').read_text())
    assert stopped['pid']==proof['pid']
    api=C.WinDLL('kernel32',use_last_error=True);api.OpenProcess.argtypes=[W.DWORD,W.BOOL,W.DWORD];api.OpenProcess.restype=W.HANDLE
    api.GetExitCodeProcess.argtypes=[W.HANDLE,C.POINTER(W.DWORD)];api.CloseHandle.argtypes=[W.HANDLE]
    handle=api.OpenProcess(0x1000,False,proof['pid'])
    if handle:
        code=W.DWORD();assert api.GetExitCodeProcess(handle,C.byref(code));api.CloseHandle(handle);assert code.value!=259,'Source VM still running'
    original=prior/'vm/disk.img';vm=R2/'vm';vm.mkdir(exist_ok=False)
    before=(original.stat().st_size,original.stat().st_mtime_ns);target=vm/'disk.img'
    api.DeviceIoControl.argtypes=[W.HANDLE,W.DWORD,C.c_void_p,W.DWORD,C.c_void_p,W.DWORD,C.POINTER(W.DWORD),C.c_void_p]
    with original.open('rb') as src,target.open('xb') as dst:
        count=W.DWORD();assert api.DeviceIoControl(msvcrt.get_osfhandle(dst.fileno()),0x900c4,None,0,None,0,C.byref(count),None)
        zeros=bytes(1024*1024)
        while chunk:=src.read(len(zeros)):
            if chunk==zeros[:len(chunk)]:dst.seek(len(chunk),1)
            else:dst.write(chunk)
        dst.truncate(before[0])
    original_hash=digest(original);assert digest(target)==original_hash
    assert before==(original.stat().st_size,original.stat().st_mtime_ns)
    shutil.copyfile(prior/'vm/swap.img',vm/'swap.img')
    cfg=configparser.ConfigParser(interpolation=None);cfg.read(prior/'vm/86box.cfg',encoding='utf-8-sig')
    cfg['General']['uuid']=str(uuid.uuid4());cfg['General']['confirm_exit']='0'
    assert cfg['Machine']['cpu_use_dynarec']=='0'
    # Until the r4 ISO is mastered, the unchanged r3 ACPI/BOOTMGR chain can
    # start the installed kernel in this private clone.
    with (vm/'86box.cfg').open('x',encoding='utf-8') as f:cfg.write(f)
    shutil.copyfile(prior/'vm/86box_global.cfg',vm/'86box_global.cfg');shutil.copytree(prior/'vm/nvr',vm/'nvr')
    cpu=cfg['Machine']['cpu_family']+' '+str(int(cfg['Machine']['cpu_speed'])//1000000)+' MHz'
    record('trial-prepared.json',{'generated_utc':now(),'vm':str(vm),'emulator':proof['executable'],
        'emulator_sha256':proof['executable_sha256'],'iso_sha256':json.loads((prior/'iso.json').read_text())['sha256'],
        'blank_target_bytes':before[0],'target_initially_blank':False,'derived_from_r3_first_stage':True,
        'parent_disk':str(original),'parent_disk_sha256':original_hash,'clone_before_patch_sha256':original_hash,
        'target_sparse':True,'ram_mib':256,'cpu':cpu,'engine':'interpreter','previous_vm_disks_modified':False})
    print(json.dumps({'cloned_disk_sha256':original_hash,'bytes':before[0],'vm':str(vm),'cpu':cpu}),flush=True)
if __name__=='__main__':main()
