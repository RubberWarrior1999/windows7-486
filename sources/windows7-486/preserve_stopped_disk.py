"""Create a new verified sparse evidence copy of the owned stopped 486 disk."""
from media_common import *
import ctypes as C, msvcrt, os, shutil
from ctypes import wintypes as W

def main():
    label=sys.argv[1];assert label and all(c.isalnum() or c=='-' for c in label)
    assert REVISION=='r4';proof=json.loads((R2/'trial-process.json').read_text())
    assert json.loads((R2/'trial-stopped.json').read_text())['pid']==proof['pid']
    api=C.WinDLL('kernel32',use_last_error=True)
    api.OpenProcess.argtypes=[W.DWORD,W.BOOL,W.DWORD];api.OpenProcess.restype=W.HANDLE
    api.GetExitCodeProcess.argtypes=[W.HANDLE,C.POINTER(W.DWORD)];api.CloseHandle.argtypes=[W.HANDLE]
    h=api.OpenProcess(0x1000,False,proof['pid'])
    if h:
        code=W.DWORD();assert api.GetExitCodeProcess(h,C.byref(code));api.CloseHandle(h)
        assert code.value!=259,'VM must be stopped'
    else:assert C.get_last_error()==87
    source=R2/'vm/disk.img';target=R2/f'vm/disk-{label}-preserved.img'
    assert not target.exists();before=(source.stat().st_size,source.stat().st_mtime_ns)
    assert before[0]==21474754560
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
    evidence=R2/(label+'-evidence');evidence.mkdir(exist_ok=False)
    shutil.copytree(R2/'installed-readback',evidence/'installed-readback')
    shutil.copyfile(R2/'vm/86box.cfg',evidence/'86box.cfg')
    result={'utc':now(),'source':str(source),'backup':str(target),'sha256':checksum.hexdigest(),
            'bytes':before[0],'nonzero_chunks_written_bytes':written,'source_unchanged_during_copy':True,
            'stopped_pid':proof['pid'],'guest_modified':False}
    record(label+'-preserved.json',result);print(json.dumps(result),flush=True)

if __name__=='__main__':main()
