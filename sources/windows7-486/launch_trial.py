"""Launch only the isolated trial, recording exact process identity."""
from media_common import *
import ctypes as C,subprocess,configparser
from ctypes import wintypes as W

def main():
    trial=json.loads((R2/'trial-prepared.json').read_text());vm=Path(trial['vm']);exe=Path(trial['emulator'])
    launch_config=configparser.ConfigParser(interpolation=None);launch_config.read(vm/'86box.cfg',encoding='utf-8-sig')
    assert digest(exe)==trial['emulator_sha256']
    info=C.WinDLL('kernel32',use_last_error=True)
    info.OpenProcess.argtypes=[W.DWORD,W.BOOL,W.DWORD];info.OpenProcess.restype=W.HANDLE
    info.GetExitCodeProcess.argtypes=[W.HANDLE,C.POINTER(W.DWORD)];info.CloseHandle.argtypes=[W.HANDLE]
    info.QueryFullProcessImageNameW.argtypes=[W.HANDLE,W.DWORD,W.LPWSTR,C.POINTER(W.DWORD)]
    info.GetProcessTimes.argtypes=[W.HANDLE,*([C.POINTER(W.FILETIME)]*4)]
    if (R2/'trial-process.json').exists():
        old=json.loads((R2/'trial-process.json').read_text());h=info.OpenProcess(0x1000,False,old['pid'])
        if h:
            code=W.DWORD();info.GetExitCodeProcess(h,C.byref(code))
            name=C.create_unicode_buffer(4096);n=W.DWORD(4096);ts=[W.FILETIME() for _ in range(4)]
            same=(info.QueryFullProcessImageNameW(h,0,name,C.byref(n)) and
                  info.GetProcessTimes(h,*(C.byref(t) for t in ts)) and
                  Path(name.value).resolve()==Path(old['executable']).resolve() and
                  ((ts[0].dwHighDateTime<<32)|ts[0].dwLowDateTime)==old['created_filetime'])
            info.CloseHandle(h)
            assert not (same and code.value==259),'Trial already running'
    startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow=1 if '--visible' in sys.argv else 0
    args=[str(exe),'-P',str(vm),'-R',str(exe.parent/'roms'),'-O',str(vm/'86box_global.cfg'),
        '-L',str(vm/'86box.log'),'-V',f'Windows 7 486 - {trial.get("cpu","DX4 100 MHz")} - {REVISION} trial']
    with (vm/'process.stdout.txt').open('wb') as out,(vm/'process.stderr.txt').open('wb') as err:
        p=subprocess.Popen(args,cwd=vm,stdin=subprocess.DEVNULL,stdout=out,stderr=err,startupinfo=startup,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    h=info.OpenProcess(0x1000,False,p.pid);assert h
    info.QueryFullProcessImageNameW.argtypes=[W.HANDLE,W.DWORD,W.LPWSTR,C.POINTER(W.DWORD)]
    info.GetProcessTimes.argtypes=[W.HANDLE,*([C.POINTER(W.FILETIME)]*4)]
    name=C.create_unicode_buffer(4096);n=W.DWORD(4096);assert info.QueryFullProcessImageNameW(h,0,name,C.byref(n))
    assert Path(name.value).resolve()==exe.resolve()
    times=[W.FILETIME() for _ in range(4)];assert info.GetProcessTimes(h,*(C.byref(t) for t in times));info.CloseHandle(h)
    creation=(times[0].dwHighDateTime<<32)|times[0].dwLowDateTime
    record('trial-process.json',{'generated_utc':now(),'pid':p.pid,'created_filetime':creation,
        'executable':str(exe),'executable_sha256':trial['emulator_sha256'],'arguments':args,
        'vm':str(vm),'cpu_engine_requested_at_launch':'dynarec' if launch_config['Machine'].get('cpu_use_dynarec')=='1' else 'interpreter',
        'cpu_engine_may_change_after_launch':True,'ram_mib':int(launch_config['Machine']['mem_size'])//1024,
        'derived_from_r3_first_stage':trial.get('derived_from_r3_first_stage',False)})
    print(json.dumps({'pid':p.pid,'vm':str(vm),'state':'launched'}),flush=True)
    if '--wait' in sys.argv:
        code=p.wait();record('trial-exit.json',{'pid':p.pid,'exit_code':code,'observed_utc':now()})
        print(json.dumps({'pid':p.pid,'exit_code':code}),flush=True)

if __name__=='__main__':main()
