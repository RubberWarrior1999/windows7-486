"""Clone the immutable second-phase checkpoint to a new, inactive test disk."""
from media_common import *
import ctypes as C, msvcrt, os
from ctypes import wintypes as W

def main():
    assert REVISION=='r4'
    plan=json.loads((R2/'clean-checkpoint-test-plan.json').read_text())
    source=Path(plan['source_disk']);target=Path(plan['target_disk'])
    assert source.resolve()==(R2/'vm/disk-before-nsi-trace.img').resolve()
    assert target.resolve()==(R2/'clean-checkpoint-test/disk.img').resolve()
    assert source.resolve()!=(R2/'vm/disk.img').resolve() and not target.exists()
    target.parent.mkdir(exist_ok=True)
    before=(source.stat().st_size,source.stat().st_mtime_ns);assert before[0]==21474754560
    api=C.WinDLL('kernel32',use_last_error=True)
    api.DeviceIoControl.argtypes=[W.HANDLE,W.DWORD,C.c_void_p,W.DWORD,C.c_void_p,W.DWORD,C.POINTER(W.DWORD),C.c_void_p]
    checksum=hashlib.sha256();written=0
    with source.open('rb') as src,target.open('xb') as dst:
        count=W.DWORD();assert api.DeviceIoControl(msvcrt.get_osfhandle(dst.fileno()),0x900c4,None,0,None,0,C.byref(count),None)
        zeros=bytes(1024*1024)
        while chunk:=src.read(len(zeros)):
            checksum.update(chunk)
            if chunk==zeros[:len(chunk)]:dst.seek(len(chunk),1)
            else:dst.write(chunk);written+=len(chunk)
        dst.truncate(before[0]);dst.flush();os.fsync(dst.fileno())
    assert before==(source.stat().st_size,source.stat().st_mtime_ns)
    assert digest(target)==checksum.hexdigest()
    assert before==(source.stat().st_size,source.stat().st_mtime_ns)
    result={'utc':now(),'source':str(source),'target':str(target),'source_sha256':checksum.hexdigest(),
            'target_sha256':checksum.hexdigest(),'bytes':before[0],'written_bytes':written,
            'original_checkpoint_unchanged':True,'current_vm_untouched':True,'runtime_test_started':False}
    record('clean-checkpoint-cloned.json',result);print(json.dumps(result),flush=True)

if __name__=='__main__':main()
