"""Watch only LogonUI process creation/exit using read-only guest memory access."""
import ctypes as C
from ctypes import wintypes as W
import datetime,json,struct,sys,time
from pathlib import Path
root=Path(__file__).resolve().parent
metadata=json.loads((root/'runtime-20261021-logonui-diagnosis.json').read_text(encoding='utf-8-sig'))
assert int(sys.argv[1])==metadata['pid']
ram=metadata['guest_ram_candidates'][0];ctx=ram['validated_process_lists'][0]
host_base=int(ram['host_ram_base'],0);dtb=int(ctx['directory_table'],0)
types=json.loads((root/'kernel-types.json').read_text())['types']
offset=lambda field:types['_EPROCESS']['members'][field]['offset']
k=C.WinDLL('kernel32',use_last_error=True)
k.OpenProcess.argtypes=[W.DWORD,W.BOOL,W.DWORD];k.OpenProcess.restype=W.HANDLE
k.ReadProcessMemory.argtypes=[W.HANDLE,C.c_void_p,C.c_void_p,C.c_size_t,C.POINTER(C.c_size_t)];k.ReadProcessMemory.restype=W.BOOL
k.CloseHandle.argtypes=[W.HANDLE]
h=k.OpenProcess(0x410,False,int(sys.argv[1]))
if not h:raise C.WinError(C.get_last_error())
def physical(at,length):
    if not 0<=at<=256*1024*1024-length:raise ValueError('Outside guest RAM')
    buf=C.create_string_buffer(length);count=C.c_size_t()
    if not k.ReadProcessMemory(h,host_base+at,buf,length,C.byref(count)) or count.value!=length:raise C.WinError(C.get_last_error())
    return buf.raw
def translate(va):
    pde=struct.unpack('<I',physical(dtb+(va>>22)*4,4))[0]
    if not pde&1:raise ValueError('PDE absent')
    if pde&0x80:return (pde&0xffc00000)+(va&0x3fffff)
    pte=struct.unpack('<I',physical((pde&0xfffff000)+((va>>12)&1023)*4,4))[0]
    if not pte&1 and not(pte&0x800 and not pte&0x400):raise ValueError('PTE absent')
    return (pte&0xfffff000)+(va&4095)
def read(va,length):
    out=bytearray()
    while length:
        n=min(length,4096-(va&4095));out.extend(physical(translate(va),n));va+=n;length-=n
    return bytes(out)
def status(address):
    body=read(address,offset('ExitStatus')+4)
    name=body[offset('ImageFileName'):offset('ImageFileName')+15].split(b'\0')[0].decode('ascii',errors='replace')
    pid=struct.unpack_from('<I',body,offset('UniqueProcessId'))[0]
    if name.lower()!='logonui.exe':return None
    return {'eprocess':hex(address),'pid':pid,'name':name,'exit_status':hex(struct.unpack_from('<I',body,offset('ExitStatus'))[0]),
        'create_time_100ns':struct.unpack_from('<Q',body,offset('CreateTime'))[0],
        'exit_time_100ns':struct.unpack_from('<Q',body,offset('ExitTime'))[0]}
known={};events=[];errors=[]
try:
    assert physical(0x90000,4)==b'FACS'
    list_head=struct.unpack('<I',read(int(ctx['system_eprocess'],0)+offset('ActiveProcessLinks')+4,4))[0]
    for filename in ('runtime-20261021-firstlogin-current.json','runtime-20261021-pleasewait-current.json','runtime-20261021-logonui-diagnosis.json'):
        source=json.loads((root/filename).read_text(encoding='utf-8-sig'))
        if source['pid']!=metadata['pid']:continue
        for process in source['guest_ram_candidates'][0]['validated_process_lists'][0]['processes']:
            if process['name'].lower()=='logonui.exe':known[(int(process['eprocess'],0),process['pid'])]=None
    for sample in range(100):
        current=int(ctx['system_eprocess'],0);seen=set()
        try:
            while current not in seen and len(seen)<100:
                seen.add(current);body=read(current,offset('ImageFileName')+16)
                name=body[offset('ImageFileName'):offset('ImageFileName')+15].split(b'\0')[0]
                if name.lower()==b'logonui.exe':
                    pid=struct.unpack_from('<I',body,offset('UniqueProcessId'))[0]
                    known.setdefault((current,pid),None)
                following=struct.unpack_from('<I',body,offset('ActiveProcessLinks'))[0]
                if following==list_head:break
                current=following-offset('ActiveProcessLinks')
            for key,previous in list(known.items()):
                item=status(key[0])
                if item is not None and item['pid']==key[1] and item!=previous:
                    events.append({'observed':datetime.datetime.now(datetime.timezone.utc).isoformat(),**item});known[key]=item
        except (ValueError,OSError,struct.error) as error:
            if len(errors)<5:errors.append(str(error))
        time.sleep(0.2)
finally:k.CloseHandle(h)
report={'read_only':True,'seconds':20,'events':events,'errors':errors}
(root/'work/oobe-diagnosis/logonui-exit-watch.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report,indent=2))
