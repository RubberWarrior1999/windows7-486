"""Preserve the failed r4 disk and retry from the unchanged, stopped r3 parent."""
from media_common import *
import configparser,ctypes as C,msvcrt,shutil
from ctypes import wintypes as W

def main():
    assert REVISION=='r4'
    vm=R2/'vm';source=ROOT/'r3/vm/disk.img';target=vm/'disk.img'
    assert vm.resolve().is_relative_to(WORKSPACE.resolve())
    assert not (R2/'pristine-retry-prepared.json').exists()
    api=C.WinDLL('kernel32',use_last_error=True)
    api.OpenProcess.argtypes=[W.DWORD,W.BOOL,W.DWORD];api.OpenProcess.restype=W.HANDLE
    api.GetExitCodeProcess.argtypes=[W.HANDLE,C.POINTER(W.DWORD)];api.CloseHandle.argtypes=[W.HANDLE]
    for revision in ['r3','r4']:
        proof=json.loads((ROOT/revision/'trial-process.json').read_text())
        stopped=json.loads((ROOT/revision/'trial-stopped.json').read_text());assert stopped['pid']==proof['pid']
        h=api.OpenProcess(0x1000,False,proof['pid'])
        if h:
            code=W.DWORD();assert api.GetExitCodeProcess(h,C.byref(code));api.CloseHandle(h)
            assert code.value!=259,'VM still running'
    before=(source.stat().st_size,source.stat().st_mtime_ns)
    expected='672daadfb1937c6a562fa00577cf87660cd88806f78fd3c72e340cf1947eeed4'
    assert digest(source)==expected
    temporary=vm/'disk-pristine-r3.img';backup=vm/'disk-after-bcd-specialize-failure.img'
    assert not temporary.exists() and not backup.exists()
    api.DeviceIoControl.argtypes=[W.HANDLE,W.DWORD,C.c_void_p,W.DWORD,C.c_void_p,W.DWORD,C.POINTER(W.DWORD),C.c_void_p]
    print('Copying preserved first-stage r3 disk to a new sparse file.',flush=True)
    with source.open('rb') as src,temporary.open('xb') as dst:
        count=W.DWORD();assert api.DeviceIoControl(msvcrt.get_osfhandle(dst.fileno()),0x900c4,None,0,None,0,C.byref(count),None)
        zeros=bytes(1024*1024)
        while chunk:=src.read(len(zeros)):
            if chunk==zeros[:len(chunk)]:dst.seek(len(chunk),1)
            else:dst.write(chunk)
        dst.truncate(before[0])
    assert digest(temporary)==expected and before==(source.stat().st_size,source.stat().st_mtime_ns)
    evidence=R2/'bcd-specialize-failed-trial';evidence.mkdir(exist_ok=False)
    for name in ['runtime-summary.json','runtime-state.json','progress-state.json','trial-process.json','trial-stopped.json','trial-prepared.json']:
        if (R2/name).exists():shutil.copyfile(R2/name,evidence/name)
    shutil.copytree(R2/'installed-readback',evidence/'installed-readback')
    shutil.copytree(vm/'nvr',evidence/'nvr');shutil.copyfile(vm/'86box.cfg',evidence/'86box.cfg')
    # Both renames remain in this explicitly checked owned VM directory.
    assert target.resolve().parent==backup.resolve().parent==temporary.resolve().parent==vm.resolve()
    target.rename(backup);temporary.rename(target)
    shutil.copyfile(ROOT/'r3/vm/swap.img',vm/'swap.img')
    nvr=WORKSPACE/'vista-486-plan-20261026/ejecuciones/20261128-I486-advanced-first/nvr'
    for path in nvr.iterdir():
        assert path.is_file();shutil.copyfile(path,vm/'nvr'/path.name)
    cfg=configparser.ConfigParser(interpolation=None);cfg.read(vm/'86box.cfg',encoding='utf-8-sig')
    assert cfg['Machine']['cpu_family']=='idx4' and cfg['Machine']['cpu_use_dynarec']=='0'
    assert cfg['Hard disks']['hdd_01_fn']=='disk.img' and cfg['Hard disks']['hdd_01_ide_channel']=='0:0'
    assert cfg['Hard disks']['hdd_02_fn']=='swap.img'
    iso=json.loads((R2/'iso.json').read_text());assert iso['boot_catalog_entries']==1
    assert digest(iso['path'])==iso['sha256']
    cfg['Floppy and CD-ROM drives']['cdrom_01_image_path']=iso['path']
    with (vm/'86box.cfg').open('w',encoding='utf-8') as f:cfg.write(f)
    proof=json.loads((R2/'trial-prepared.json').read_text())
    proof.update(active_boot_media_type='single-entry El Torito ACPI CD',iso_sha256=iso['sha256'],
        iso=iso['path'],clone_before_patch_sha256=expected,extra_acpi_hdd_attached=False)
    record('trial-prepared.json',proof)
    record('pristine-retry-prepared.json',{'generated_utc':now(),'source':str(source),'source_sha256':expected,
        'target':str(target),'target_sha256':expected,'bytes':before[0],'target_mtime_ns':target.stat().st_mtime_ns,
        'failed_disk_preserved':str(backup),'evidence':str(evidence),'iso':iso['path'],'iso_sha256':iso['sha256'],
        'guest_vm_stopped':True,'parent_modified':False})
    print(json.dumps({'status':'pristine_clone_verified','failed_disk_preserved':str(backup)}),flush=True)

if __name__=='__main__':main()
