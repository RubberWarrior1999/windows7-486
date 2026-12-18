"""Preserve the stalled trial and clone the same first-stage parent for tracing."""
from media_common import *
import ctypes as C,msvcrt,shutil
from ctypes import wintypes as W

def main():
    assert REVISION=='r4'
    assert json.loads((R2/'trial-stopped.json').read_text())['pid']==json.loads((R2/'trial-process.json').read_text())['pid']
    assert json.loads((R2/'nsi-lock-trace-tests.json').read_text())['status']=='pass'
    assert not (R2/'nsi-trace-trial-prepared.json').exists()
    vm=R2/'vm';source=ROOT/'r3/vm/disk.img';target=vm/'disk.img';temporary=vm/'disk-nsi-trace-new.img';backup=vm/'disk-before-nsi-trace.img'
    assert all(p.resolve().parent==vm.resolve() for p in [target,temporary,backup])
    assert not temporary.exists() and not backup.exists()
    before=(source.stat().st_size,source.stat().st_mtime_ns);expected='672daadfb1937c6a562fa00577cf87660cd88806f78fd3c72e340cf1947eeed4'
    api=C.WinDLL('kernel32',use_last_error=True)
    api.DeviceIoControl.argtypes=[W.HANDLE,W.DWORD,C.c_void_p,W.DWORD,C.c_void_p,W.DWORD,C.POINTER(W.DWORD),C.c_void_p]
    print('Cloning the preserved r3 first-stage parent for the same DX4.',flush=True)
    checksum=hashlib.sha256()
    with source.open('rb') as src,temporary.open('xb') as dst:
        count=W.DWORD();assert api.DeviceIoControl(msvcrt.get_osfhandle(dst.fileno()),0x900c4,None,0,None,0,C.byref(count),None)
        zeros=bytes(1024*1024)
        while chunk:=src.read(len(zeros)):
            checksum.update(chunk)
            if chunk==zeros[:len(chunk)]:dst.seek(len(chunk),1)
            else:dst.write(chunk)
        dst.truncate(before[0])
    assert checksum.hexdigest()==expected and digest(temporary)==expected
    assert before==(source.stat().st_size,source.stat().st_mtime_ns)
    evidence=R2/'before-nsi-trace';evidence.mkdir(exist_ok=False)
    for name in ['trial-process.json','trial-stopped.json','runtime-summary.json','continuation-checkpoint.json']:
        shutil.copyfile(R2/name,evidence/name)
    shutil.copytree(vm/'nvr',evidence/'nvr');shutil.copyfile(vm/'86box.cfg',evidence/'86box.cfg')
    target.rename(backup);temporary.rename(target)
    seed=WORKSPACE/'vista-486-plan-20261026/ejecuciones/20261128-I486-advanced-first/nvr'
    for path in seed.iterdir():
        assert path.is_file();shutil.copyfile(path,vm/'nvr'/path.name)
    shutil.copyfile(ROOT/'r3/vm/swap.img',vm/'swap.img')
    plan=json.loads((R2/'offline-install-plan-pristine.json').read_text());trace=json.loads((R2/'nsi-lock-trace-build.json').read_text())
    assert digest(trace['path'])==trace['sha256']
    plan['writes'].append({'partition':1,'guest_path':'/Windows/System32/nsisvc.dll','path':trace['path'],
        'sha256':trace['sha256'],'expected_old_sha256':trace['source_sha256']})
    plan.update(generated_utc=now(),diagnostic_only=True,source_parent_sha256=expected)
    record('offline-install-plan-nsi-trace.json',plan)
    record('nsi-trace-trial-prepared.json',{'generated_utc':now(),'same_cpu':'Intel DX4 100 MHz interpreter',
        'source':str(source),'source_sha256':expected,'target':str(target),'target_sha256':expected,
        'bytes':before[0],'target_mtime_ns':target.stat().st_mtime_ns,'stalled_disk_preserved':str(backup),
        'fresh_first_stage_parent':True,'private_nsi_trace_only_additional_change':True,'iso_unchanged':True})
    print(json.dumps({'prepared':True,'parent_sha256':expected,'stalled_disk_preserved':str(backup)}),flush=True)

if __name__=='__main__':main()
