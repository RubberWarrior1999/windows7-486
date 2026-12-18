"""Execute the r3 failure policy and r4 correction in actual relocated PE code."""
from stage2lib import *
from test_stage2 import image_machine
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import *
import itertools

def main():
    assert REVISION=='r4'
    row=json.loads((R2/'components.json').read_text())['components']['ntoskrnl.exe']
    candidate='--alignment-candidate' in sys.argv
    if candidate:row=json.loads((R2/'user-cas-alignment-fix-build.json').read_text())['component']
    raw=Path(row['path']).read_bytes();assert sha(raw)==row['sha256']
    prior=Path(json.loads((ROOT/'r3/components.json').read_text())['components']['ntoskrnl.exe']['path']).read_bytes()
    meta=row['ci_policy'];public=symbols('ntoskrnl.exe');cases=[];replay=[]
    regs=[UC_X86_REG_EAX,UC_X86_REG_EBX,UC_X86_REG_ECX,UC_X86_REG_EDX,UC_X86_REG_ESI,UC_X86_REG_EDI,UC_X86_REG_EBP]
    for base,options,flags in itertools.product([0x400000,0x8140e000],[0,8,2,4,6,14,0xffffffff,0x100],[0x246,0x202]):
        machines=[]
        for image in [prior,raw]:
            u=image_machine(image,base);u.reg_write(UC_X86_REG_ESP,0x30008000);u.reg_write(UC_X86_REG_EFLAGS,flags)
            for i,reg in enumerate(regs):u.reg_write(reg,0x12340000+i*0x101)
            u.reg_write(UC_X86_REG_EAX,0x30000100);u.reg_write(UC_X86_REG_EBX,options)
            u.mem_write(base+meta['ci_enabled_rva'],b'\1')
            u.emu_start(base+meta['site_rva'],base+meta['continuation_rva'],count=40)
            assert u.reg_read(UC_X86_REG_EIP)==base+meta['continuation_rva']
            machines.append(u)
        original,current=machines;disabled=not options&6
        assert all(original.reg_read(reg)==current.reg_read(reg) for reg in regs+[UC_X86_REG_ESP,UC_X86_REG_EFLAGS])
        assert bytes(current.mem_read(base+meta['ci_enabled_rva'],1))==(b'\0' if disabled else b'\1')
        # The real SeValidateImageHeader: CI callback rejects the same hash.
        # Native disabled path must allocate/publish context; allocation errors
        # must remain failures. Enabled paths must retain the original status.
        for u,revision in [(original,'r3'),(current,'r4')]:
            for allocated in [0x30000300,0]:
                u.mem_write(base+public['g_CiCallbacks']['rva'],struct.pack('<I',0x31000000))
                u.mem_write(0x30000200,b'\0'*4)
                esp=0x30008000;u.mem_write(esp,struct.pack('<5I',0x31000010,0x30001000,0x30002000,4096,0))
                u.reg_write(UC_X86_REG_ESP,esp);u.reg_write(UC_X86_REG_ESI,0x30000200);calls=[]
                def stub(cpu,address,size,unused):
                    if address not in [0x31000000,base+public['ExAllocatePoolWithTag']['rva']]:return
                    n=20 if address==0x31000000 else 12;sp=cpu.reg_read(UC_X86_REG_ESP)
                    ret=struct.unpack('<I',cpu.mem_read(sp,4))[0];calls.append('ci' if n==20 else 'allocate')
                    cpu.reg_write(UC_X86_REG_EAX,0xc0000428 if n==20 else allocated)
                    cpu.reg_write(UC_X86_REG_ESP,sp+4+n);cpu.reg_write(UC_X86_REG_EIP,ret)
                handle=u.hook_add(UC_HOOK_CODE,stub)
                u.emu_start(base+public['SeValidateImageHeader']['rva'],0x31000010,count=60);u.hook_del(handle)
                expected_disabled=disabled and revision=='r4'
                expected=(0 if allocated else 0xc0000017) if expected_disabled else 0xc0000428
                assert u.reg_read(UC_X86_REG_EAX)==expected
                assert u.reg_read(UC_X86_REG_ESP)==esp+20
                assert calls==(['allocate'] if expected_disabled else ['ci'])
                if expected_disabled:assert struct.unpack('<I',u.mem_read(0x30000200,4))[0]==allocated
                replay.append({'base':hex(base),'options':hex(options),'revision':revision,'allocation_succeeds':bool(allocated),'status':hex(expected),'pass':True})
        cases.append({'base':hex(base),'options':hex(options),'flags':hex(flags),'disabled':disabled,'abi_preserved':True})
    # Other CPU/timer/exception payloads remain byte-identical at their RVAs.
    p=pefile.PE(data=prior);q=pefile.PE(data=raw)
    for section in p.sections:
        before=section.get_data();after=bytearray(q.get_data(section.VirtualAddress,len(before)))
        if section.VirtualAddress<=meta['site_rva']<section.VirtualAddress+len(before):
            offset=meta['site_rva']-section.VirtualAddress;after[offset:offset+5]=before[offset:offset+5]
        if candidate and section.VirtualAddress<=0x3757a<section.VirtualAddress+len(before):
            assert q.get_data(0x3757a,6)==bytes.fromhex(row['global_ud']['hook_detour'])
            offset=0x3757a-section.VirtualAddress;after[offset:offset+6]=before[offset:offset+6]
        if candidate:
            for old_debug,new_debug in zip(p.DIRECTORY_ENTRY_DEBUG,q.DIRECTORY_ENTRY_DEBUG):
                assert old_debug.struct.AddressOfRawData==new_debug.struct.AddressOfRawData
                assert new_debug.struct.PointerToRawData==q.get_offset_from_rva(new_debug.struct.AddressOfRawData)
                pointer_rva=p.get_rva_from_offset(old_debug.struct.get_field_absolute_offset('PointerToRawData'))
                if section.VirtualAddress<=pointer_rva<section.VirtualAddress+len(before):
                    offset=pointer_rva-section.VirtualAddress;after[offset:offset+4]=before[offset:offset+4]
        assert before==bytes(after),section.Name
    entry_cases=[]
    option_cases=[('',6),('NUMPROC=1',6),('DISABLE_INTEGRITY_CHECKS',0),('TESTSIGNING',14),
        ('DISABLE_INTEGRITY_CHECKS TESTSIGNING',8),('XDISABLE_INTEGRITY_CHECKS',6),
        ('WIN7_486_CI_OFF',0),('WIN7_486_CI_OFF TESTSIGNING',8),('XWIN7_486_CI_OFF',6)]
    for base in [0x400000,0x8140e000]:
        for option,expected in option_cases:
            u=image_machine(raw,base);loader=0x30001000;options=0x30002000;esp=0x30008000
            u.mem_write(base+0x12f304,b'\0');u.mem_write(base+public['KeLoaderBlock']['rva'],struct.pack('<I',loader))
            u.mem_write(loader+0x54,struct.pack('<I',options));u.mem_write(options,option.encode()+b'\0')
            u.mem_write(esp,struct.pack('<I',0x31000000));u.reg_write(UC_X86_REG_ESP,esp);seen=[]
            def initialize(cpu,address,size,unused):
                if address!=base+public['CiInitialize']['rva']:return
                sp=cpu.reg_read(UC_X86_REG_ESP);ret,flags,loader_data,callbacks=struct.unpack('<4I',cpu.mem_read(sp,16))
                seen.append(flags);assert loader_data==loader+0x20 and callbacks==base+public['g_CiCallbacks']['rva']
                cpu.reg_write(UC_X86_REG_EAX,0);cpu.reg_write(UC_X86_REG_ESP,sp+16);cpu.reg_write(UC_X86_REG_EIP,ret)
            u.hook_add(UC_HOOK_CODE,initialize);u.emu_start(base+public['SepInitializeCodeIntegrity']['rva'],0x31000000,count=10000)
            assert u.reg_read(UC_X86_REG_EIP)==0x31000000 and u.reg_read(UC_X86_REG_ESP)==esp+4
            assert seen==[expected]
            enabled=bytes(u.mem_read(base+meta['ci_enabled_rva'],1))[0];assert enabled==bool(expected&6)
            entry_cases.append({'base':hex(base),'options':option,'ci_initialize_flags':expected,'ci_enabled':enabled,'pass':True})
    record('ci-policy-tests-cas4.json' if candidate else 'ci-policy-tests.json',{'status':'pass','sha256':row['sha256'],'policy_cases':cases,'validation_cases':replay,'native_option_parser_cases':entry_cases,
        'r3_rejection_reproduced':True,'native_context_allocation_and_failure_preserved':True,'old_sections_unchanged_except_hook':True})
    print(json.dumps({'status':'pass','policy_cases':len(cases),'validation_cases':len(replay),'native_parser_cases':len(entry_cases),'r3_rejection_reproduced':True}),flush=True)
if __name__=='__main__':main()
