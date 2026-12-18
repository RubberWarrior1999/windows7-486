"""Read-only CPU/RAM observations after executable and creation-time checks."""
from media_common import *
import subprocess,ctypes as C
from ctypes import wintypes as W

def main():
    proof=json.loads((R2/'trial-process.json').read_text());api=C.WinDLL('kernel32',use_last_error=True)
    api.OpenProcess.argtypes=[W.DWORD,W.BOOL,W.DWORD];api.OpenProcess.restype=W.HANDLE
    api.GetProcessTimes.argtypes=[W.HANDLE,*([C.POINTER(W.FILETIME)]*4)]
    api.QueryFullProcessImageNameW.argtypes=[W.HANDLE,W.DWORD,W.LPWSTR,C.POINTER(W.DWORD)];api.CloseHandle.argtypes=[W.HANDLE]
    h=api.OpenProcess(0x1000,False,proof['pid'])
    if not h:raise C.WinError(C.get_last_error())
    try:
        name=C.create_unicode_buffer(4096);n=W.DWORD(4096);assert api.QueryFullProcessImageNameW(h,0,name,C.byref(n))
        assert Path(name.value).resolve()==Path(proof['executable']).resolve()
        ts=[W.FILETIME() for _ in range(4)];assert api.GetProcessTimes(h,*(C.byref(t) for t in ts))
        assert ((ts[0].dwHighDateTime<<32)|ts[0].dwLowDateTime)==proof['created_filetime']
    finally:api.CloseHandle(h)
    mode=sys.argv[1] if len(sys.argv)>1 else 'cpu'
    args=[sys.executable,str(OLD/('read_cpu_state.py' if mode=='cpu' else 'observe_ram.py')),str(proof['pid'])]
    args+=['--rva','0x45070c0','--sample'] if mode=='cpu' else ['--scan']
    p=subprocess.run(args,capture_output=True,timeout=180)
    if p.returncode:raise RuntimeError(p.stderr.decode(errors='replace')[-1800:])
    data=json.loads(p.stdout.decode('utf-8-sig'));record('runtime-'+mode+'.json',data)
    if mode=='cpu':
        from collections import Counter
        print(json.dumps({'pid':proof['pid'],'pc_samples':Counter(v['pc'] for v in data['samples']).most_common(5)}))
    else:
        print(json.dumps({'pid':proof['pid'],'ram_candidates':[{k:r[k] for k in ['host_ram_base','region_bytes']} for r in data.get('guest_ram_candidates',[])],
            'images':[p for r in data.get('guest_ram_candidates',[]) for p in r.get('physical_pe_headers',[]) if any(s in str(p) for s in ['ntkrnlmp.pdb','halacpi.pdb','winload_prod.pdb'])]}))

if __name__=='__main__':main()
