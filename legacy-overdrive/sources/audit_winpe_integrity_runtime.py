"""Read-only explanation of a WinPE CI-query failure; never patches guest RAM."""
from pathlib import Path
import ctypes as C, datetime, hashlib, json, re, struct, sys
from ctypes import wintypes as W
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'tools/python'))
import pefile,capstone
installed='--installed' in sys.argv
OUT=ROOT/('work/no-testmode-installed' if installed else 'work/no-testmode-trial')
if '--epoch' in sys.argv:
    epoch=sys.argv[sys.argv.index('--epoch')+1]
    assert installed and re.fullmatch(r'reboot-[1-9][0-9]?',epoch)
    OUT=OUT/'epochs'/epoch
meta=json.loads((OUT/'boot-scan.json').read_text(encoding='utf-8-sig'))
symbols=json.loads((ROOT/'work/oobe-diagnosis/symbols-ntoskrnl.json').read_text())
source=ROOT/'work/components/boot/1/Windows/System32/ntoskrnl.exe'
assert hashlib.sha256(source.read_bytes()).hexdigest()==symbols['image_sha256']
pe=pefile.PE(str(source));ram=meta['guest_ram_candidates'][0]
assert meta['pid']==json.loads((OUT/'run.json').read_text(encoding='utf-8-sig'))['pid']
host=int(ram['host_ram_base'],0);dtb=int(ram['validated_process_lists'][0]['directory_table'],0)
kernel_physical=int(ram['kernel_physical'],0)
k=C.WinDLL('kernel32',use_last_error=True)
k.OpenProcess.argtypes=[W.DWORD,W.BOOL,W.DWORD];k.OpenProcess.restype=W.HANDLE
k.ReadProcessMemory.argtypes=[W.HANDLE,C.c_void_p,C.c_void_p,C.c_size_t,C.POINTER(C.c_size_t)];k.ReadProcessMemory.restype=W.BOOL
k.QueryFullProcessImageNameW.argtypes=[W.HANDLE,W.DWORD,W.LPWSTR,C.POINTER(W.DWORD)];k.QueryFullProcessImageNameW.restype=W.BOOL
k.CloseHandle.argtypes=[W.HANDLE]
h=k.OpenProcess(0x410,False,meta['pid']);assert h
def physical(at,n):
    assert 0<=at<=256*1024*1024-n
    data=C.create_string_buffer(n);got=C.c_size_t()
    assert k.ReadProcessMemory(h,host+at,data,n,C.byref(got)) and got.value==n
    return data.raw
def u32(at):return struct.unpack('<I',physical(at,4))[0]
def translate(va):
    pde=u32(dtb+(va>>22)*4);assert pde&1
    if pde&0x80:return (pde&0xffc00000)+(va&0x3fffff)
    pte=u32((pde&0xfffff000)+((va>>12)&1023)*4)
    assert pte&1 or (pte&0x800 and not pte&0x400)
    return (pte&0xfffff000)+(va&4095)
def read(va,n):
    out=bytearray()
    while n:
        take=min(n,4096-(va&4095));out+=physical(translate(va),take);va+=take;n-=take
    return bytes(out)
try:
    path=C.create_unicode_buffer(32768);count=W.DWORD(len(path));assert k.QueryFullProcessImageNameW(h,0,path,C.byref(count))
    assert Path(path.value).resolve()==(ROOT.parent/'vista-overdrive-acpi/emulator-86box60-idefix/86Box.exe').resolve()
    assert physical(0x90000,4)==b'FACS'
    bases=[];directory=struct.unpack('<1024I',physical(dtb,4096))
    for index,pde in enumerate(directory[512:],512):
        if not pde&1:continue
        if pde&0x80:
            if pde&0xffc00000<=kernel_physical<(pde&0xffc00000)+0x400000:bases.append((index<<22)+(kernel_physical&0x3fffff))
        else:
            for slot,pte in enumerate(struct.unpack('<1024I',physical(pde&0xfffff000,4096))):
                if pte&1 and pte&0xfffff000==kernel_physical:bases.append((index<<22)+(slot<<12))
    assert len(bases)==1,bases
    base=bases[0]
    fragment_rva=symbols['symbols']['SeCodeIntegrityQueryInformation']['rva']
    original=pe.get_memory_mapped_image(ImageBase=base)
    fragment=read(base+fragment_rva,64)
    assert fragment==original[fragment_rva:fragment_rva+64]
    values={}
    for name,size in [('g_CiEnabled',1),('g_CiCallbacks',12),('InitIsWinPEMode',1),('InitWinPEModeType',4)]:
        rva=symbols['symbols'][name]['rva'];data=read(base+rva,size)
        values[name]={'rva':hex(rva),'hex':data.hex(),'value':int.from_bytes(data,'little') if size<=4 else list(struct.unpack('<3I',data))}
    dis=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_32)
    instructions=[f'{x.address:#x}: {x.mnemonic} {x.op_str}' for x in dis.disasm(fragment,base+fragment_rva)]
    ci_state=None
    if installed and values['g_CiCallbacks']['value'][2]:
        ci_source=ROOT/'work/oobe-diagnosis/ci.dll'
        ci_symbols=json.loads((ROOT/'work/oobe-diagnosis/symbols-ci.json').read_text())
        assert hashlib.sha256(ci_source.read_bytes()).hexdigest()==ci_symbols['image_sha256']
        ci=pefile.PE(str(ci_source));query_rva=ci_symbols['symbols']['CiQueryInformation']['rva']
        ci_base=values['g_CiCallbacks']['value'][2]-query_rva
        header=read(ci_base,4096);off=struct.unpack_from('<I',header,0x3c)[0]
        assert header[:2]==b'MZ' and header[off:off+4]==b'PE\0\0'
        assert struct.unpack_from('<I',header,off+8)[0]==ci.FILE_HEADER.TimeDateStamp
        assert struct.unpack_from('<I',header,off+24+56)[0]==ci.OPTIONAL_HEADER.SizeOfImage
        expected=ci.get_memory_mapped_image(ImageBase=ci_base)
        ci_fragment=read(ci_base+query_rva,160)
        assert ci_fragment==expected[query_rva:query_rva+160]
        options_rva=ci_symbols['symbols']['g_CiOptions']['rva']
        options=struct.unpack('<I',read(ci_base+options_rva,4))[0]
        # This Windows 7 build's INTERNAL TESTSIGN bit is 0x08, NOT the native
        # query's public output bit 0x02. Verify the exact stock conversion.
        from unicorn import Uc,UC_ARCH_X86,UC_MODE_32
        from unicorn.x86_const import UC_X86_REG_EAX,UC_X86_REG_ECX,UC_X86_REG_EDX
        assert expected[0x50aa:0x50ad]==bytes.fromhex('6a085a')
        assert expected[0x50fb:0x5109]==b'\x84\x15'+struct.pack('<I',ci_base+options_rva)+bytes.fromhex('742483490402eb1e')
        replay=[]
        assert not options&2, 'This bounded replay does not model the debugger-dependent ENABLED branch'
        for candidate in (options,options^8):
            cpu=Uc(UC_ARCH_X86,UC_MODE_32);cpu.mem_map(ci_base,(len(expected)+4095)&~4095)
            cpu.mem_write(ci_base,expected);cpu.mem_write(ci_base+options_rva,struct.pack('<I',candidate))
            buffer=0x1000000;cpu.mem_map(buffer,4096)
            cpu.reg_write(UC_X86_REG_EAX,0);cpu.reg_write(UC_X86_REG_ECX,buffer);cpu.reg_write(UC_X86_REG_EDX,8)
            cpu.emu_start(ci_base+0x50cd,ci_base+0x5127,count=100)
            output=struct.unpack('<I',bytes(cpu.mem_read(buffer+4,4)))[0]
            assert output==(2 if candidate&8 else 0)
            replay.append({'internal_options':hex(candidate),'public_query_flags':hex(output),'live_value':candidate==options})
        ci_state={'image_sha256':ci_symbols['image_sha256'],'symbols_source_url':ci_symbols['source_url'],
            'base':hex(ci_base),'query_callback_matches_exact_public_symbol':True,
            'query_function_exact_relocated_fragment_matches':True,'g_CiOptions_rva':hex(options_rva),
            'g_CiOptions':hex(options),'internal_testsign_mask':'0x8',
            'runtime_testsigning_off':not bool(options&8),'public_testsign_output_mask':'0x2',
            'stock_flag_conversion_replay':replay,'native_guest_query_invoked':False,
            'query_function_disassembly':[
                f'{x.address:#x}: {x.mnemonic} {x.op_str}' for x in dis.disasm(ci_fragment,ci_base+query_rva)]}
    result={'observed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'pid':meta['pid'],
            'read_only':True,'kernel_base':hex(base),'kernel_sha256':symbols['image_sha256'],
            'symbols_source_url':symbols['source_url'],'values':values,
            'query_function_exact_relocated_fragment_matches':True,'query_function_disassembly':instructions,
            'native_query_status':None if installed else '0xc0000001','testsigning_flag_query_succeeded':False,
            'testsigning_off_in_trial_bcd':True,'testsigning_runtime_bit_not_claimed':ci_state is None,
            'runtime_testsigning_off_confirmed_from_live_state':bool(ci_state and ci_state['runtime_testsigning_off']),
            'ci_state':ci_state}
    (OUT/'integrity-runtime-audit.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))
finally:k.CloseHandle(h)
