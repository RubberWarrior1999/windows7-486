"""Read-only identification of 86Box 6.0's CPU state using its public layout.

Source: https://raw.githubusercontent.com/86Box/86Box/v6.0/src/cpu/cpu.h
Only the stable initial fields are used, before conditional FPU/dynarec fields.
"""
import ctypes as C
from ctypes import wintypes as W
import datetime
import json
import re
from pathlib import Path
import struct
import sys
import time

root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'tools/python'))
import pefile
pid=int(sys.argv[1])
expected=root.parent/'vista-overdrive-acpi/emulator-86box60-idefix/86Box.exe'
k=C.WinDLL('kernel32',use_last_error=True)
class MODULEENTRY32W(C.Structure):
    _fields_=[('dwSize',W.DWORD),('th32ModuleID',W.DWORD),('th32ProcessID',W.DWORD),
              ('GlblcntUsage',W.DWORD),('ProccntUsage',W.DWORD),('modBaseAddr',C.c_void_p),
              ('modBaseSize',W.DWORD),('hModule',W.HMODULE),('szModule',W.WCHAR*256),('szExePath',W.WCHAR*260)]
k.CreateToolhelp32Snapshot.argtypes=[W.DWORD,W.DWORD];k.CreateToolhelp32Snapshot.restype=W.HANDLE
k.Module32FirstW.argtypes=[W.HANDLE,C.POINTER(MODULEENTRY32W)];k.Module32FirstW.restype=W.BOOL
k.Module32NextW.argtypes=[W.HANDLE,C.POINTER(MODULEENTRY32W)];k.Module32NextW.restype=W.BOOL
k.CloseHandle.argtypes=[W.HANDLE]
snapshot=k.CreateToolhelp32Snapshot(0x18,pid)
if snapshot==C.c_void_p(-1).value:raise C.WinError(C.get_last_error())
entry=MODULEENTRY32W();entry.dwSize=C.sizeof(entry);base=None
try:
    present=k.Module32FirstW(snapshot,C.byref(entry))
    while present:
        if Path(entry.szExePath).resolve()==expected.resolve():base=entry.modBaseAddr;break
        present=k.Module32NextW(snapshot,C.byref(entry))
finally:k.CloseHandle(snapshot)
if base is None:raise ValueError('Expected private emulator module not found')
k.OpenProcess.argtypes=[W.DWORD,W.BOOL,W.DWORD];k.OpenProcess.restype=W.HANDLE
k.ReadProcessMemory.argtypes=[W.HANDLE,C.c_void_p,C.c_void_p,C.c_size_t,C.POINTER(C.c_size_t)];k.ReadProcessMemory.restype=W.BOOL
handle=k.OpenProcess(0x410,False,pid)
if not handle:raise C.WinError(C.get_last_error())
def read(address,length):
    data=C.create_string_buffer(length);count=C.c_size_t()
    if not k.ReadProcessMemory(handle,address,data,length,C.byref(count)) or count.value!=length:
        raise C.WinError(C.get_last_error())
    return data.raw
pe=pefile.PE(str(expected),fast_load=True)
if '--rva' in sys.argv:
    rva=int(sys.argv[sys.argv.index('--rva')+1],0)
    bss=next(s for s in pe.sections if s.Name.rstrip(b'\0')==b'.bss')
    if not bss.VirtualAddress<=rva<bss.VirtualAddress+bss.Misc_VirtualSize-512:
        raise ValueError('CPU state outside private module global section')
    samples=[]
    try:
        for index in range(100 if '--sample' in sys.argv else 1):
            data=read(base+rva,512)
            ea_seg=struct.unpack_from('<Q',data,40)[0]
            delta=ea_seg-(base+rva)
            if not 240<=delta<=488:raise ValueError('CPU state self reference failed')
            regs=struct.unpack_from('<8I',data)
            pc,oldpc,op32=struct.unpack_from('<III',data,68)
            samples.append({'pc':hex(pc),'oldpc':hex(oldpc),'op32':hex(op32),
                            'registers':{name:hex(value) for name,value in zip(('eax','ecx','edx','ebx','esp','ebp','esi','edi'),regs)}})
            if '--sample' in sys.argv:time.sleep(0.01)
    finally:k.CloseHandle(handle)
    print(json.dumps({'pid':pid,'read_only':True,'observed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
                      'cpu_state_module_rva':hex(rva),'samples':samples},indent=2))
    raise SystemExit(0)
results=[];nearby=[];self_candidates=[]
try:
    for attempt in range(2):
        for section in pe.sections:
            if section.Name.rstrip(b'\0') not in (b'.data',b'.bss'):continue
            length=section.Misc_VirtualSize
            if length>256*1024*1024:raise ValueError('Unexpected global section size')
            material=read(base+section.VirtualAddress,length)
            if '--selfscan' in sys.argv:
                high=struct.pack('<Q',base)[4:8]
                for match in re.finditer(re.escape(high),material):
                    pointer_offset=match.start()-4
                    if pointer_offset<40 or pointer_offset%8:continue
                    pointer=struct.unpack_from('<Q',material,pointer_offset)[0]
                    state_address=base+section.VirtualAddress+pointer_offset-40
                    if not 240<=pointer-state_address<512:continue
                    relative=pointer-(base+section.VirtualAddress)
                    if not 0<=relative<len(material)-24:continue
                    seg_base,seg_limit=struct.unpack_from('<II',material,relative)
                    selector=struct.unpack_from('<H',material,relative+10)[0]
                    if seg_base!=0 or seg_limit!=0xffffffff or selector not in (0x1b,0x23,0x3b):continue
                    state_offset=pointer_offset-40
                    self_candidates.append({'host_address':hex(state_address),'module_rva':hex(state_address-base),
                        'segment_offset':pointer-state_address,'selector':hex(selector),
                        'initial_dwords':[hex(v) for v in struct.unpack_from('<24I',material,state_offset)]})
            for match in re.finditer(rb'[\x89-\x98]\x6f',material):
                offset=match.start()-70
                if offset<0 or offset%4 or offset+128>len(material):continue
                pc=struct.unpack_from('<I',material,offset+68)[0]
                if not 0x6f890000<=pc<0x6f981000:continue
                oldpc,op32=struct.unpack_from('<II',material,offset+72)
                if 0x6f890000<=oldpc<0x6f981000 and op32 in (0,0x100,0x200,0x300):
                    local=[]
                    for delta in range(max(0,offset-128),min(len(material)-8,offset+128),4):
                        esp,ebp=struct.unpack_from('<II',material,delta)
                        if 0xc18000<=esp<0xc20000 and 0xc18000<=ebp<0xc20000:
                            local.append({'esp_offset_from_pc':delta-(offset+68),'esp':hex(esp),'ebp':hex(ebp)})
                    nearby.append({'pc_host':hex(base+section.VirtualAddress+offset+68),'pc':hex(pc),
                                   'oldpc':hex(oldpc),'op32':hex(op32),'stack_pairs':local})
                registers=struct.unpack_from('<8I',material,offset)
                if not 0xc18000<=registers[4]<0xc20000:continue
                address=base+section.VirtualAddress+offset
                ea_seg=struct.unpack_from('<Q',material,offset+40)[0]
                if not address+240<=ea_seg<address+512:continue
                segment=read(ea_seg,24)
                selector=struct.unpack_from('<H',segment,10)[0]
                if selector not in (0x1b,0x23,0x3b):continue
                results.append({'host_address':hex(address),'module_rva':hex(address-base),
                    'pc':hex(pc),'oldpc':hex(struct.unpack_from('<I',material,offset+72)[0]),
                    'registers':{name:hex(value) for name,value in zip(('eax','ecx','edx','ebx','esp','ebp','esi','edi'),registers)},
                    'self_segment_offset':ea_seg-address,'effective_selector':hex(selector)})
        if results or self_candidates:break
        time.sleep(0.02)
finally:k.CloseHandle(handle)
print(json.dumps({'pid':pid,'observed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  'read_only':True,'source':'86Box v6.0 cpu.h initial cpu_state_t layout',
                  'candidates':results,'layout_candidates':nearby[:10],'self_pointer_candidates':self_candidates[:10]},indent=2))
