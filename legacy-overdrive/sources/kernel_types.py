"""Fetch matching Microsoft public symbols and export x86 kernel type offsets.

Uses only a local symbol handler; never attaches a debugger or changes a VM.
https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/microsoft-public-symbols
https://learn.microsoft.com/en-us/windows/win32/api/dbghelp/nf-dbghelp-symgettypeinfo
"""
import ctypes as C
from ctypes import wintypes as W
import hashlib,json,struct,sys,urllib.request,uuid
from pathlib import Path

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'tools/python'))
import pefile
image=ROOT/'work/components/boot/1/Windows/System32/ntoskrnl.exe'
if '--image' in sys.argv:
    image=Path(sys.argv[sys.argv.index('--image')+1]).resolve()
    if not any(image.is_relative_to((ROOT/relative).resolve()) for relative in ('work/spp-diagnosis','work/oobe-diagnosis')) or not any(flag in sys.argv for flag in ('--resolve','--type-names','--symbol-names')):
        raise ValueError('Additional images must be private extracted diagnostic binaries in resolve mode')
pe=pefile.PE(str(image))
debug=next(x for x in pe.DIRECTORY_ENTRY_DEBUG if hasattr(x,'entry') and hasattr(x.entry,'PdbFileName'))
cv=pe.get_data(debug.struct.AddressOfRawData,debug.struct.SizeOfData)
assert cv[:4]==b'RSDS'
guid=uuid.UUID(bytes_le=cv[4:20]);age=struct.unpack_from('<I',cv,20)[0]
name=cv[24:].split(b'\0')[0].decode('ascii')
assert name.lower() in ('ntkrnlmp.pdb','sppobjs.pdb','sppsvc.pdb','sppwinob.pdb','msoobe.pdb','msoobeui.pdb','duser.pdb','user32.pdb','ntdll.pdb','kernel32.pdb','kernelbase.pdb','win32k.pdb','comctl32.pdb','gdi32.pdb','winlogon.pdb','logonui.pdb','authui.pdb','services.pdb','rpcrt4.pdb','winload_prod.pdb','ci.pdb')
url=f'https://msdl.microsoft.com/download/symbols/{name}/{guid.hex.upper()}{age:X}/{name}'
folder=ROOT/'tools/symbols';folder.mkdir(exist_ok=True)
if '--image' in sys.argv:
    folder=folder/(guid.hex.upper()+f'{age:X}');folder.mkdir(exist_ok=True)
pdb=folder/name
if not pdb.exists():
    with urllib.request.urlopen(url,timeout=45) as response:
        data=response.read(50*1024*1024+1)
    assert len(data)<=50*1024*1024 and data.startswith(b'Microsoft C/C++ MSF 7.00')
    with pdb.open('xb') as output:output.write(data)

dbg=C.WinDLL('C:\\Windows\\System32\\dbghelp.dll',use_last_error=True)
kernel=C.WinDLL('kernel32',use_last_error=True)
kernel.GetCurrentProcess.restype=W.HANDLE
kernel.LocalFree.argtypes=[C.c_void_p];kernel.LocalFree.restype=C.c_void_p
handle=kernel.GetCurrentProcess()
class SYMBOL_INFO(C.Structure):
    _fields_=[('SizeOfStruct',W.ULONG),('TypeIndex',W.ULONG),('Reserved',C.c_ulonglong*2),
              ('Index',W.ULONG),('Size',W.ULONG),('ModBase',C.c_ulonglong),('Flags',W.ULONG),
              ('Value',C.c_ulonglong),('Address',C.c_ulonglong),('Register',W.ULONG),
              ('Scope',W.ULONG),('Tag',W.ULONG),('NameLen',W.ULONG),('MaxNameLen',W.ULONG),('Name',C.c_char*1)]
dbg.SymInitializeW.argtypes=[W.HANDLE,W.LPCWSTR,W.BOOL];dbg.SymInitializeW.restype=W.BOOL
dbg.SymSetOptions.argtypes=[W.DWORD];dbg.SymSetOptions.restype=W.DWORD
dbg.SymLoadModuleExW.argtypes=[W.HANDLE,W.HANDLE,W.LPCWSTR,W.LPCWSTR,C.c_ulonglong,W.DWORD,C.c_void_p,W.DWORD]
dbg.SymLoadModuleExW.restype=C.c_ulonglong
dbg.SymGetTypeFromName.argtypes=[W.HANDLE,C.c_ulonglong,C.c_char_p,C.POINTER(SYMBOL_INFO)]
dbg.SymGetTypeFromName.restype=W.BOOL
dbg.SymGetTypeInfo.argtypes=[W.HANDLE,C.c_ulonglong,W.ULONG,C.c_int,C.c_void_p];dbg.SymGetTypeInfo.restype=W.BOOL
dbg.SymFromName.argtypes=[W.HANDLE,C.c_char_p,C.POINTER(SYMBOL_INFO)];dbg.SymFromName.restype=W.BOOL
dbg.SymCleanup.argtypes=[W.HANDLE]
dbg.SymSetOptions(0x2|0x400|0x80000)
if not dbg.SymInitializeW(handle,str(folder),False):raise C.WinError(C.get_last_error())
try:
    base=dbg.SymLoadModuleExW(handle,None,str(image),'win7_kernel',0x10000000,pe.OPTIONAL_HEADER.SizeOfImage,None,0)
    if not base:raise C.WinError(C.get_last_error())
    if '--resolve' in sys.argv:
        dbg.SymFromAddr.argtypes=[W.HANDLE,C.c_ulonglong,C.POINTER(C.c_ulonglong),C.POINTER(SYMBOL_INFO)]
        dbg.SymFromAddr.restype=W.BOOL
        resolved=[]
        for argument in sys.argv[sys.argv.index('--resolve')+1:]:
            rva=int(argument,0)
            if not 0<=rva<pe.OPTIONAL_HEADER.SizeOfImage:raise ValueError('RVA outside exact kernel')
            storage=C.create_string_buffer(C.sizeof(SYMBOL_INFO)+1024)
            symbol=C.cast(storage,C.POINTER(SYMBOL_INFO));symbol.contents.SizeOfStruct=C.sizeof(SYMBOL_INFO);symbol.contents.MaxNameLen=1024
            displacement=C.c_ulonglong()
            if not dbg.SymFromAddr(handle,base+rva,C.byref(displacement),symbol):raise C.WinError(C.get_last_error())
            resolved.append({'rva':hex(rva),'symbol':C.string_at(C.addressof(storage)+SYMBOL_INFO.Name.offset,symbol.contents.NameLen).decode(),
                             'displacement':hex(displacement.value)})
        print(json.dumps({'kernel_sha256':hashlib.sha256(image.read_bytes()).hexdigest(),'resolved':resolved},indent=2))
        raise SystemExit(0)
    if '--symbol-names' in sys.argv:
        found={}
        for symbol_name in sys.argv[sys.argv.index('--symbol-names')+1:]:
            storage=C.create_string_buffer(C.sizeof(SYMBOL_INFO)+1024)
            symbol=C.cast(storage,C.POINTER(SYMBOL_INFO));symbol.contents.SizeOfStruct=C.sizeof(SYMBOL_INFO);symbol.contents.MaxNameLen=1024
            if dbg.SymFromName(handle,('win7_kernel!'+symbol_name).encode(),symbol):
                found[symbol_name]={'rva':symbol.contents.Address-base,'size':symbol.contents.Size}
        result={'image_sha256':hashlib.sha256(image.read_bytes()).hexdigest(),'source_url':url,'symbols':found}
        (ROOT/'work/oobe-diagnosis'/('symbols-'+image.stem.lower()+'.json')).write_text(json.dumps(result,indent=2),encoding='utf-8')
        print(json.dumps(result,indent=2));raise SystemExit(0)
    def query(type_id,kind,ctype=W.ULONG):
        result=ctype()
        if not dbg.SymGetTypeInfo(handle,base,type_id,kind,C.byref(result)):raise C.WinError(C.get_last_error())
        return result.value
    types={}
    type_names=sys.argv[sys.argv.index('--type-names')+1:] if '--type-names' in sys.argv else ('_EPROCESS','_KPROCESS','_ETHREAD','_KTHREAD','_KTRAP_FRAME','_CLIENT_ID','_KWAIT_REASON','_KUSER_SHARED_DATA','_KSYSTEM_TIME')
    for typename in type_names:
        storage=C.create_string_buffer(C.sizeof(SYMBOL_INFO)+1024)
        symbol=C.cast(storage,C.POINTER(SYMBOL_INFO));symbol.contents.SizeOfStruct=C.sizeof(SYMBOL_INFO);symbol.contents.MaxNameLen=1024
        if not dbg.SymGetTypeFromName(handle,base,typename.encode(),symbol):
            if '--type-names' in sys.argv:
                types[typename]={'error':str(C.WinError(C.get_last_error()))};continue
            raise C.WinError(C.get_last_error())
        tid=symbol.contents.TypeIndex
        count=query(tid,13)
        children=(W.ULONG*(count+2))();children[0]=count
        if not dbg.SymGetTypeInfo(handle,base,tid,7,children):raise C.WinError(C.get_last_error())
        members={}
        for child in list(children)[2:]:
            ptr=query(child,1,C.c_void_p)
            member=C.wstring_at(ptr);kernel.LocalFree(ptr)
            try:members[member]={'offset':query(child,10),'type_id':query(child,4)}
            except OSError:continue
        types[typename]={'type_id':tid,'members':members,'bytes':query(tid,2,C.c_ulonglong)}
    if '--type-names' in sys.argv:
        report={'image_sha256':hashlib.sha256(image.read_bytes()).hexdigest(),'source_url':url,'types':types}
        target=ROOT/'work/oobe-diagnosis'/('types-'+image.stem.lower()+'.json')
        target.write_text(json.dumps(report,indent=2),encoding='utf-8')
        print(json.dumps(report,indent=2));raise SystemExit(0)
    symbols={}
    for symbol_name in ('MmAvailablePages','MmResidentAvailablePages','MmTotalCommittedPages','MmTotalCommitLimit',
                        'MmTotalCommitLimitMaximum','MmPeakCommitment','MmNumberOfPhysicalPages','KeTimeIncrement','KeBugCheckData','PsLoadedModuleList'):
        storage=C.create_string_buffer(C.sizeof(SYMBOL_INFO)+1024)
        symbol=C.cast(storage,C.POINTER(SYMBOL_INFO));symbol.contents.SizeOfStruct=C.sizeof(SYMBOL_INFO);symbol.contents.MaxNameLen=1024
        if dbg.SymFromName(handle,('win7_kernel!'+symbol_name).encode(),symbol):
            symbols[symbol_name]={'rva':symbol.contents.Address-base,'size':symbol.contents.Size}
    report={'source_url':url,'pdb_guid':str(guid),'pdb_age':age,'pdb_sha256':hashlib.sha256(pdb.read_bytes()).hexdigest(),
            'kernel_sha256':hashlib.sha256(image.read_bytes()).hexdigest(),'types':types,'symbols':symbols}
    (ROOT/'kernel-types.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps({'pdb_bytes':pdb.stat().st_size,'types':{n:len(t['members']) for n,t in types.items()}}))
finally:dbg.SymCleanup(handle)
