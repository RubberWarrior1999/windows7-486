"""Guarded, reversible compatibility experiment inside the running 86Box RAM.

Changes ONLY WluiiWaitForServer's ServerReadyEvent startup wait immediate.
It does not change credentials, authentication results, host Winlogon, guest
disk files, certificates, registry, or security settings. Use --check first;
pause the emulator CPU before --apply/--restore, then resume immediately.
"""
import ctypes as C
from ctypes import wintypes as W
from pathlib import Path
import datetime,hashlib,json,struct,sys

root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'tools/python'))
import pefile
pid=int(sys.argv[1])
mode=next((flag for flag in ('--check','--apply','--restore') if flag in sys.argv),None)
if mode is None:raise ValueError('Choose --check, --apply or --restore')
if mode!='--check' and '--paused-confirmed' not in sys.argv:raise ValueError('Pause the identified emulator CPU before changing its RAM')
meta=json.loads((root/'runtime-20261021-logonui-ui-base.json').read_text(encoding='utf-8-sig'))
assert pid==meta['pid']
ram=meta['guest_ram_candidates'][0];context=ram['validated_process_lists'][0]
process=next(p for p in context['processes'] if p['name']=='winlogon.exe')
module=next(m for m in process['modules'] if m['name'].lower()=='winlogon.exe')
base=int(module['base'],0);dtb=int(process['directory_table'],0);ram_base=int(ram['host_ram_base'],0)
source=root/'work/oobe-diagnosis/winlogon.exe'
source_hash=hashlib.sha256(source.read_bytes()).hexdigest()
assert source_hash=='be40e84a824cb201f9c54db4f860f3937630fda3423940d44fcf4ac5dff44271'
pe=pefile.PE(str(source));stamp=pe.FILE_HEADER.TimeDateStamp;size=pe.OPTIONAL_HEADER.SizeOfImage
assert pe.get_data(0x4e8c,5)==bytes.fromhex('6830750000')
expected=pe.get_memory_mapped_image(ImageBase=base)
k=C.WinDLL('kernel32',use_last_error=True)
k.OpenProcess.argtypes=[W.DWORD,W.BOOL,W.DWORD];k.OpenProcess.restype=W.HANDLE
k.QueryFullProcessImageNameW.argtypes=[W.HANDLE,W.DWORD,W.LPWSTR,C.POINTER(W.DWORD)];k.QueryFullProcessImageNameW.restype=W.BOOL
k.ReadProcessMemory.argtypes=[W.HANDLE,C.c_void_p,C.c_void_p,C.c_size_t,C.POINTER(C.c_size_t)];k.ReadProcessMemory.restype=W.BOOL
k.WriteProcessMemory.argtypes=[W.HANDLE,C.c_void_p,C.c_void_p,C.c_size_t,C.POINTER(C.c_size_t)];k.WriteProcessMemory.restype=W.BOOL
k.CloseHandle.argtypes=[W.HANDLE]
handle=k.OpenProcess(0x410 if mode=='--check' else 0x438,False,pid)
if not handle:raise C.WinError(C.get_last_error())
def host_read(at,length):
    buf=C.create_string_buffer(length);count=C.c_size_t()
    if not k.ReadProcessMemory(handle,at,buf,length,C.byref(count)) or count.value!=length:raise C.WinError(C.get_last_error())
    return buf.raw
def physical_read(at,length):
    if not 0<=at<=256*1024*1024-length:raise ValueError('Outside guest RAM')
    return host_read(ram_base+at,length)
def translate(va,table=dtb):
    pde=struct.unpack('<I',physical_read(table+(va>>22)*4,4))[0]
    if not pde&1:raise ValueError('PDE not present')
    if pde&0x80:return (pde&0xffc00000)+(va&0x3fffff)
    pte=struct.unpack('<I',physical_read((pde&0xfffff000)+((va>>12)&1023)*4,4))[0]
    if not pte&1:raise ValueError('Target page must be present')
    return (pte&0xfffff000)+(va&4095)
def read(va,length,table=dtb):
    out=bytearray()
    while length:
        count=min(length,4096-(va&4095));out.extend(physical_read(translate(va,table),count));va+=count;length-=count
    return bytes(out)
try:
    length=W.DWORD(32768);name=C.create_unicode_buffer(length.value)
    if not k.QueryFullProcessImageNameW(handle,0,name,C.byref(length)):raise C.WinError(C.get_last_error())
    assert Path(name.value).resolve()==(root.parent/'vista-overdrive-acpi/emulator-86box60-idefix/86Box.exe').resolve()
    assert physical_read(0x90000,4)==b'FACS'
    identity=read(int(process['eprocess'],0),0x17c,int(context['directory_table'],0))
    assert struct.unpack_from('<I',identity,0xb4)[0]==process['pid']==784
    assert identity[0x16c:0x17b].split(b'\0')[0]==b'winlogon.exe'
    header=read(base,0x1000);pe_offset=struct.unpack_from('<I',header,0x3c)[0]
    assert header[:2]==b'MZ' and header[pe_offset:pe_offset+4]==b'PE\0\0'
    assert struct.unpack_from('<I',header,pe_offset+8)[0]==stamp
    assert struct.unpack_from('<I',header,pe_offset+24+56)[0]==size
    original=struct.pack('<I',30000);extended=struct.pack('<I',600000)
    fragment_start,fragment_end=0x4e68,0x4ede
    actual=read(base+fragment_start,fragment_end-fragment_start)
    standard=bytearray(expected[fragment_start:fragment_end])
    changed=bytearray(standard);changed[0x4e8d-fragment_start:0x4e91-fragment_start]=extended
    if actual not in (bytes(standard),bytes(changed)):raise ValueError('Exact relocated UI startup wait fragment does not match')
    old=read(base+0x4e8d,4)
    target=original if mode=='--restore' else extended
    if mode=='--apply' and old!=original:raise ValueError('Expected original 30,000 ms timeout')
    if mode=='--restore' and old!=extended:raise ValueError('Expected experimental 600,000 ms timeout')
    report={'observed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'mode':mode,'host_pid':pid,
        'host_executable':name.value,'guest_pid':784,'guest_image_base':hex(base),'source_sha256':source_hash,
        'instruction_rva':'0x4e8c','immediate_rva':'0x4e8d','current_timeout_ms':struct.unpack('<I',old)[0],
        'experimental_timeout_ms':600000,'original_hex':original.hex(),'extended_hex':extended.hex(),
        'guest_physical':hex(translate(base+0x4e8d)),'fragment_exactly_verified':True,
        'guest_disk_modified':False,'iso_modified':False,'credentials_modified':False,'memory_written':False}
    journal=root/'work/oobe-diagnosis/winlogon-timeout-runtime.json'
    if mode!='--check':
        report['write_pending']=True;journal.write_text(json.dumps(report,indent=2),encoding='utf-8')
        count=C.c_size_t();buf=C.create_string_buffer(target)
        if not k.WriteProcessMemory(handle,ram_base+translate(base+0x4e8d),buf,4,C.byref(count)) or count.value!=4:raise C.WinError(C.get_last_error())
        if read(base+0x4e8d,4)!=target:raise ValueError('Readback mismatch')
        report.update(memory_written=True,write_pending=False,readback_verified=True,result_timeout_ms=struct.unpack('<I',target)[0])
        journal.write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2))
finally:k.CloseHandle(handle)
