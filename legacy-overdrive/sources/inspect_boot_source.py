"""Read only known boot-path markers and WIM headers in identified guest RAM."""
from pathlib import Path
import ctypes as C,datetime,json,struct,sys,uuid
from ctypes import wintypes as W
ROOT=Path(__file__).resolve().parent
pid=int(sys.argv[1]);meta=json.loads(Path(sys.argv[2]).read_text(encoding='utf-8-sig'))
assert meta['pid']==pid and len(meta['guest_ram_candidates'])==1
base=int(meta['guest_ram_candidates'][0]['host_ram_base'],0)
k=C.WinDLL('kernel32',use_last_error=True)
k.OpenProcess.argtypes=[W.DWORD,W.BOOL,W.DWORD];k.OpenProcess.restype=W.HANDLE
k.ReadProcessMemory.argtypes=[W.HANDLE,C.c_void_p,C.c_void_p,C.c_size_t,C.POINTER(C.c_size_t)];k.ReadProcessMemory.restype=W.BOOL
k.CloseHandle.argtypes=[W.HANDLE]
h=k.OpenProcess(0x410,False,pid)
if not h:raise C.WinError(C.get_last_error())
try:
    buffer=C.create_string_buffer(256*1024*1024);got=C.c_size_t()
    assert k.ReadProcessMemory(h,base,buffer,len(buffer),C.byref(got)) and got.value==len(buffer)
    data=buffer.raw
finally:k.CloseHandle(h)
assert data[0x90000:0x90004]==b'FACS'
markers={};low=data.lower()
for path in ['\\sources\\boot.wim','\\Recovery\\','\\Winre.wim','\\Windows\\system32\\winload.exe','boot.sdi','TESTSIGNING','WINPE']:
    matches=[]
    for encoding in ['ascii','utf-16le']:
        needle=path.lower().encode(encoding)
        start=0
        while (at:=low.find(needle,start))>=0:
            matches.append({'physical':hex(at),'encoding':encoding});start=at+len(needle)
            if len(matches)>=32:break
    markers[path]=matches
wims=[];start=0
while (at:=data.find(b'MSWIM\0\0\0',start))>=0:
    start=at+8
    if at+208>len(data):continue
    header=data[at:at+208]
    wims.append({'physical':hex(at),'header_bytes':struct.unpack_from('<I',header,8)[0],
        'guid':str(uuid.UUID(bytes_le=header[24:40])),'image_count':struct.unpack_from('<I',header,44)[0]})
print(json.dumps({'observed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'pid':pid,
    'read_only':True,'known_boot_markers':markers,'wim_headers':wims},indent=2))
