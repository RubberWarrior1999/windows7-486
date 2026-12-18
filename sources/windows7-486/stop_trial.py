"""Stop only the disposable VM whose executable and creation time match."""
from media_common import *
import ctypes as C
from ctypes import wintypes as W

def main():
    proof=json.loads((R2/'trial-process.json').read_text());api=C.WinDLL('kernel32',use_last_error=True)
    api.OpenProcess.argtypes=[W.DWORD,W.BOOL,W.DWORD];api.OpenProcess.restype=W.HANDLE
    api.QueryFullProcessImageNameW.argtypes=[W.HANDLE,W.DWORD,W.LPWSTR,C.POINTER(W.DWORD)]
    api.GetProcessTimes.argtypes=[W.HANDLE,*([C.POINTER(W.FILETIME)]*4)]
    api.TerminateProcess.argtypes=[W.HANDLE,W.UINT];api.CloseHandle.argtypes=[W.HANDLE]
    h=api.OpenProcess(0x1001,False,proof['pid'])
    if not h:raise C.WinError(C.get_last_error())
    try:
        name=C.create_unicode_buffer(4096);n=W.DWORD(4096);assert api.QueryFullProcessImageNameW(h,0,name,C.byref(n))
        assert Path(name.value).resolve()==Path(proof['executable']).resolve()
        ts=[W.FILETIME() for _ in range(4)];assert api.GetProcessTimes(h,*(C.byref(t) for t in ts))
        assert ((ts[0].dwHighDateTime<<32)|ts[0].dwLowDateTime)==proof['created_filetime']
        assert api.TerminateProcess(h,0)
    finally:api.CloseHandle(h)
    record('trial-stopped.json',{'pid':proof['pid'],'observed_utc':now(),'scope':'disposable test VM only',
        'guest_shutdown_confirmed':False,'delivery_iso_and_swap_image_modified':False})
    print(json.dumps({'stopped_trial_pid':proof['pid']}))

if __name__=='__main__':main()
