"""Read-only check that a fresh guest Winlogon loaded the persistent deadline.

No write-capable handle or WriteProcessMemory API is used. Supply a fresh
observe_ram --processes --modules --oobe-stacks JSON for the current 86Box PID.
"""
from pathlib import Path
import argparse,ctypes as C,datetime,hashlib,json,struct,sys
from ctypes import wintypes as W
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'tools/python'))
import pefile
parser=argparse.ArgumentParser()
parser.add_argument('pid',type=int)
parser.add_argument('metadata',type=Path)
parser.add_argument('--report',type=Path,default=ROOT/'work/winlogon-integration/maintenance/loaded-winlogon-verification.json')
args=parser.parse_args()
if not args.report.resolve().is_relative_to(ROOT.resolve()):raise ValueError('Report must remain within this experiment')
meta=json.loads(args.metadata.read_text(encoding='utf-8-sig'))
assert meta['pid']==args.pid
contexts=[(ram,ctx) for ram in meta['guest_ram_candidates'] for ctx in ram.get('validated_process_lists',[])
          if any(row['name']=='winlogon.exe' for row in ctx['processes'])]
if len(contexts)!=1:raise ValueError('A unique running guest Winlogon has not been observed yet')
ram,context=contexts[0]
process=next(row for row in context['processes'] if row['name']=='winlogon.exe')
module=next(row for row in process['modules'] if row['name'].lower()=='winlogon.exe')
base=int(module['base'],0);dtb=int(process['directory_table'],0);ram_base=int(ram['host_ram_base'],0)
source=ROOT/'work/winlogon-integration/winlogon.exe'
assert hashlib.sha256(source.read_bytes()).hexdigest()=='a75fd3213f5e8d2eddd3109bf9bf48bbd3f7a96862ae9e457c47b44cbd682692'
pe=pefile.PE(str(source));expected=pe.get_memory_mapped_image(ImageBase=base)
k=C.WinDLL('kernel32',use_last_error=True)
k.OpenProcess.argtypes=[W.DWORD,W.BOOL,W.DWORD];k.OpenProcess.restype=W.HANDLE
k.QueryFullProcessImageNameW.argtypes=[W.HANDLE,W.DWORD,W.LPWSTR,C.POINTER(W.DWORD)];k.QueryFullProcessImageNameW.restype=W.BOOL
k.ReadProcessMemory.argtypes=[W.HANDLE,C.c_void_p,C.c_void_p,C.c_size_t,C.POINTER(C.c_size_t)];k.ReadProcessMemory.restype=W.BOOL
k.CloseHandle.argtypes=[W.HANDLE]
handle=k.OpenProcess(0x410,False,args.pid)
if not handle:raise C.WinError(C.get_last_error())
def physical(at,count):
    assert 0<=at<=256*1024*1024-count
    data=C.create_string_buffer(count);got=C.c_size_t()
    if not k.ReadProcessMemory(handle,ram_base+at,data,count,C.byref(got)) or got.value!=count:raise C.WinError(C.get_last_error())
    return data.raw
def translate(va,table):
    pde=struct.unpack('<I',physical(table+(va>>22)*4,4))[0]
    if not pde&1:raise ValueError('Page directory entry is not resident')
    if pde&0x80:return (pde&0xffc00000)+(va&0x3fffff)
    pte=struct.unpack('<I',physical((pde&0xfffff000)+((va>>12)&1023)*4,4))[0]
    if not pte&1 and not(pte&0x800 and not pte&0x400):raise ValueError('Code page is not resident yet')
    return (pte&0xfffff000)+(va&4095)
def read(va,count,table=dtb):
    data=bytearray()
    while count:
        n=min(count,4096-(va&4095));data.extend(physical(translate(va,table),n));count-=n;va+=n
    return bytes(data)
try:
    n=W.DWORD(32768);name=C.create_unicode_buffer(n.value)
    if not k.QueryFullProcessImageNameW(handle,0,name,C.byref(n)):raise C.WinError(C.get_last_error())
    assert Path(name.value).resolve()==(ROOT.parent/'vista-overdrive-acpi/emulator-86box60-idefix/86Box.exe').resolve()
    assert physical(0x90000,4)==b'FACS'
    identity=read(int(process['eprocess'],0),0x17c,int(context['directory_table'],0))
    assert struct.unpack_from('<I',identity,0xb4)[0]==process['pid']
    assert identity[0x16c:0x17b].split(b'\0')[0]==b'winlogon.exe'
    header=read(base,0x1000);offset=struct.unpack_from('<I',header,0x3c)[0]
    assert header[:2]==b'MZ' and header[offset:offset+4]==b'PE\0\0'
    assert struct.unpack_from('<I',header,offset+8)[0]==pe.FILE_HEADER.TimeDateStamp
    assert struct.unpack_from('<I',header,offset+24+56)[0]==pe.OPTIONAL_HEADER.SizeOfImage
    fragment=read(base+0x4e68,0x76)
    assert fragment==expected[0x4e68:0x4ede]
    timeout=struct.unpack('<I',read(base+0x4e8d,4))[0]
    assert timeout==600000
    report=dict(observed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                host_pid=args.pid,guest_pid=process['pid'],image_base=hex(base),
                timeout_ms=timeout,exact_relocated_fragment_match=True,
                fresh_process_loaded_persistent_patch=True,memory_written=False,
                access_rights='PROCESS_QUERY_INFORMATION | PROCESS_VM_READ',
                source_sha256=hashlib.sha256(source.read_bytes()).hexdigest())
    args.report.write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
finally:k.CloseHandle(handle)
