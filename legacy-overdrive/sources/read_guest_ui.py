"""Read guest window objects using the exact Windows 7 win32k PDB layouts.

No guest code execution, hooks, input, debugger attachment or memory writes.
Results are a consistency-checked running-memory observation, not atomic state.
"""
import ctypes as C
from ctypes import wintypes as W
from pathlib import Path
import datetime,json,struct,sys

root=Path(__file__).resolve().parent
metadata_path=Path(sys.argv[sys.argv.index('--metadata')+1]) if '--metadata' in sys.argv else root/'runtime-20261021-oobe-ui-base.json'
meta=json.loads(metadata_path.read_text(encoding='utf-8-sig'))
pid=int(sys.argv[1]);assert pid==meta['pid']
candidate=meta['guest_ram_candidates'][0]
context=candidate['validated_process_lists'][0]
processes=context['processes']
process_name=sys.argv[sys.argv.index('--process')+1] if '--process' in sys.argv else 'msoobe.exe'
process=next(p for p in processes if p['name'].lower()==process_name.lower() and p.get('modules'))
types=json.loads((root/'work/oobe-diagnosis/types-win32k.json').read_text())['types']
kt=json.loads((root/'kernel-types.json').read_text())['types']
symbols=json.loads((root/'work/oobe-diagnosis/symbols-win32k.json').read_text())['symbols']
driver=next(m for m in context['kernel_modules'] if m['name'].lower().endswith('win32k.sys'))
base=int(driver['base'],0);dtb=int(process['directory_table'],0)
offset=lambda typ,field:types[typ]['members'][field]['offset']
k=C.WinDLL('kernel32',use_last_error=True)
k.OpenProcess.argtypes=[W.DWORD,W.BOOL,W.DWORD];k.OpenProcess.restype=W.HANDLE
k.ReadProcessMemory.argtypes=[W.HANDLE,C.c_void_p,C.c_void_p,C.c_size_t,C.POINTER(C.c_size_t)];k.ReadProcessMemory.restype=W.BOOL
k.CloseHandle.argtypes=[W.HANDLE]
handle=k.OpenProcess(0x410,False,pid)
if not handle:raise C.WinError(C.get_last_error())
try:
    buffer=C.create_string_buffer(256*1024*1024);count=C.c_size_t()
    if not k.ReadProcessMemory(handle,int(candidate['host_ram_base'],0),buffer,len(buffer),C.byref(count)) or count.value!=len(buffer):raise C.WinError(C.get_last_error())
    memory=buffer.raw
finally:k.CloseHandle(handle)
assert memory[0x90000:0x90004]==b'FACS'
def u32p(at):return struct.unpack_from('<I',memory,at)[0]
def physical(va,table=None):
    table=dtb if table is None else table
    pde=u32p(table+(va>>22)*4)
    if not pde&1:raise ValueError('PDE absent')
    if pde&0x80:return (pde&0xffc00000)+(va&0x3fffff)
    pte=u32p((pde&0xfffff000)+((va>>12)&1023)*4)
    if not pte&1 and not (pte&0x800 and not pte&0x400):raise ValueError(f'PTE absent: {va:#x}')
    result=(pte&0xfffff000)+(va&4095)
    if not 0<=result<len(memory):raise ValueError('Physical outside RAM')
    return result
def read(va,length,table=None):
    out=bytearray()
    while length:
        count=min(length,4096-(va&4095));at=physical(va,table)
        out.extend(memory[at:at+count]);va+=count;length-=count
    return bytes(out)
def uint(va,table=None):return struct.unpack('<I',read(va,4,table))[0]
def field(at,typ,name):return uint(at+offset(typ,name))
def rectangle(at,typ,name):return list(struct.unpack('<4i',read(at+offset(typ,name),16)))
def desktop(at):
    if not at:return None
    info=field(at,'tagDESKTOP','pDeskInfo')
    return {'address':hex(at),'id':field(at,'tagDESKTOP','dwDesktopId'),'root_window':hex(field(info,'tagDESKTOPINFO','spwnd')),
        'foreground_window':hex(field(at,'tagDESKTOP','spwndForeground')),'desktop_info':hex(info)}
def thread_owner(at):
    ethread=field(at,'tagTHREADINFO','pEThread')
    cid=kt['_ETHREAD']['members']['Cid']['offset']
    owner,tid=struct.unpack('<II',read(ethread+cid,8))
    match=next((p for p in processes if p['pid']==owner),{})
    return {'pid':owner,'tid':tid,'name':match.get('name'),'thread_info':hex(at),'desktop':hex(field(at,'tagTHREADINFO','rpdesk'))}
assert uint(int(process['eprocess'],0)+0xb4,int(context['directory_table'],0))==process['pid']
shared=base+symbols['gSharedInfo']['rva']
psi=field(shared,'tagSHAREDINFO','psi');handles=field(shared,'tagSHAREDINFO','aheList')
entry_size=field(shared,'tagSHAREDINFO','HeEntrySize')
total=field(psi,'tagSERVERINFO','cHandleEntries')
assert entry_size==types['_HANDLEENTRY']['bytes']==12 and 0<total<=65536
assert field(psi,'tagSERVERINFO','cbHandleTable')>=total*entry_size
out={'read_only':True,'observed':datetime.datetime.now(datetime.timezone.utc).isoformat(),'pid':pid,
    'handle_entries':total,'entry_bytes':entry_size,'screen':rectangle(psi,'tagSERVERINFO','rcScreenReal'),
    'desktops':{},'windows':[],'observation_errors':[]}
if 'gafAsyncKeyState' in symbols:
    keys=read(base+symbols['gafAsyncKeyState']['rva'],64)
    out['async_keyboard_state_hex']=keys.hex()
    out['nonzero_virtual_key_state_pairs']=[{'vk':hex(vk),'pair':(keys[vk//4]>>((vk%4)*2))&3} for vk in range(256) if (keys[vk//4]>>((vk%4)*2))&3]
if '--keys-only' in sys.argv:
    (root/'work/oobe-diagnosis/guest-keyboard-state.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
    print(json.dumps(out,indent=2));raise SystemExit(0)
for name in ('grpdeskRitInput','grpdeskLogon'):
    try:out[name]=desktop(uint(base+symbols[name]['rva']))
    except (ValueError,KeyError,struct.error) as error:out[name]={'error':str(error)}
for index in range(total):
    try:
        entry=read(handles+index*entry_size,entry_size)
        if entry[offset('_HANDLEENTRY','bType')]!=1:continue
        ptr=struct.unpack_from('<I',entry,offset('_HANDLEENTRY','phead'))[0]
        if not ptr:continue
        head=read(ptr,types['tagWND']['bytes'])
        h=struct.unpack_from('<I',head,offset('_HEAD','h'))[0]
        uniq=struct.unpack_from('<H',entry,offset('_HANDLEENTRY','wUniq'))[0]
        if h!=((uniq<<16)|index):raise ValueError('Window handle does not match table entry')
        owner=thread_owner(uint(ptr+offset('_THRDESKHEAD','pti')))
        desk=uint(ptr+offset('_THRDESKHEAD','rpdesk'))
        out['desktops'].setdefault(hex(desk),desktop(desk))
        style=field(ptr,'tagWND','style');exstyle=field(ptr,'tagWND','ExStyle')
        name_at=ptr+offset('tagWND','strName')
        length,maximum,text_ptr=struct.unpack('<III',read(name_at,12))
        title=''
        if length and text_ptr:
            if length>4096 or length>(maximum&0x7fffffff):raise ValueError('Window title length invalid')
            raw=read(text_ptr,length)
            title=raw.decode('latin1' if maximum&0x80000000 else 'utf-16-le',errors='replace')
        row={'handle':hex(h),'pointer':hex(ptr),**owner,'title':title,'style':hex(style),'exstyle':hex(exstyle),
             'visible_flag':bool(style&0x10000000),'child_flag':bool(style&0x40000000),
             'window_rectangle':rectangle(ptr,'tagWND','rcWindow'),'client_rectangle':rectangle(ptr,'tagWND','rcClient'),
             'parent':hex(field(ptr,'tagWND','spwndParent')),'next':hex(field(ptr,'tagWND','spwndNext')),
             'child':hex(field(ptr,'tagWND','spwndChild')),'window_proc':hex(field(ptr,'tagWND','lpfnWndProc'))}
        out['windows'].append(row)
    except (ValueError,KeyError,struct.error) as error:
        if len(out['observation_errors'])<30:out['observation_errors'].append({'index':index,'error':str(error)})
target=root/'work/oobe-diagnosis'/('guest-windows.json' if process_name=='msoobe.exe' else 'guest-windows-'+process_name.lower()+'.json')
target.write_text(json.dumps(out,indent=2),encoding='utf-8')
print(json.dumps({key:value for key,value in out.items() if key!='windows'}|{'windows':[w for w in out['windows'] if w['name'] and w['name'].lower()==process_name.lower() or w['visible_flag'] and not w['child_flag']]},indent=2))
