"""Read-only runtime proof for the native kernel/HAL, tied to the owned PID."""
from media_common import *
import ctypes as C
from ctypes import wintypes as W
import pefile

def main():
    if REVISION!='r5':raise ValueError('Select r5')
    proof=json.loads((R2/'trial-process.json').read_text());ram=json.loads((R2/'runtime-ram.json').read_text())
    control=json.loads((R2/'runtime-cpu-control.json').read_text())
    if ram['pid']!=proof['pid'] or control['pid']!=proof['pid']:raise ValueError('Stale native observation')
    if not control.get('kernel_base_hint'):raise ValueError('Kernel PCR not observed yet')
    base=int(control['kernel_base_hint'],16);physical=base-0x80000000
    if not 0<=physical<256*1024*1024:raise ValueError('Invalid kernel mapping')
    candidates=ram.get('guest_ram_candidates',[])
    if len(candidates)!=1:raise ValueError('Ambiguous RAM region')
    host=int(candidates[0]['host_ram_base'],16)
    api=C.WinDLL('kernel32',use_last_error=True)
    api.OpenProcess.argtypes=[W.DWORD,W.BOOL,W.DWORD];api.OpenProcess.restype=W.HANDLE
    api.ReadProcessMemory.argtypes=[W.HANDLE,C.c_void_p,C.c_void_p,C.c_size_t,C.POINTER(C.c_size_t)]
    api.QueryFullProcessImageNameW.argtypes=[W.HANDLE,W.DWORD,W.LPWSTR,C.POINTER(W.DWORD)]
    api.GetProcessTimes.argtypes=[W.HANDLE,*([C.POINTER(W.FILETIME)]*4)];api.CloseHandle.argtypes=[W.HANDLE]
    handle=api.OpenProcess(0x410,False,proof['pid'])
    if not handle:raise C.WinError(C.get_last_error())
    try:
        path=C.create_unicode_buffer(4096);length=W.DWORD(4096);times=[W.FILETIME() for _ in range(4)]
        if not api.QueryFullProcessImageNameW(handle,0,path,C.byref(length)) or Path(path.value).resolve()!=Path(proof['executable']).resolve():raise ValueError('Executable identity changed')
        if not api.GetProcessTimes(handle,*(C.byref(t) for t in times)):raise C.WinError(C.get_last_error())
        if (times[0].dwHighDateTime<<32)|times[0].dwLowDateTime!=proof['created_filetime']:raise ValueError('PID was reused')
        if digest(proof['executable'])!=proof['executable_sha256']:raise ValueError('Executable bytes changed')
        def read(offset,size):
            if not 0<=offset<=256*1024*1024-size or not 0<size<=65536:raise ValueError('Read bounds')
            buffer=C.create_string_buffer(size);done=C.c_size_t()
            if not api.ReadProcessMemory(handle,host+offset,buffer,size,C.byref(done)) or done.value!=size:raise C.WinError(C.get_last_error())
            return buffer.raw
        if read(0x90000,4)!=b'FACS' or read(physical,2)!=b'MZ':raise ValueError('RAM mapping changed')
        kernel_pe=pefile.PE(data=pinned('ntoskrnl.exe'));trap=read(physical+0x3757a,6)
        if trap!=kernel_pe.get_data(0x3757a,6):raise ValueError('Native kernel trap bytes do not match original')
        public=symbols('ntoskrnl.exe');bugcheck=struct.unpack('<5I',read(physical+public['KiBugCheckData']['rva'],20))
        ci=read(physical+0x138ddc,1)[0]
        pcr=int(control['fs_base'],16)
        types=json.loads((REPORTS/'symbols-ntoskrnl.exe.json').read_text())['types']
        pcr_layout=types['_KPCR']['members'];prcb_layout=types['_KPRCB']['members']
        if struct.unpack('<I',read(pcr-0x80000000+pcr_layout['SelfPcr']['offset'],4))[0]!=pcr:raise ValueError('PCR self pointer mismatch')
        prcb=struct.unpack('<I',read(pcr-0x80000000+pcr_layout['Prcb']['offset'],4))[0]
        if prcb!=pcr+pcr_layout['PrcbData']['offset']:raise ValueError('Unexpected initial PRCB mapping')
        mhz=struct.unpack('<I',read(prcb-0x80000000+prcb_layout['MHz']['offset'],4))[0]
        entries=[e for e in candidates[0].get('physical_pe_headers',[]) if 'halacpi.pdb' in e.get('pdb_names',[])]
        if len(entries)!=1:raise ValueError('Ambiguous HAL image')
        hal_physical=int(entries[0]['physical'],16);meta=json.loads((R2/'native-hal.json').read_text())
        for change in meta['changes']:
            if read(hal_physical+int(change['rva'],16),5).hex()!=change['after']:raise ValueError('Native HAL call mismatch')
        factor,mode=struct.unpack('<II',read(hal_physical+meta['labels']['factor'],8))
        result={'observed_utc':now(),'pid':proof['pid'],'created_filetime':proof['created_filetime'],
            'read_only':True,'host_ram_base':hex(host),'native_kernel_base':hex(base),'native_kernel_physical':hex(physical),
            'original_KiTrap06_bytes':trap.hex(),'software_486_UD_hook_present':False,'bugcheck':list(bugcheck),
            'g_CiEnabled':ci,'kernel_CI_enforcement_observed':ci!=0,'reported_cpu_mhz':mhz,
            'cpu_mhz_source':'_KPCR.Prcb -> _KPRCB.MHz; exact pinned PDB offsets',
            'HAL_physical':hex(hal_physical),'P24T_PM_mode':mode,'native_TSC_multiplier':factor,
            'synthetic_100MHz_clock_installed':False,'snapshot_not_atomic':True,'current_user_disk_connected':False}
        record('native-runtime-state.json',result)
        record('runtime-state.json',{'pid':proof['pid'],'host_ram_base':hex(host),
            'images':{'ntoskrnl.exe':{'physical':hex(physical),'bugcheck_data':list(bugcheck),'native_original':True}}})
        print(json.dumps(result))
    finally:api.CloseHandle(handle)

if __name__=='__main__':main()
