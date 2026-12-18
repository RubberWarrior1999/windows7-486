"""Copy the paused r4 disk without replacing any VM disk or prior evidence."""
from common import *
import ctypes as C, msvcrt, os, shutil
from ctypes import wintypes as W


def main():
    post='--post-chkdsk' in sys.argv
    oobe='--post-oobe' in sys.argv;assert not (post and oobe)
    work=ROOT/'r4';source=work/'vm/disk.img';target=work/('vm/disk-post-oobe-no-user-preserved.img' if oobe else 'vm/disk-post-chkdsk-preserved.img' if post else 'vm/disk-temp-corruption-preserved.img')
    assert source.resolve()==ROOT.resolve()/'r4/vm/disk.img'
    assert not target.exists()
    state=json.loads((work/('cas4-user-logon-error-state.json' if oobe else 'cas4-new-error-1449-state.json')).read_text(encoding='utf-8'))
    proof=json.loads((work/'trial-process.json').read_text(encoding='utf-8'))
    assert state['pid']==proof['pid']==(1672 if oobe else 14360)
    if post or oobe:assert json.loads((work/'trial-stopped.json').read_text(encoding='utf-8'))['pid']==proof['pid']
    before=(source.stat().st_size,source.stat().st_mtime_ns)
    assert before[0]==21474754560
    api=C.WinDLL('kernel32',use_last_error=True)
    api.DeviceIoControl.argtypes=[W.HANDLE,W.DWORD,C.c_void_p,W.DWORD,C.c_void_p,W.DWORD,C.POINTER(W.DWORD),C.c_void_p]
    checksum=hashlib.sha256();written=0
    print('Copying paused r4 disk to a new sparse evidence image.',flush=True)
    with source.open('rb') as src,target.open('xb') as dst:
        count=W.DWORD();assert api.DeviceIoControl(msvcrt.get_osfhandle(dst.fileno()),0x900c4,None,0,None,0,C.byref(count),None)
        zeros=bytes(1024*1024)
        while chunk:=src.read(len(zeros)):
            checksum.update(chunk)
            if chunk==zeros[:len(chunk)]:dst.seek(len(chunk),1)
            else:dst.write(chunk);written+=len(chunk)
        dst.truncate(before[0]);dst.flush();os.fsync(dst.fileno())
    assert before==(source.stat().st_size,source.stat().st_mtime_ns),'Source changed while copying; backup not validated'
    with target.open('rb') as f:copied=hashlib.file_digest(f,'sha256').hexdigest()
    assert copied==checksum.hexdigest()
    assert before==(source.stat().st_size,source.stat().st_mtime_ns)
    evidence=work/('post-oobe-no-user-evidence' if oobe else 'post-chkdsk-evidence' if post else 'temp-corruption-evidence');evidence.mkdir(exist_ok=False)
    shutil.copytree(work/'installed-readback',evidence/'installed-readback')
    shutil.copyfile(work/'vm/86box.cfg',evidence/'86box.cfg')
    result={'generated_utc':now(),'source':str(source),'backup':str(target),'bytes':before[0],
        'sha256':copied,'nonzero_chunks_written_bytes':written,'source_unchanged_during_verified_copy':True,
        'vm_paused_via_observed_toolbar':not (post or oobe),'vm_stopped_for_copy':post or oobe,'resumable_vm_state':False,
        'message':('OOBE complete but <LOCAL-USER> missing from SAM Names; logon fails.' if oobe else 'Boot manager 0xC000000D: SYSTEM hive is zero bytes after autochk.' if post else 'Setup.exe - Corrupt File: C:\\Windows\\Temp is corrupt and unreadable.'),
        'ram_evidence':'cas4-user-logon-error.ram' if oobe else None if post else 'cas4-new-error-1449.ram','guest_files_repaired':False}
    (work/('post-oobe-no-user-preserved.json' if oobe else 'post-chkdsk-preserved.json' if post else 'temp-corruption-preserved.json')).write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result),flush=True)


if __name__=='__main__':main()
